#!/usr/bin/env python3
"""Diagramas de arquitectura de la serie «Seguridad de agentes de IA».

Uso:  python3 diagramas/arquitectura.py
Genera public/posts/<slug>/arquitectura.png (ES) y arquitectura-en.png (EN).
Líneas solo horizontales/verticales y leyenda con los colores usados.
"""
import os, subprocess
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = 1600
RED, GREEN, BLUE, GREY, DARK, MUTED = '#d7261e', '#12946a', '#2b63b5', '#7a828f', '#141820', '#4a5260'
KIND = {  # borde, relleno, color de texto
    'fgt': (RED, RED, '#ffffff'), 'ok': (GREEN, '#eef8f3', DARK), 'bad': (RED, '#fdf0ef', DARK),
    'src': (BLUE, '#eef3fb', DARK), 'log': (GREY, '#f3f4f6', DARK), 'fwb': (BLUE, '#e8f0fb', DARK),
}
LINE = {'lan': (BLUE, False), 'ok': (GREEN, False), 'bad': (RED, True), 'log': (GREY, True)}


def t(x, y, s, size=20, color=DARK, weight='normal', anchor='middle'):
    return (f'<text x="{x}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>')


def box(x, y, w, h, title, lines, kind):
    st, fill, tc = KIND[kind]
    g = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{st}" stroke-width="3"/>'
    n = len(lines)
    y0 = y + h / 2 - (34 + 30 * n) / 2 + 24
    g += t(x + w / 2, y0, title, 26, tc, 'bold')
    for i, ln in enumerate(lines):
        g += t(x + w / 2, y0 + 38 + 30 * i, ln, 20, tc if kind == 'fgt' else MUTED)
    return g


def zone(x, y, w, h, label):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="none" stroke="#b9bfc9" stroke-width="2" stroke-dasharray="8 7"/>'
            + t(x + 20, y + 30, label, 18, MUTED, 'bold', 'start'))


def arrow(pts, kind, label=None, below=None, at=None, cross=None):
    col, dash = LINE[kind]
    d = ' '.join(f'{px},{py}' for px, py in pts)
    g = (f'<polyline points="{d}" fill="none" stroke="{col}" stroke-width="4"'
         + (' stroke-dasharray="12 9"' if dash else '') + f' marker-end="url(#m-{kind})"/>')
    (ax, ay), (bx, by) = at or (pts[0], pts[1])
    mx, my = (ax + bx) / 2, (ay + by) / 2
    halo = 'paint-order="stroke" stroke="#ffffff" stroke-width="7" stroke-linejoin="round"'
    if label:
        lab = t(mx, my - 22 if ay == by else my, label, 19, col if kind == 'bad' else DARK, 'bold' if kind == 'bad' else 'normal',
                'middle' if ay == by else 'start')
        if ay != by: lab = lab.replace(f'x="{mx}"', f'x="{mx + 16}"')
        g += lab.replace('<text ', f'<text {halo} ')
    if below:
        g += t(mx, my + 38, below, 18, MUTED).replace('<text ', f'<text {halo} ')
    if cross:
        cx, cy = mx, my
        g += (f'<path d="M{cx-14},{cy-14} L{cx+14},{cy+14} M{cx+14},{cy-14} L{cx-14},{cy+14}" stroke="{RED}" '
              f'stroke-width="6" stroke-linecap="round"/>')
    return g


def legend(y, items, L):
    g, x = '', 60
    for kind, key in items:
        col, dash = LINE[kind]
        g += f'<line x1="{x}" y1="{y}" x2="{x+56}" y2="{y}" stroke="{col}" stroke-width="5"' + (' stroke-dasharray="12 8"' if dash else '') + '/>'
        g += t(x + 72, y + 7, L[key], 19, MUTED, 'normal', 'start')
        x += 72 + len(L[key]) * 9.6 + 60
    return g


def svg(h, title, sub, body):
    defs = ''.join(f'<marker id="m-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto">'
                   f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for k, (c, _) in LINE.items())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}"><defs>{defs}</defs>'
            f'<rect width="{W}" height="{h}" fill="#ffffff"/><rect width="10" height="{h}" fill="{RED}"/>'
            + t(60, 62, title, 34, DARK, 'bold', 'start') + t(60, 98, sub, 21, MUTED, 'normal', 'start') + body + '</svg>')


# ------------------------------------------------------------------ diagramas
LX, LW, FX, FW, RX, RW = 50, 320, 560, 360, 1150, 400
LE, FE, FC = LX + LW, FX + FW, FX + FW // 2   # borde derecho izq., borde derecho FGT, centro FGT


def shadow(L):
    b = box(LX, 300, LW, 150, L['desk'], ['Windows · Firefox', '10.20.1.10'], 'src')
    b += box(FX, 200, FW, 350, 'FortiGate 8.0.2', [L['pol'] + ' LAN_a_WAN', 'Deep inspection', 'Web Filter AI_CONTROL',
                                                     'App Control AI_VISIBILIDAD', L['dlp']], 'fgt')
    b += box(RX, 200, RW, 120, L['ok_app'], ['gemini.google.com'], 'ok')
    b += box(RX, 330, RW, 90, L['bad_app'], ['chatgpt.com'], 'bad')
    b += box(RX, 430, RW, 120, L['upload'], [L['card']], 'bad')
    b += box(FC - 195, 650, 390, 110, 'Log & Report · FortiView', [L['logs']], 'log')
    b += arrow([(LE, 375), (FX - 8, 375)], 'lan', 'HTTPS')
    b += arrow([(FE, 260), (RX - 8, 260)], 'ok', 'Exempt')
    b += arrow([(FE, 375), (RX - 8, 375)], 'bad', 'Block', cross=True)
    b += arrow([(FE, 490), (RX - 8, 490)], 'bad', 'DLP + OCR', cross=True)
    b += arrow([(FC, 550), (FC, 642)], 'log')
    b += legend(820, [('lan', 'l_lan'), ('ok', 'l_ok'), ('bad', 'l_bad'), ('log', 'l_log')], L)
    return svg(860, L['t1'], L['s1'], b)


def a2a(L):
    b = zone(RX - 30, 120, RW + 60, 470, L['agnet'])
    b += box(LX, 300, LW, 150, 'Acme Desk + AgentHub', [L['acme_role'], 'AGENTE_IA · 100.64.1.20'], 'src')
    b += box(FX, 200, FW, 350, 'FortiGate 8.0.2', ['port2 WAN → port1 LAN', 'App Control AI_AGENTES', 'extended-log',
                                                     'send-deny-packet'], 'fgt')
    b += box(RX, 170, RW, 240, 'AGENTES_REGISTRADOS', ['AGT_ANTIFRAUDE · AGT_CONTADOR', 'AGT_RECLUTADOR', 'AGT_SOPORTE_TI',
                                                         'AGT_VIGILANTE'], 'ok')
    b += box(RX, 440, RW, 130, 'helper-sync', ['10.40.1.79', L['unreg']], 'bad')
    b += box(FC - 195, 650, 390, 110, L['applog'], ['Protocol.A2A.Message', 'AI Method · AI Message'], 'log')
    b += arrow([(LE, 375), (FX - 8, 375)], 'lan', 'A2A · TCP 9000')
    b += arrow([(FE, 290), (RX - 8, 290)], 'ok', 'AGENTES_A2A', below='(6) ACCEPT')
    b += arrow([(FE, 505), (RX - 8, 505)], 'bad', 'AGENTES_A2A_NO', below='(7) DENY + RST', cross=True)
    b += arrow([(FC, 550), (FC, 642)], 'log')
    b += legend(820, [('lan', 'l_a2a'), ('ok', 'l_ok2'), ('bad', 'l_bad2'), ('log', 'l_log')], L)
    return svg(860, L['t2'], L['s2'], b)


def mcp_fgt(L):
    b = box(LX, 230, LW, 150, L['agent'], [L['mcpclient'], 'AGENTE_IA · 100.64.1.20'], 'src')
    b += box(LX, 470, LW, 120, L['other'], [L['anywan']], 'log')
    b += box(FX, 200, FW, 390, 'FortiGate 8.0.2', [L['pol'] + ' AGENTE_a_MCP (6)', 'MCP_7000 · TCP 7000', 'App Control MCP_APPCTL',
                                                     'IPS MCP_IPS', L['sig']], 'fgt')
    b += box(RX, 230, RW, 150, L['mcpsrv'], ['10.40.1.210 · TCP 7000', L['tools']], 'ok')
    b += box(RX, 460, RW, 130, L['attack'], ['ping 127.0.0.1; cat /etc/passwd'], 'bad')
    b += box(FC - 195, 670, 390, 110, L['logtitle'], ['aimethod · aifunc · aiargs'], 'log')
    b += arrow([(LE, 305), (FX - 8, 305)], 'ok', 'port2 (WAN)')
    b += arrow([(FE, 305), (RX - 8, 305)], 'ok', 'port1 (LAN)')
    b += arrow([(LE, 530), (FX - 8, 530)], 'bad', 'WAN_a_MCP', below=L['implicit'], cross=True)
    b += arrow([(FE, 525), (RX - 8, 525)], 'bad', 'IPS', below='dropped', cross=True)
    b += arrow([(FC, 590), (FC, 662)], 'log')
    b += legend(840, [('ok', 'l_ok3'), ('bad', 'l_bad3'), ('log', 'l_log')], L)
    return svg(880, L['t3'], L['s3'], b)


def mcp_fwb(L):
    b = box(LX, 190, LW, 170, L['agent'], ['AGENTE_IA · 100.64.1.20', 'MCP → 10.30.1.10/mcp'], 'src')
    b += box(FX, 180, FW, 190, 'FortiGate 8.0.2', ['port2 WAN · port1 LAN'], 'fgt')
    b += box(RX - 20, 150, RW + 30, 250, 'FortiWeb 8.0.8', ['VIP 10.30.1.10:80', 'MCP_SERVER_POLICY', L['sigs'], L['poison']], 'fwb')
    b += box(FX, 580, FW, 130, L['mcpsrv'], ['10.40.1.210 · TCP 7000'], 'ok')
    b += arrow([(LE, 240), (FX - 8, 240)], 'ok', 'AGENTE_a_FWB')
    b += arrow([(FE, 240), (RX - 28, 240)], 'ok', 'MCP_VIP')
    b += arrow([(RX - 20, 320), (FE + 8, 320)], 'ok', 'FWB_a_MCP')
    b += arrow([(FC, 370), (FC, 572)], 'ok', 'port1 · :7000')
    b += arrow([(LX + LW // 2, 360), (LX + LW // 2, 645), (FX - 8, 645)], 'bad', L['direct'], at=((LX + LW // 2, 645), (FX - 8, 645)),
               below=L['disabled'])
    b += f'<path d="M{LX + LW // 2 - 14},486 L{LX + LW // 2 + 14},514 M{LX + LW // 2 + 14},486 L{LX + LW // 2 - 14},514" stroke="{RED}" stroke-width="6" stroke-linecap="round"/>'
    b += legend(800, [('ok', 'l_ok4'), ('bad', 'l_bad4')], L)
    return svg(840, L['t4'], L['s4'], b)


ES = dict(
    desk='Escritorio del empleado', pol='Política', dlp='DLP con OCR', ok_app='IA aprobada: Gemini', bad_app='IA no autorizada: ChatGPT',
    upload='Subida de imagen', card='tarjeta de prueba', logs='prompt · usuario · categoría', l_lan='Tráfico de la LAN',
    l_ok='Permitido', l_bad='Bloqueado', l_log='Registro', t1='Shadow AI: el FortiGate en la salida a Internet',
    s1='Parte 1 · ver la IA que se usa, leer el prompt y decidir cuál se permite',
    agnet='Red de agentes 10.40.1.0/24 (port1)', acme_role='jefe de turno y consola', unreg='no registrado · sin dueño',
    applog='Log de Application Control', l_a2a='Mensajes A2A', l_ok2='Hacia agentes registrados', l_bad2='Hacia el agente intruso',
    t2='Agentes A2A: el FortiGate entre los agentes', s2='Parte 2 · leer qué se piden los agentes y sacar al que no está registrado',
    agent='Acme Desk (agente)', mcpclient='cliente MCP', other='Otro origen', anywan='cualquier IP de la WAN',
    sig='+ firma MCP.Path.Traversal', mcpsrv='Servidor MCP', tools='hora · usuarios · ping · archivos', attack='Llamada con ataque',
    logtitle='Log de Application Control', implicit='deshabilitada', l_ok3='Camino del agente al MCP',
    l_bad3='Bloqueado', t3='MCP con FortiGate: quién llega y qué se bloquea', s3='Parte 3 · solo el agente llega al servidor MCP; el IPS corta el ataque',
    sigs='Firmas JSON + MCP · Alert & Deny', poison='MCP_POLICY · herramientas envenenadas', direct='AGENTE_a_MCP · WAN_a_MCP',
    disabled='deshabilitadas: nadie se salta el WAF', l_ok4='Camino MCP a través del FortiWeb', l_bad4='Camino directo, cerrado',
    t4='MCP con FortiWeb: el WAF entiende lo que pide el agente', s4='Parte 4 · el FortiGate decide quién llega; el FortiWeb revisa qué se pide',
)
EN = dict(
    desk="Employee's desktop", pol='Policy', dlp='DLP with OCR', ok_app='Approved AI: Gemini', bad_app='Unapproved AI: ChatGPT',
    upload='Image upload', card='test card', logs='prompt · user · category', l_lan='LAN traffic',
    l_ok='Allowed', l_bad='Blocked', l_log='Logging', t1='Shadow AI: FortiGate at the Internet edge',
    s1='Part 1 · see which AI is used, read the prompt and decide which one is allowed',
    agnet='Agent network 10.40.1.0/24 (port1)', acme_role='shift lead and console', unreg='unregistered · no owner',
    applog='Application Control log', l_a2a='A2A messages', l_ok2='To registered agents', l_bad2='To the rogue agent',
    t2='A2A agents: FortiGate between the agents', s2='Part 2 · read what agents ask each other and cut off the unregistered one',
    agent='Acme Desk (agent)', mcpclient='MCP client', other='Any other source', anywan='any WAN address',
    sig='+ MCP.Path.Traversal signature', mcpsrv='MCP server', tools='time · users · ping · files', attack='Tool call with an attack',
    logtitle='Application Control log', implicit='disabled', l_ok3="Agent's path to the MCP",
    l_bad3='Blocked', t3='MCP with FortiGate: who gets in and what is blocked', s3='Part 3 · only the agent reaches the MCP server; IPS drops the attack',
    sigs='JSON + MCP signatures · Alert & Deny', poison='MCP_POLICY · poisoned tools', direct='AGENTE_a_MCP · WAN_a_MCP',
    disabled='disabled: nobody bypasses the WAF', l_ok4='MCP path through FortiWeb', l_bad4='Direct path, closed',
    t4='MCP with FortiWeb: a WAF that understands the agent', s4='Part 4 · FortiGate decides who gets in; FortiWeb checks what is asked',
)

POSTS = {'shadow-ai-fortigate': shadow, 'trafico-a2a-agentes-ia-fortigate': a2a,
         'ips-trafico-mcp-fortigate': mcp_fgt, 'mcp-fortiweb-waf-agentes': mcp_fwb}

if __name__ == '__main__':
    for slug, fn in POSTS.items():
        for lang, L, name in (('es', ES, 'arquitectura'), ('en', EN, 'arquitectura-en')):
            out = os.path.join(ROOT, 'public/posts', slug, name)
            open(out + '.svg', 'w').write(fn(L))
            subprocess.run(['rsvg-convert', '-z', '1.25', '-o', out + '.png', out + '.svg'], check=True)
            os.remove(out + '.svg')
            print(out + '.png')
