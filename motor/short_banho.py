"""Short estilo anime: "Mamãe também merece" — banho de espuma com achadinhos do site.

Desenho vetorial (cairo) + narração pt-BR (edge-tts) + cartões dos produtos reais do site.
Uso (no GitHub, onde a voz edge-tts e as fotos das lojas funcionam):
    python motor/short_banho.py exemplos/short-banho.mp4
"""
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import vitrine as V  # noqa: E402
import institucional as I  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, I.SR
RAIZ = AQUI.parent
OFERTAS = RAIZ / "site" / "ofertas.json"

# (cena, fala, produtos que aparecem)
ROTEIRO = [
    ("noite", "Nove da noite. As crianças finalmente dormiram.", []),
    ("vinho", "E o vinho? No copo térmico. Ninguém precisa saber.", ["amz-B0BTHRMZV4"]),
    ("mascara", "Máscara reconstrutora no cabelo...", ["ml-1AaeNbV"]),
    ("escova", "e uma escova massageadora, porque ela merece.", ["shopee-42809403599"]),
    ("banheiro", "Tudo organizado na prateleira nova, e o tapete fofinho esperando.", ["ml-2KaSVkz", "shopee-19425514427"]),
    ("cta", "Mãe também merece. Esses achadinhos estão no Descontou. Link na bio!", []),
]
LEGENDAS = {
    "noite": ("21H.", "AS CRIANÇAS DORMIRAM."),
    "vinho": ("VINHO?", "NO COPO TÉRMICO 🤫"),
    "mascara": ("MÁSCARA", "NO CABELO"),
    "escova": ("MASSAGEM", "NO COURO CABELUDO"),
    "banheiro": ("TUDO NO", "LUGAR CERTO"),
}

# ---------------- cores ----------------
def rgb(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

PAREDE1, PAREDE2 = "#2E2A5C", "#4B3F7A"
REJUNTE = "#5A4E8C"
PELE, PELE_S = "#FFE3D3", "#F4C2AE"
CONTORNO = "#3B2430"
CABELO, CABELO_S = "#4A2B2B", "#6B3D3A"
TOALHA, TOALHA_S = "#FFD6E2", "#F2AFC4"
ROSA = "#F7A8C0"
BANHEIRA, BANHEIRA_S = "#F7F4FF", "#D9D2F0"
ESPUMA, ESPUMA_S = "#FFFFFF", "#E3E8FF"
VINHO = "#7A1734"


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


# ---------------- desenho ----------------
def contorno(c, w=5):
    c.set_source_rgba(*rgb(CONTORNO))
    c.set_line_width(w)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()


def preencher(c, cor, linha=5):
    c.set_source_rgba(*rgb(cor) if isinstance(cor, str) else cor)
    c.fill_preserve()
    contorno(c, linha)


def elipse(c, x, y, rx, ry):
    c.save()
    c.translate(x, y)
    c.scale(rx, ry)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()


def rret(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


random.seed(7)
ESTRELAS = [(random.uniform(650, 970), random.uniform(400, 640), random.uniform(1.5, 3.5), random.uniform(0, 6)) for _ in range(22)]
PREDIOS = []
x = 630
while x < 990:
    w = random.randint(34, 70)
    PREDIOS.append((x, random.randint(600, 700), w))
    x += w + random.randint(2, 8)
JANELAS_PREDIO = [(random.random(), random.random()) for _ in range(200)]
BOLHAS = [(random.uniform(160, 920), random.uniform(1150, 1240), random.uniform(22, 58)) for _ in range(46)]
BOLHAS_VOO = [(random.uniform(200, 900), random.uniform(0, 1), random.uniform(6, 16), random.uniform(0.6, 1.3)) for _ in range(14)]


def cenario(c, t):
    # parede de azulejos
    g = cairo.LinearGradient(0, 0, 0, 1560)
    g.add_color_stop_rgba(0, *rgb(PAREDE1))
    g.add_color_stop_rgba(1, *rgb(PAREDE2))
    c.rectangle(-700, -700, W + 1400, 2260)
    c.set_source(g)
    c.fill()
    c.set_source_rgba(*rgb(REJUNTE, 0.55))
    c.set_line_width(3)
    for yy in range(-470, 1560, 110):
        c.move_to(-700, yy); c.line_to(W + 700, yy)
    for i, yy in enumerate(range(-470, 1560, 110)):
        for xx in range(-715 if i % 2 else -660, W + 700, 110):
            c.move_to(xx, yy); c.line_to(xx, yy + 110)
    c.stroke()
    # luz quente das velas na parede
    rg = cairo.RadialGradient(230, 1150, 20, 230, 1150, 520)
    fl = 0.30 + 0.04 * math.sin(t * 9) + 0.03 * math.sin(t * 13.7)
    rg.add_color_stop_rgba(0, 1, 0.72, 0.38, fl)
    rg.add_color_stop_rgba(1, 1, 0.72, 0.38, 0)
    c.rectangle(0, 0, W, H); c.set_source(rg); c.fill()
    # janela com lua e cidade
    rret(c, 620, 380, 360, 380, 26)
    gc = cairo.LinearGradient(0, 380, 0, 760)
    gc.add_color_stop_rgba(0, *rgb("#0E1240")); gc.add_color_stop_rgba(1, *rgb("#3A2E6E"))
    c.set_source(gc); c.fill_preserve(); contorno(c, 10)
    c.save(); rret(c, 620, 380, 360, 380, 26); c.clip()
    for sx, sy, sr, ph in ESTRELAS:
        a = 0.5 + 0.5 * math.sin(t * 2.2 + ph)
        c.arc(sx, sy, sr, 0, 2 * math.pi); c.set_source_rgba(1, 1, 0.9, 0.35 + 0.6 * a); c.fill()
    rgl = cairo.RadialGradient(880, 470, 30, 880, 470, 130)
    rgl.add_color_stop_rgba(0, 1, 0.97, 0.85, 0.55); rgl.add_color_stop_rgba(1, 1, 0.97, 0.85, 0)
    c.rectangle(620, 380, 360, 380); c.set_source(rgl); c.fill()
    c.arc(880, 470, 46, 0, 2 * math.pi); c.set_source_rgba(*rgb("#FFF4C9")); c.fill()
    c.arc(898, 458, 40, 0, 2 * math.pi); c.set_source_rgba(*rgb("#1A1A4E")); c.fill()  # lua crescente
    for i, (bx, by, bw) in enumerate(PREDIOS):
        c.rectangle(bx, by, bw, 760 - by); c.set_source_rgba(*rgb("#1B1640")); c.fill()
        for jx in range(bx + 6, bx + bw - 10, 14):
            for jy in range(by + 10, 750, 20):
                r1, r2 = JANELAS_PREDIO[(jx * 7 + jy) % 200]
                if r1 > 0.55:
                    c.rectangle(jx, jy, 7, 9); c.set_source_rgba(1, 0.85, 0.45, 0.5 + 0.4 * r2); c.fill()
    c.restore()
    # caixilho
    c.move_to(800, 380); c.line_to(800, 760); c.move_to(620, 570); c.line_to(980, 570); contorno(c, 8)
    # prateleira (produto) com frascos
    for yy in (600, 790):
        rret(c, 80, yy, 320, 22, 8); preencher(c, "#DCE6F2", 4)
        c.move_to(110, yy + 22); c.line_to(110, yy + 50); c.move_to(370, yy + 22); c.line_to(370, yy + 50); contorno(c, 6)
    frascos = [(110, 600, 50, 110, "#B8E0D2"), (175, 600, 42, 80, "#FFD6A5"), (232, 600, 58, 130, "#CDB4DB"),
               (305, 600, 40, 95, "#FFC8DD"), (110, 790, 70, 70, "#A2D2FF"), (200, 790, 46, 120, "#FFAFCC"),
               (262, 790, 54, 90, "#BDE0FE"), (330, 790, 40, 60, "#E9EDC9")]
    for fx, fy, fw, fh, cor in frascos:
        rret(c, fx, fy - fh, fw, fh, 12); preencher(c, cor, 4)
        rret(c, fx + fw * 0.3, fy - fh - 18, fw * 0.4, 20, 5); preencher(c, "#FFFFFF", 3)
    # planta em vaso (canto direito)
    for i in range(7):
        a = -1.0 + i * 0.33 + 0.05 * math.sin(t * 1.4 + i)
        x0, y0 = 1010, 1450
        c.move_to(x0, y0)
        c.curve_to(x0 + 40 * math.sin(a), y0 - 80, x0 + 90 * math.sin(a), y0 - 160, x0 + 100 * math.sin(a), y0 - 230 - i * 6)
        c.set_source_rgba(*rgb("#4E9A6B")); c.set_line_width(8); c.stroke()
        elipse(c, x0 + 100 * math.sin(a), y0 - 236 - i * 6, 26, 14); preencher(c, "#7BC48F", 3)
    rret(c, 950, 1440, 120, 130, 22); preencher(c, "#E7C6A5", 5)
    # chão
    c.rectangle(-700, 1560, W + 1400, H - 1560 + 700); c.set_source_rgba(*rgb("#2A2346")); c.fill()
    c.set_source_rgba(*rgb("#3C3263", 0.8)); c.set_line_width(3)
    for xx in range(-700, W + 800, 160):
        c.move_to(xx, 1560); c.line_to(xx - 160, H + 400)
    c.stroke()
    # tapete (produto)
    rret(c, 110, 1740, 440, 120, 50); preencher(c, "#FFC2D4", 5)
    for i in range(9):
        c.move_to(150 + i * 45, 1760); c.line_to(150 + i * 45, 1840)
    c.set_source_rgba(1, 1, 1, 0.5); c.set_line_width(5); c.stroke()


def banheira_fundo(c):
    # parte de trás da banheira (atrás da mãe)
    c.move_to(150, 1170); c.curve_to(150, 1100, 300, 1090, 540, 1090); c.curve_to(780, 1090, 930, 1100, 930, 1170)
    c.close_path(); preencher(c, BANHEIRA_S, 6)


def banheira_frente(c, t):
    # corpo da banheira
    c.move_to(130, 1180); c.line_to(950, 1180)
    c.curve_to(950, 1420, 860, 1540, 700, 1550); c.line_to(380, 1550)
    c.curve_to(220, 1540, 130, 1420, 130, 1180); c.close_path()
    g = cairo.LinearGradient(130, 0, 950, 0)
    g.add_color_stop_rgba(0, *rgb(BANHEIRA_S)); g.add_color_stop_rgba(0.35, *rgb(BANHEIRA)); g.add_color_stop_rgba(1, *rgb(BANHEIRA_S))
    c.set_source(g); c.fill_preserve(); contorno(c, 7)
    rret(c, 110, 1162, 860, 40, 20); preencher(c, BANHEIRA, 6)
    for px in (230, 850):                     # pés
        c.move_to(px - 30, 1530); c.curve_to(px - 40, 1590, px + 40, 1590, px + 30, 1530); preencher(c, "#E9C46A", 5)
    # brilho
    c.move_to(220, 1260); c.curve_to(230, 1380, 280, 1460, 340, 1500)
    c.set_source_rgba(1, 1, 1, 0.8); c.set_line_width(12); c.stroke()
    # velas na borda
    for i, (vx, vh) in enumerate([(165, 70), (220, 100), (270, 55)]):
        rret(c, vx, 1162 - vh, 40, vh, 8); preencher(c, "#FFF1D6", 4)
        fl = 1 + 0.12 * math.sin(t * 11 + i * 2) + 0.08 * math.sin(t * 17 + i)
        fx, fy = vx + 20, 1162 - vh - 12
        c.move_to(fx, fy - 30 * fl); c.curve_to(fx + 14, fy - 10, fx + 10, fy + 6, fx, fy + 6)
        c.curve_to(fx - 10, fy + 6, fx - 14, fy - 10, fx, fy - 30 * fl)
        c.set_source_rgba(*rgb("#FFB703")); c.fill()
        elipse(c, fx, fy - 4, 4, 8); c.set_source_rgba(1, 1, 0.85, 1); c.fill()


def espuma(c, t):
    for i, (bx, by, br) in enumerate(BOLHAS):
        dy = 4 * math.sin(t * 1.8 + i)
        c.arc(bx, by + dy, br, 0, 2 * math.pi)
        c.set_source_rgba(*rgb(ESPUMA)); c.fill_preserve()
        c.set_source_rgba(*rgb(ESPUMA_S)); c.set_line_width(3); c.stroke()
        c.arc(bx - br * 0.35, by + dy - br * 0.35, br * 0.18, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 1); c.fill()
    for i, (bx, ph, br, vel) in enumerate(BOLHAS_VOO):   # bolhas subindo
        k = (t * 0.12 * vel + ph) % 1
        y = 1150 - k * 700
        x = bx + 30 * math.sin(t * 2 + i)
        c.arc(x, y, br, 0, 2 * math.pi)
        c.set_source_rgba(0.85, 0.95, 1, 0.55 * (1 - k)); c.set_line_width(3); c.stroke()
        c.arc(x - br * 0.3, y - br * 0.3, br * 0.2, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.7 * (1 - k)); c.fill()


def vapor(c, t):
    for i in range(4):
        k = (t * 0.18 + i * 0.25) % 1
        x0 = 300 + i * 170
        y0 = 1080 - k * 500
        c.move_to(x0, y0 + 160)
        c.curve_to(x0 - 50, y0 + 100, x0 + 50, y0 + 50, x0, y0)
        c.set_source_rgba(1, 1, 1, 0.22 * math.sin(math.pi * k)); c.set_line_width(26); c.stroke()


def mae(c, t, estado):
    """Mãe no banho, estilo anime. estado: dict com gole(0..1), olhos_fechados, escova(0..1), pisca."""
    cx, cy = 560, 980
    c.save()
    inc = 0.04 * math.sin(t * 0.9)
    c.translate(cx, cy + 6 * math.sin(t * 1.2)); c.rotate(inc); c.translate(-cx, -cy)
    # ombros/pescoço
    c.move_to(410, 1180); c.curve_to(420, 1110, 480, 1090, 525, 1080); c.line_to(595, 1080)
    c.curve_to(640, 1090, 700, 1110, 710, 1180); c.close_path(); preencher(c, PELE, 5)
    c.rectangle(528, 1040, 64, 60); c.set_source_rgba(*rgb(PELE)); c.fill()
    c.move_to(528, 1040); c.line_to(528, 1082); c.move_to(592, 1040); c.line_to(592, 1082); contorno(c, 5)
    # cabelo atrás (mechas saindo da toalha)
    c.move_to(455, 930); c.curve_to(430, 1000, 440, 1060, 470, 1090); c.line_to(500, 1060)
    c.curve_to(480, 1010, 480, 960, 490, 930); c.close_path(); preencher(c, CABELO, 4)
    # rosto
    c.move_to(470, 930); c.curve_to(468, 1010, 510, 1062, 560, 1066); c.curve_to(610, 1062, 652, 1010, 650, 930)
    c.curve_to(650, 860, 610, 830, 560, 830); c.curve_to(510, 830, 470, 860, 470, 930); c.close_path()
    preencher(c, PELE, 5)
    # franja
    c.move_to(478, 900); c.curve_to(500, 870, 520, 905, 540, 880); c.curve_to(560, 905, 585, 870, 600, 895)
    c.curve_to(620, 870, 640, 900, 645, 905); c.line_to(640, 850); c.line_to(480, 850); c.close_path()
    preencher(c, CABELO, 4)
    # toalha turbante
    c.move_to(455, 900); c.curve_to(430, 800, 500, 690, 600, 700); c.curve_to(700, 710, 700, 830, 665, 905)
    c.curve_to(620, 860, 500, 860, 455, 900); c.close_path(); preencher(c, TOALHA, 5)
    c.move_to(500, 840); c.curve_to(540, 760, 620, 740, 660, 800); contorno(c, 4)
    c.move_to(470, 880); c.curve_to(520, 800, 600, 790, 650, 850); contorno(c, 4)
    elipse(c, 600, 712, 44, 26); preencher(c, TOALHA_S, 4)
    if estado.get("mascara"):              # gotinhas brilhando = máscara agindo
        for i in range(5):
            a = 0.5 + 0.5 * math.sin(t * 4 + i * 1.3)
            sx, sy = 500 + i * 40, 760 + (i % 2) * 40
            c.move_to(sx, sy - 14 * a); c.line_to(sx + 4, sy); c.line_to(sx, sy + 14 * a); c.line_to(sx - 4, sy); c.close_path()
            c.set_source_rgba(1, 1, 1, 0.9 * a); c.fill()
    # blush
    for bx in (505, 615):
        elipse(c, bx, 990, 26, 12); c.set_source_rgba(*rgb("#FF8FA3", 0.45)); c.fill()
    # olhos
    fechado = estado.get("olhos_fechados", False) or estado.get("pisca", False)
    for ex, lado in ((520, -1), (600, 1)):
        if fechado:
            c.move_to(ex - 26, 950); c.curve_to(ex - 10, 966, ex + 10, 966, ex + 26, 950); contorno(c, 5)
            c.move_to(ex + 22 * lado, 952); c.line_to(ex + 32 * lado, 944); contorno(c, 4)
        else:
            elipse(c, ex, 950, 24, 30); c.set_source_rgba(1, 1, 1, 1); c.fill()
            elipse(c, ex, 954, 18, 26)
            gi = cairo.LinearGradient(0, 928, 0, 980)
            gi.add_color_stop_rgba(0, *rgb("#3A1F3D")); gi.add_color_stop_rgba(1, *rgb("#B5568A"))
            c.set_source(gi); c.fill()
            elipse(c, ex, 956, 9, 13); c.set_source_rgba(*rgb("#1B0E1C")); c.fill()
            elipse(c, ex - 7, 942, 7, 9); c.set_source_rgba(1, 1, 1, 1); c.fill()
            c.arc(ex + 8, 966, 3.5, 0, 2 * math.pi); c.fill()
            c.move_to(ex - 28, 925); c.curve_to(ex - 10, 912, ex + 12, 912, ex + 30, 924)
            c.set_source_rgba(*rgb(CONTORNO)); c.set_line_width(7); c.stroke()
            c.move_to(ex + 26 * lado, 926); c.line_to(ex + 36 * lado, 916); contorno(c, 4)
        c.move_to(ex - 24, 902); c.curve_to(ex - 8, 894, ex + 8, 894, ex + 24, 900); contorno(c, 4)   # sobrancelha
    # nariz e boca
    c.move_to(560, 985); c.line_to(556, 1000); contorno(c, 3)
    if estado.get("gole", 0) > 0.5:
        elipse(c, 560, 1025, 8, 6); preencher(c, "#E07A8B", 3)
    else:
        c.move_to(540, 1020); c.curve_to(552, 1034, 568, 1034, 580, 1020); contorno(c, 4)
    # braço direito com o copo (Stanley rosa)
    g = estado.get("gole", 0.0)
    hx = 760 - 80 * g
    hy = 1150 - 30 * g
    c.move_to(690, 1180); c.curve_to(730, 1150, hx - 20, hy + 60, hx, hy + 30)
    c.set_source_rgba(*rgb(PELE)); c.set_line_width(46); c.stroke_preserve()
    c.save(); c.set_line_width(56); c.set_source_rgba(*rgb(CONTORNO)); c.restore()
    c.save()
    c.translate(hx, hy); c.rotate(-0.95 * g)
    c.move_to(-34, -110); c.line_to(34, -110); c.line_to(26, 40); c.line_to(-26, 40); c.close_path()
    preencher(c, "#F2A7B8", 5)
    rret(c, -40, -128, 80, 22, 8); preencher(c, "#E68AA0", 4)
    c.move_to(14, -128); c.line_to(26, -190 - 40 * g); c.set_source_rgba(*rgb("#E68AA0")); c.set_line_width(9); c.stroke()
    c.move_to(30, -80); c.curve_to(70, -80, 70, -10, 30, -10); c.set_source_rgba(*rgb(CONTORNO)); c.set_line_width(10); c.stroke()
    c.move_to(-20, -60); c.line_to(-20, 0); c.set_source_rgba(1, 1, 1, 0.6); c.set_line_width(7); c.stroke()
    elipse(c, 0, 10, 40, 30); preencher(c, PELE, 4)   # mão
    c.restore()
    # braço esquerdo com a escova massageadora
    e = estado.get("escova", 0.0)
    if e > 0:
        bx = 430 + 30 * math.sin(t * 6) * e
        by = 1150 - 330 * e
        c.move_to(420, 1180); c.curve_to(380, 1100, bx - 30, by + 120, bx, by + 40)
        c.set_source_rgba(*rgb(PELE)); c.set_line_width(46); c.stroke()
        c.save(); c.translate(bx, by)
        elipse(c, 0, -10, 46, 36); preencher(c, "#C3B1E1", 5)
        for i in range(-3, 4):
            for j in range(-2, 2):
                c.arc(i * 11, -14 + j * 11, 3, 0, 2 * math.pi); c.set_source_rgba(*rgb("#8E7CC3")); c.fill()
        elipse(c, 0, 28, 30, 22); preencher(c, PELE, 4)
        c.restore()
    c.restore()


def coracoes(c, t, k):
    if k <= 0:
        return
    for i in range(5):
        p = (t * 0.5 + i * 0.2) % 1
        x = 700 + 60 * math.sin(i * 2.1 + t * 2)
        y = 860 - p * 260
        s = 16 + 6 * i % 10
        c.save(); c.translate(x, y); c.scale(s / 20, s / 20)
        c.move_to(0, 6); c.curve_to(-22, -10, -10, -26, 0, -12); c.curve_to(10, -26, 22, -10, 0, 6)
        c.set_source_rgba(1, 0.45, 0.62, k * (1 - p)); c.fill(); c.restore()


# ---------------- produtos ----------------
def _ofertas():
    try:
        return {o["id"]: o for o in json.loads(OFERTAS.read_text(encoding="utf-8"))["ofertas"]}
    except Exception:
        return {}


OFS = _ofertas()


def foto_produto(pid, tmp):
    local = RAIZ / "exemplos" / "fotos" / f"{pid}.jpg"
    if local.exists():
        return Image.open(local).convert("RGB")
    o = OFS.get(pid, {})
    url = o.get("imagem")
    if url:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            dados = urllib.request.urlopen(req, timeout=20).read()
            p = tmp / f"{pid}.img"
            p.write_bytes(dados)
            return Image.open(p).convert("RGB")
        except Exception as e:
            print(f"[banho] sem foto para {pid}: {e}")
    return Image.new("RGB", (400, 400), "#EEEEEE")


def cartao(pid, foto):
    o = OFS.get(pid, {"titulo": pid, "loja": "", "preco": 0, "preco_antigo": 0})
    cw, chh = 470, 220
    card = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, cw - 1, chh - 1], radius=28, fill="white", outline=V.TINTA, width=5)
    f = foto.copy(); f.thumbnail((170, 170))
    card.paste(f, (25 + (170 - f.width) // 2, 25 + (170 - f.height) // 2))
    tit = o["titulo"]
    ft = V._f("texto7", 30)
    linhas = V._quebrar(d, tit, ft, cw - 230, 3)
    for i, ln in enumerate(linhas):
        d.text((215, 28 + i * 38), ln, font=ft, fill=V.TINTA)
    p = V._pct(o) if o.get("preco") and o.get("preco_antigo") else 0
    if p:
        V._etiqueta(d, 215, 148, f"−{p}%", V._f("painel", 52), fundo=V.VERM, cor=V.BRANCO, pad=(16, 6))
    else:
        V._etiqueta(d, 215, 152, "NA " + o.get("loja", "LOJA").upper(), V._f("painel", 40), fundo=V.AMAR, pad=(14, 6))
    return card


# ---------------- montagem ----------------
def cairo_para_pil(surf):
    buf = surf.get_data()
    return Image.frombuffer("RGBA", (W, H), bytes(buf), "raw", "BGRA", 0, 1)


def legenda(img, l1, l2, k):
    if k <= 0:
        return
    cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    f1 = V._f("painel", 120)
    d.text((V.M, 120), l1, font=f1, fill="white", stroke_width=10, stroke_fill=V.TINTA)
    f2 = V._f("painel", 86)
    while d.textlength(l2.replace(" 🤫", ""), font=f2) > W - 2 * V.M - 40 and f2.size > 50:
        f2 = V._f("painel", f2.size - 4)
    V._etiqueta(d, V.M, 260, l2.replace(" 🤫", ""), f2, fundo=V.AMAR, cor=V.TINTA, pad=(20, 10))
    if k < 1:
        cam.putalpha(cam.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(cam, (0, int(40 * (1 - k))))


def cena_cta(t):
    q = I.Quadro(V.VERM)
    q.camada(lambda dr, c: dr.text((V.M, 420), "MÃE TAMBÉM", font=V._f("painel", 170), fill=V.BRANCO), t, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 600), "MERECE.", font=V._f("painel", 210), fill=V.TINTA), t, 0.15)
    q.camada(lambda dr, c: dr.text((V.M, 870), "Achadinhos com desconto no", font=V._f("texto7", 52), fill=V.BRANCO), t, 0.45)
    q.camada(lambda dr, c: dr.text((V.M, 940), "DESCONTOU.", font=V._f("painel", 140), fill=V.BRANCO), t, 0.6)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 1140, "LINK NA BIO", V._f("painel", 150), fundo=V.AMAR, pad=(32, 18)), t, 0.85)
    def rod(dr, c):
        dr.text((V.M, 1420), V.SITE, font=V._f("mono6", 54), fill=V.BRANCO)
        dr.text((V.M, 1500), V.INSTAGRAM, font=V._f("mono", 48), fill=V.BRANCO)
        dr.line([V.M, 1720, W - V.M, 1720], fill=V.BRANCO, width=3)
        dr.text((V.M, 1750), "#publi · Links de afiliado · Preço pode mudar", font=V._f("mono", 30), fill=V.BRANCO)
    q.camada(rod, t, 1.1)
    return q.img


def quadro(cena, t, td, dur, cartoes):
    """t = tempo global, td = tempo dentro da cena."""
    if cena == "cta":
        return cena_cta(td)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    c.set_source_rgba(*rgb(PAREDE1)); c.paint()
    # câmera: zoom lento + enquadramento por cena
    alvo = {"noite": (540, 1000, 1.00), "vinho": (600, 980, 1.18), "mascara": (560, 880, 1.28),
            "escova": (540, 920, 1.22), "banheiro": (420, 1180, 1.0)}[cena]
    z = alvo[2] * (1 + 0.04 * td / max(dur, 1))
    c.translate(W / 2, H / 2 + 120); c.scale(z, z); c.translate(-alvo[0], -alvo[1])
    cenario(c, t)
    banheira_fundo(c)
    estado = {"pisca": (t % 3.7) < 0.12}
    if cena == "noite":
        estado["olhos_fechados"] = td > 0.8
    if cena == "vinho":
        g = ease_io((td - 0.6) / 0.6) - ease_io((td - 2.2) / 0.6)
        estado["gole"] = max(0.0, g)
    if cena in ("mascara", "escova", "banheiro"):
        estado["mascara"] = True
    if cena == "escova":
        estado["escova"] = ease_io(td / 0.6)
        estado["olhos_fechados"] = td > 0.7
    mae(c, t, estado)
    espuma(c, t)
    banheira_frente(c, t)
    vapor(c, t)
    coracoes(c, t, 1.0 if cena in ("escova", "noite") and td > 1 else 0.0)
    img = cairo_para_pil(surf).copy()
    # vinheta
    l1, l2 = LEGENDAS[cena]
    legenda(img, l1, l2, ease(td / 0.35))
    for i, card in enumerate(cartoes):
        k = ease((td - 0.5 - i * 0.5) / 0.35)
        if k > 0:
            x = W - card.width - 40 + int((1 - k) * 600)
            y = 1430 - i * 250 if len(cartoes) > 1 else 1430
            sombra = Image.new("RGBA", card.size, (0, 0, 0, 90))
            sombra.putalpha(card.getchannel("A").point(lambda v: int(v * 0.35)))
            img.alpha_composite(sombra, (x + 10, y + 12))
            img.alpha_composite(card, (x, y))
    return img


def gerar(destino: Path):
    tmp = Path(tempfile.mkdtemp(prefix="banho-"))
    try:
        cartoes = {pid: cartao(pid, foto_produto(pid, tmp)) for _, _, ps in ROTEIRO for pid in ps}
        falas = [I.narrar(txt, tmp / f"f{i}.wav") for i, (_, txt, _) in enumerate(ROTEIRO)]
        lead, respiro = 0.2, 0.45
        dur = [round((lead + len(f) / SR + respiro) * FPS) / FPS for f in falas]
        dur[-1] += 1.3
        total = sum(dur)
        n = int(round(total * SR))
        voz = np.zeros(n)
        ini = 0.0
        for i, f in enumerate(falas):
            off = int((ini + lead) * SR)
            k = min(len(f), n - off)
            voz[off:off + k] += f[:k]
            ini += dur[i]
        tr = I.trilha(total, bpm=88)
        tr = np.pad(tr, (0, max(0, n - len(tr))))[:n]
        env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
        duck = 1 - 0.6 * np.clip(env / 0.05, 0, 1)
        mix = voz + tr * 0.26 * duck
        mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
        wav = tmp / "audio.wav"
        I.gravar(wav, mix)
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast",
                                 "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                                 "-movflags", "+faststart", str(destino)], stdin=subprocess.PIPE)
        tg = 0.0
        for (cena, _, ps), d in zip(ROTEIRO, dur):
            cs = [cartoes[p] for p in ps]
            for q in range(int(round(d * FPS))):
                td = q / FPS
                proc.stdin.write(quadro(cena, tg + td, td, d, cs).convert("RGB").tobytes())
            tg += d
        proc.stdin.close()
        proc.wait()
        print(f"[ok] {destino} — {total:.1f} s: " + ", ".join(f"{c}={d:.2f}" for (c, _, _), d in zip(ROTEIRO, dur)))
        destino.with_suffix(".txt").write_text(
            "Mãe também merece 🛁🍷 Achadinhos de autocuidado #shorts\n---\n"
            "Nove da noite, as crianças dormiram… hora do banho de espuma! 🛁\n"
            "Os achadinhos do vídeo (copo térmico, máscara de cabelo, escova massageadora, prateleira e tapete de banheiro) "
            "estão no Descontou, com desconto conferido e link direto da loja.\n\n"
            "👉 Todas as ofertas: https://descontouofertas.com.br\n📸 Instagram: @descontouofertas__\n\n"
            "Os preços mudam rápido: confira sempre o valor na loja.\n"
            "#publi: alguns links são de afiliado — você não paga nada a mais.\n\n#achadinhos #autocuidado #banheiro #ofertas",
            encoding="utf-8")
        return destino
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    gerar(Path(sys.argv[1] if len(sys.argv) > 1 else "short-banho.mp4"))
