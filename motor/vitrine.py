"""Cenas do vídeo no estilo "Vitrine" do novo site: papel claro, filetes pretos, títulos de painel,
preço em fonte de cupom fiscal sobre etiqueta amarela e bloco vermelho de desconto.

Usado por video.py quando ESTILO=vitrine.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTES = Path(__file__).resolve().parent / "fontes"
W, H = 1080, 1920
PAPEL, TINTA, VERM, AMAR, CINZA, BRANCO = "#F4F4F0", "#0E0E0E", "#FF3B1F", "#FFD60A", "#5E5E58", "#FFFFFF"
DET = VERM      # cor dos detalhes (faixa, filetes, molduras, etiquetas, fundo final)
M = 64          # margem lateral
LINHA = 5       # espessura dos filetes
INSTAGRAM = "@descontouofertas__"
SITE = "descontouofertas.com.br"


def _f(nome: str, tam: int) -> ImageFont.FreeTypeFont:
    arq, peso = {"painel": ("BigShouldersDisplay-VF.ttf", 900), "painel7": ("BigShouldersDisplay-VF.ttf", 700),
                 "texto": ("InterTight-VF.ttf", 600), "texto7": ("InterTight-VF.ttf", 700),
                 "mono": ("IBMPlexMono-Regular.ttf", None), "mono6": ("IBMPlexMono-SemiBold.ttf", None)}[nome]
    f = ImageFont.truetype(str(FONTES / arq), tam)
    if peso:
        f.set_variation_by_axes([peso])
    return f


def _brl(v: float) -> str:
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(o):
    a, p = float(o.get("preco_antigo") or 0), float(o.get("preco") or 0)
    return round((1 - p / a) * 100) if a > p > 0 else 0


def _sem_preco(o):
    return bool(o.get("sem_preco")) or not float(o.get("preco") or 0)


def _quebrar(d, txt, f, largura, max_linhas):
    palavras, linhas, atual = txt.split(), [], ""
    for p in palavras:
        teste = f"{atual} {p}".strip()
        if d.textlength(teste, font=f) > largura and atual:
            linhas.append(atual)
            atual = p
        else:
            atual = teste
    if atual:
        linhas.append(atual)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
        while d.textlength(linhas[-1] + "…", font=f) > largura and linhas[-1]:
            linhas[-1] = linhas[-1][:-1]
        linhas[-1] += "…"
    return linhas


def _texto_ajustado(d, txt, nome, tam, largura, max_linhas, minimo=40):
    """Maior tamanho em que o texto cabe em `max_linhas` linhas."""
    while tam > minimo:
        f = _f(nome, tam)
        linhas = _quebrar(d, txt, f, largura, 99)
        if len(linhas) <= max_linhas:
            return f, linhas
        tam -= 6
    f = _f(nome, minimo)
    return f, _quebrar(d, txt, f, largura, max_linhas)


def _hoje():
    return (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%d.%m")


def _faixa(d, esquerda, direita):
    """Faixa preta de cima, como o letreiro "ao vivo" do site."""
    d.rectangle([0, 0, W, 112], fill=DET)
    d.ellipse([M, 46, M + 20, 66], fill=BRANCO)
    d.text((M + 38, 36), esquerda, font=_f("mono6", 34), fill=BRANCO)
    f = _f("painel", 52)
    d.text((W - M - d.textlength(direita, font=f), 26), direita, font=f, fill=BRANCO)


def _foto(img, foto, caixa, margem=50):
    x0, y0, x1, y1 = caixa
    d = ImageDraw.Draw(img)
    d.rectangle(caixa, fill=BRANCO, outline=DET, width=LINHA)
    if foto is None:
        f = _f("mono", 40)
        t = "FOTO DO PRODUTO"
        d.text(((x0 + x1 - d.textlength(t, font=f)) / 2, (y0 + y1) / 2 - 20), t, font=f, fill=CINZA)
        return
    fo = foto.copy()
    fo.thumbnail((x1 - x0 - 2 * margem, y1 - y0 - 2 * margem))
    img.paste(fo, (int(x0 + (x1 - x0 - fo.width) / 2), int(y0 + (y1 - y0 - fo.height) / 2)),
              fo if fo.mode == "RGBA" else None)


def _bloco_desconto(d, x, y, p, tam=150):
    f = _f("painel", tam)
    t = f"−{p}%"
    bb = d.textbbox((0, 0), t, font=f)
    pad = int(tam * 0.16)
    d.rectangle([x, y, x + bb[2] - bb[0] + 2 * pad, y + bb[3] - bb[1] + 2 * pad], fill=AMAR)
    d.text((x + pad - bb[0], y + pad - bb[1]), t, font=f, fill=TINTA)


def _etiqueta(d, x, y, txt, f, fundo=AMAR, cor=TINTA, pad=(22, 12)):
    bb = d.textbbox((0, 0), txt, font=f)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    d.rectangle([x, y, x + w + 2 * pad[0], y + h + 2 * pad[1]], fill=fundo)
    d.text((x + pad[0] - bb[0], y + pad[1] - bb[1]), txt, font=f, fill=cor)
    return x + w + 2 * pad[0], y + h + 2 * pad[1]


def _rotulo(o):
    nicho = (o.get("nicho") or "").upper()
    return f"{o['loja'].upper()}" + (f" · {nicho}" if nicho else "")


def cena_gancho(o):
    img = Image.new("RGB", (W, H), PAPEL)
    d = ImageDraw.Draw(img)
    # selo D + marca
    s = 220
    d.rectangle([(W - s) / 2, 560, (W + s) / 2, 560 + s], fill=VERM)
    f = _f("painel", 190)
    bb = d.textbbox((0, 0), "D", font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 560 + (s - (bb[3] - bb[1])) / 2 - bb[1]), "D", font=f, fill=BRANCO)
    fm = _f("painel", 200)
    marca = "DESCONTOU"
    wm = d.textlength(marca, font=fm) + d.textlength(".", font=fm)
    x = (W - wm) / 2
    d.text((x, 840), marca, font=fm, fill=TINTA)
    d.text((x + d.textlength(marca, font=fm), 840), ".", font=fm, fill=VERM)
    fr = _f("mono6", 40)
    t = f"ACHADO DO DIA · {_hoje()}"
    tw = d.textlength(t, font=fr)
    _etiqueta(d, (W - tw) / 2 - 26, 1110, t, fr, fundo=DET, cor=BRANCO, pad=(26, 16))
    d.line([M, 1700, W - M, 1700], fill=DET, width=LINHA)
    fb = _f("mono", 32)
    d.text((M, 1730), "AO VIVO · OFERTA VERIFICADA", font=fb, fill=TINTA)
    d.text((W - M - d.textlength(INSTAGRAM, font=fb), 1730), INSTAGRAM, font=fb, fill=TINTA)
    return img


def cena_produto(o, foto):
    img = Image.new("RGB", (W, H), PAPEL)
    d = ImageDraw.Draw(img)
    _faixa(d, _rotulo(o), "DESCONTOU.")
    _foto(img, foto, (M, 172, W - M, 1250), margem=60)
    p = 0 if _sem_preco(o) else _pct(o)
    if p:
        _bloco_desconto(d, M, 172, p, 150)
    f, linhas = _texto_ajustado(d, o["titulo"].upper(), "painel", 132, W - 2 * M, 3, 70)
    y = 1310
    for linha in linhas:
        d.text((M, y), linha, font=f, fill=TINTA)
        y += int(f.size * 0.98)
    d.line([M, 1760, W - M, 1760], fill=DET, width=LINHA)
    fb = _f("mono6", 36)
    d.text((M, 1790), "PREÇO CONFERIDO NA LOJA", font=fb, fill=TINTA)
    return img


def cena_preco(o, foto):
    img = Image.new("RGB", (W, H), PAPEL)
    d = ImageDraw.Draw(img)
    _faixa(d, _rotulo(o), "DESCONTOU.")
    _foto(img, foto, (M, 172, W - M, 900), margem=44)
    if _sem_preco(o):
        f = _f("painel", 190)
        d.text((M, 980), "PREÇO BAIXO", font=f, fill=TINTA)
        _etiqueta(d, M, 1190, "HOJE", _f("painel", 190), fundo=AMAR, pad=(28, 14))
        fm = _f("texto7", 54)
        d.text((M, 1490), "Confira o valor no link da bio", font=fm, fill=TINTA)
        d.text((M, 1570), ("na " if not o["loja"].lower().startswith("mercado") else "no ") + o["loja"],
               font=_f("texto", 50), fill=CINZA)
        return img
    p = _pct(o)
    y = 980
    if p:
        fa = _f("mono", 60)
        t = "DE " + _brl(float(o["preco_antigo"]))
        d.text((M, y), t, font=fa, fill=CINZA)
        x0 = M + d.textlength("DE ", font=fa)
        d.line([x0, y + 38, M + d.textlength(t, font=fa), y + 38], fill=CINZA, width=6)
        y += 110
    fp = _f("mono6", 170)
    preco = _brl(float(o["preco"]))
    while d.textlength(preco, font=fp) > W - 2 * M - 60:
        fp = _f("mono6", fp.size - 8)
    _, y2 = _etiqueta(d, M, y, preco, fp, pad=(30, 22))
    y = y2 + 50
    if p:
        eco = float(o["preco_antigo"]) - float(o["preco"])
        _etiqueta(d, M, y, f"ECONOMIZE {_brl(eco)}", _f("mono6", 44), fundo=DET, cor=BRANCO, pad=(24, 16))
        _bloco_desconto(d, W - M - 330, y - 20, p, 130)
    if o.get("cupom"):
        d.text((M, 1640), f"CUPOM: {o['cupom']}", font=_f("mono6", 52), fill=TINTA)
    d.line([M, 1760, W - M, 1760], fill=DET, width=LINHA)
    d.text((M, 1790), ("NA " if not o["loja"].lower().startswith("mercado") else "NO ") + o["loja"].upper(),
           font=_f("mono6", 36), fill=TINTA)
    return img


def cena_chamada(o):
    img = Image.new("RGB", (W, H), DET)
    d = ImageDraw.Draw(img)
    f = _f("painel", 250)
    y = 420
    for linha in ("CORRE QUE", "ACABA."):
        d.text((M, y), linha, font=f, fill=BRANCO)
        y += 240
    _etiqueta(d, M, 1000, "LINK NA BIO", _f("painel", 150), fundo=AMAR, cor=TINTA, pad=(34, 20))
    d.text((M, 1290), SITE, font=_f("mono6", 52), fill=BRANCO)
    d.text((M, 1370), INSTAGRAM, font=_f("mono", 46), fill=BRANCO)
    d.line([M, 1720, W - M, 1720], fill=BRANCO, width=3)
    d.text((M, 1750), "#publi · Link de afiliado · Preço pode mudar", font=_f("mono", 32), fill=BRANCO)
    return img
