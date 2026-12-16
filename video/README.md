# Videos de los posts

Cada carpeta `video/<slug>/` tiene:

- `guion.json`: escenas del video (captura, título en pantalla y texto).
- `narracion.txt`: el texto de cada escena numerado `[00]`, `[01]`… listo para ElevenLabs.

## Montar

```bash
python3 video/montar.py                 # todos
python3 video/montar.py shadow-ai-fortigate
```

Sale en `public/posts/<slug>/video.mp4`. Sin audio, el video lleva subtítulos y duración estimada.

## Poner la voz

1. Genera en ElevenLabs una pista por escena con el texto de `narracion.txt`.
2. Guárdalas como `video/<slug>/audio/00.mp3`, `01.mp3`… (mismo número que la escena).
3. Vuelve a correr `montar.py`: cada escena dura lo que su audio.
