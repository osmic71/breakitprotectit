#!/usr/bin/env python3
"""Monta el video de un post a partir de su guion.json y de las capturas del post.

Uso:  python3 video/montar.py <slug>        (o sin argumentos para todos)

- Cada escena dura lo que su audio si existe video/<slug>/audio/NN.mp3 (o .wav);
  si no, se estima por el largo del texto y el video sale sin voz, con subtítulos.
- Para poner la voz: genera en ElevenLabs una pista por escena con el texto de
  video/<slug>/narracion.txt, guárdalas como audio/00.mp3, 01.mp3… y vuelve a correr.
- Salida: public/posts/<slug>/video.mp4
"""
import json, os, subprocess, sys, textwrap, shutil, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1920, 1080, 30
RED, GREEN, DARK, GREY, SOFT = '#d7261e', '#12946a', '#141820', '#5b6472', '#f5f7fa'
F = '/System/Library/Fonts/Supplemental/Arial.ttf'
FB = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
font = lambda s, b=False: ImageFont.truetype(FB if b else F, s)


def wrap(d, txt, f, maxw):
    words, lines, cur = txt.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


def brand(d, x, y, size):
    f = font(size, True)
    d.text((x, y), 'Break it.', font=f, fill=RED)
    d.text((x + d.textlength('Break it. ', font=f), y), 'Protect it.', font=f, fill=GREEN)


def card(g, big, small, kicker=None):
    im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 18, H), fill=RED)
    brand(d, 90, 70, 40)
    y = 380
    if kicker:
        d.text((W / 2, y), kicker.upper(), font=font(36, True), fill=RED, anchor='mm'); y += 90
    for ln in wrap(d, big, font(84, True), 1600):
        d.text((W / 2, y), ln, font=font(84, True), fill=DARK, anchor='mm'); y += 100
    y += 20
    for ln in wrap(d, small, font(44), 1500):
        d.text((W / 2, y), ln, font=font(44), fill=GREY, anchor='mm'); y += 60
    d.text((W - 90, H - 70), 'breakitprotectit.com', font=font(32), fill=GREY, anchor='rm')
    return im


def scene(g, slug, e):
    if not e['img']:
        return card(g, e['titulo'], e['texto'], g['parte'])
    im = Image.new('RGB', (W, H), SOFT); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 18, H), fill=RED)
    # cabecera
    k = g['parte'].upper(); fk = font(28, True)
    kw = d.textlength(k, font=fk) + 40
    d.rounded_rectangle((70, 44, 70 + kw, 96), 12, fill=RED)
    d.text((90, 70), k, font=fk, fill='white', anchor='lm')
    d.text((100 + kw, 70), e['titulo'], font=font(46, True), fill=DARK, anchor='lm')
    brand(d, W - 330, 52, 30)
    fs = font(38)
    lines = wrap(d, e['texto'], fs, 1640)[:3]
    top = 1040 - 56 * len(lines) - 30
    # captura
    shot = Image.open(os.path.join(ROOT, 'public/posts', slug, e['img'])).convert('RGB')
    box = (70, 130, W - 70, top - 30)
    bw, bh = box[2] - box[0], box[3] - box[1]
    s = min(bw / shot.width, bh / shot.height)
    shot = shot.resize((int(shot.width * s), int(shot.height * s)), Image.LANCZOS)
    x = box[0] + (bw - shot.width) // 2; y = box[1] + (bh - shot.height) // 2
    sh = Image.new('RGBA', (shot.width + 40, shot.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((20, 24, shot.width + 20, shot.height + 24), 14, fill=(20, 24, 32, 70))
    im.paste(sh.filter(ImageFilter.GaussianBlur(10)), (x - 20, y - 20), sh.filter(ImageFilter.GaussianBlur(10)))
    im.paste(shot, (x, y))
    d.rectangle((x - 1, y - 1, x + shot.width, y + shot.height), outline='#d5d9e0', width=2)
    # subtítulo
    d.rounded_rectangle((90, top, W - 90, 1040), 18, fill=(26, 31, 43))
    for i, ln in enumerate(lines):
        d.text((W / 2, top + 15 + 28 + i * 56), ln, font=fs, fill='white', anchor='mm')
    return im


def dur_audio(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]))


def build(slug):
    vdir = os.path.join(ROOT, 'video', slug)
    g = json.load(open(os.path.join(vdir, 'guion.json')))
    tmp = tempfile.mkdtemp()
    scenes = [('intro', card(g, g['titulo'], g['sub'], g['parte']), 3.0, None)]
    for i, e in enumerate(g['escenas']):
        a = next((os.path.join(vdir, 'audio', f'{i:02d}.{x}') for x in ('mp3', 'wav', 'm4a') if os.path.exists(os.path.join(vdir, 'audio', f'{i:02d}.{x}'))), None)
        dur = max(4.0, dur_audio(a) + 1.2) if a else max(3.5, len(e['texto'].split()) / 2.4 + 1.2)
        scenes.append((f'{i:02d}', scene(g, slug, e), dur, a))
    scenes.append(('outro', card(g, 'Break it. Protect it.', 'El paso a paso completo, con cada captura, en breakitprotectit.com'), 3.0, None))
    has_audio = any(s[3] for s in scenes)
    clips = []
    for name, img, dur, a in scenes:
        png = os.path.join(tmp, name + '.png'); img.save(png)
        out = os.path.join(tmp, name + '.mp4'); n = int(dur * FPS)
        vf = (f"scale=3840:-2,zoompan=z='1+0.035*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},"
              f"fade=t=in:st=0:d=0.35,fade=t=out:st={dur-0.35:.2f}:d=0.35,format=yuv420p")
        cmd = ['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', png]
        cmd += ['-i', a] if a else ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo']
        cmd += ['-t', f'{dur:.2f}', '-vf', vf, '-af', (f'adelay=300|300,' if a else '') + f'apad,atrim=0:{dur:.2f}', '-c:v', 'libx264', '-preset', 'medium', '-crf', '22',
                '-c:a', 'aac', '-b:a', '128k', '-ar', '44100', '-ac', '2', out]
        subprocess.run(cmd, check=True); clips.append(out)
    lst = os.path.join(tmp, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{c}'\n" for c in clips))
    dst = os.path.join(ROOT, 'public/posts', slug, 'video.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', dst], check=True)
    total = sum(s[2] for s in scenes)
    print(f'{slug}: {len(scenes)} escenas, {total:.0f} s, {"con voz" if has_audio else "sin voz (subtítulos)"} -> {dst}')
    shutil.rmtree(tmp)


if __name__ == '__main__':
    slugs = sys.argv[1:] or sorted(x for x in os.listdir(os.path.join(ROOT, 'video')) if os.path.isdir(os.path.join(ROOT, 'video', x)))
    for s in slugs: build(s)
