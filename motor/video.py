"""Gerador de vídeos verticais (Reels / Shorts / TikTok) para cada oferta.

4 cenas 1080x1920 com a identidade do Descontou:
  1. Gancho  — "DESCONTOU!" + selo de % OFF
  2. Produto — foto do produto + nome
  3. Preço   — de R$ X por R$ Y
  4. Chamada — "Link na bio" + site

Abertura: coro estilo ópera cantando "Descontouuu" (motor/coro.py).
Narração: voz neural brasileira (edge-tts, pt-BR-FranciscaNeural), ritmo um pouco mais lento que o normal.
Se a voz não estiver disponível, o vídeo é gerado sem narração (as cenas usam durações padrão).

Uso manual:
    python motor/video.py --id shopee-123        # oferta do site/ofertas.json
    python motor/video.py --todas --max 3        # primeiras ofertas do site
"""
import argparse
import asyncio
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pronuncia import falado  # noqa: E402

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
FONTES = AQUI / "fontes"
W, H, FPS = 1080, 1920, 30

VERMELHO, AMARELO, PRETO, CREME, BRANCO, CINZA = "#FF3B1F", "#FFD60A", "#141414", "#FFF8F0", "#FFFFFF", "#6B6B6B"
VOZ = "pt-BR-FranciscaNeural"
RITMO = "-8%"                     # um pouco mais devagar: claro e natural
DURACAO_PADRAO = [1.6, 2.8, 3.6, 2.6]
# Abertura: "coro" = tenor cantando (antigo) | "som" = som de achadinho + a narradora dizendo "Descontou!"
ABERTURA = os.environ.get("ABERTURA", "coro")
LOGO_MIN = 1.1          # tempo mínimo do logo na tela (s)
FALA_INICIO = 0.10      # a narradora diz "Descontou!" junto com o som, logo no começo
ATRASO_PRODUTO = 0.15   # a voz só começa 0,15 s depois que o produto aparece
# Visual: "classico" (vermelho, antigo) | "vitrine" (mesmo estilo do novo site)
ESTILO = os.environ.get("ESTILO", "classico")
INSTAGRAM = "@descontouofertas__"
SITE = "descontouofertas.com.br"


def fonte(nome: str, tam: int) -> ImageFont.FreeTypeFont:
    arq = {"titulo": "ArchivoBlack-Regular.ttf", "negrito": "Inter-Bold.otf", "semi": "Inter-SemiBold.otf"}[nome]
    return ImageFont.truetype(str(FONTES / arq), tam)


def brl(v: float) -> str:
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def na_loja(loja: str) -> str:
    """'no Mercado Livre', 'na Shopee'."""
    return ("no " if loja.lower().startswith(("mercado", "aliexpress")) else "na ") + loja


def pct(o: dict) -> int:
    a, p = float(o.get("preco_antigo") or 0), float(o["preco"])
    return round((1 - p / a) * 100) if a > p > 0 else 0


# ---------- textos ----------

def titulo_curto(t: str, n: int = 60) -> str:
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def sem_preco(o: dict) -> bool:
    return bool(o.get("sem_preco")) or not (o.get("preco") or 0) > 0


def roteiro(o: dict) -> list[str]:
    """Uma frase de narração por cena."""
    if sem_preco(o):
        nome = titulo_curto(o["titulo"], 70).rstrip("…")
        return ["Descontou!", f"{nome}.", f"Está com preço baixo {na_loja(o['loja'])}. Confira o valor no link da bio.",
                "Corre que acaba! Link na bio."]
    p = pct(o)
    nome = titulo_curto(o["titulo"], 70).rstrip("…")
    preco = (f"De {brl(o['preco_antigo'])} por só {brl(o['preco'])}! {p} por cento de desconto." if p
             else f"Por só {brl(o['preco'])}, {na_loja(o['loja'])}.")
    return ["Descontou!", f"{nome}.", preco, "Corre que acaba! Link na bio."]


# ---------- desenho ----------

def quebrar(d: ImageDraw.ImageDraw, txt: str, f, largura: int, max_linhas: int) -> list[str]:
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


def centro(d, y, txt, f, cor):
    d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=cor)


def centro_ajustado(d, y, txt, nome, tam, cor, margem=90):
    f = fonte(nome, tam)
    while d.textlength(txt, font=f) > W - 2 * margem and tam > 20:
        tam -= 4
        f = fonte(nome, tam)
    centro(d, y, txt, f, cor)


def logo(d, x, y, r=56, fundo=BRANCO, letra=VERMELHO):
    d.ellipse([x, y, x + 2 * r, y + 2 * r], fill=fundo)
    f = fonte("titulo", int(r * 1.3))
    bb = d.textbbox((0, 0), "D", font=f)
    d.text((x + r - (bb[2] - bb[0]) / 2 - bb[0], y + r - (bb[3] - bb[1]) / 2 - bb[1]), "D", font=f, fill=letra)


def selo(d, cx, cy, r, p):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=AMARELO, outline=CREME, width=12)
    f1, f2 = fonte("titulo", int(r * 0.62)), fonte("negrito", int(r * 0.3))
    t = f"-{p}%"
    d.text((cx - d.textlength(t, font=f1) / 2, cy - r * 0.55), t, font=f1, fill=PRETO)
    d.text((cx - d.textlength("OFF", font=f2) / 2, cy + r * 0.18), "OFF", font=f2, fill=PRETO)


def cabecalho(d):
    d.rectangle([0, 0, W, 260], fill=VERMELHO)
    logo(d, 70, 74)
    d.text((210, 92), "DESCONTOU!", font=fonte("titulo", 84), fill=BRANCO)
    d.text((214, 190), INSTAGRAM, font=fonte("semi", 34), fill=BRANCO)


def colar_produto(img: Image.Image, foto: Image.Image | None, caixa):
    x0, y0, x1, y1 = caixa
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(caixa, radius=44, fill=BRANCO, outline="#EEE3D6", width=4)
    if foto is None:
        d.rounded_rectangle([x0 + 30, y0 + 30, x1 - 30, y1 - 30], radius=30, fill="#F7EEE4")
        centro(d, (y0 + y1) / 2 - 30, "Foto do produto", fonte("semi", 48), "#B8A694")
        return
    f = foto.copy()
    f.thumbnail((x1 - x0 - 80, y1 - y0 - 80))
    img.paste(f, (int(x0 + (x1 - x0 - f.width) / 2), int(y0 + (y1 - y0 - f.height) / 2)), f if f.mode == "RGBA" else None)


def cena_gancho(o):
    img = Image.new("RGB", (W, H), VERMELHO)
    d = ImageDraw.Draw(img)
    logo(d, W / 2 - 110, 360, r=110)
    centro_ajustado(d, 650, "DESCONTOU!", "titulo", 150, BRANCO)
    centro(d, 840, "Achado do dia", fonte("negrito", 58), AMARELO)
    p = pct(o)
    if p:
        selo(d, W / 2, 1250, 230, p)
    centro(d, 1700, INSTAGRAM, fonte("semi", 44), BRANCO)
    return img


def cena_produto(o, foto):
    img = Image.new("RGB", (W, H), CREME)
    d = ImageDraw.Draw(img)
    cabecalho(d)
    colar_produto(img, foto, (60, 330, W - 60, 1230))
    f = fonte("negrito", 64)
    y = 1320
    for linha in quebrar(d, o["titulo"], f, W - 140, 3):
        centro(d, y, linha, f, PRETO)
        y += 80
    loja = o["loja"]
    fl = fonte("negrito", 44)
    lw = d.textlength(loja, font=fl) + 70
    d.rounded_rectangle([(W - lw) / 2, 1640, (W + lw) / 2, 1726], radius=43, fill=PRETO)
    centro(d, 1656, loja, fl, BRANCO)
    return img


def cena_preco(o, foto):
    img = Image.new("RGB", (W, H), CREME)
    d = ImageDraw.Draw(img)
    cabecalho(d)
    if sem_preco(o):
        colar_produto(img, foto, (180, 330, W - 180, 960))
        centro(d, 1080, "PREÇO BAIXO", fonte("titulo", 120), VERMELHO)
        centro(d, 1240, "HOJE", fonte("titulo", 120), VERMELHO)
        centro(d, 1450, "Confira o valor no link da bio", fonte("negrito", 54), PRETO)
        centro(d, 1560, na_loja(o["loja"]), fonte("semi", 50), PRETO)
        return img
    colar_produto(img, foto, (180, 330, W - 180, 960))
    p = pct(o)
    if p:
        selo(d, W - 200, 400, 150, p)
        fa = fonte("semi", 70)
        t = "De " + brl(o["preco_antigo"])
        x = (W - d.textlength(t, font=fa)) / 2
        d.text((x, 1060), t, font=fa, fill=CINZA)
        sx = x + d.textlength("De ", font=fa)
        d.line([sx, 1108, x + d.textlength(t, font=fa), 1108], fill=CINZA, width=7)
        centro(d, 1180, "por apenas", fonte("negrito", 56), PRETO)
    fp = fonte("titulo", 170)
    preco = brl(o["preco"])
    while d.textlength(preco, font=fp) > W - 100:
        fp = fonte("titulo", fp.size - 10)
    centro(d, 1280, preco, fp, VERMELHO)
    if o.get("cupom"):
        centro(d, 1530, f"Cupom: {o['cupom']}", fonte("negrito", 56), "#0A7A3E")
    centro(d, 1680, na_loja(o['loja']), fonte("semi", 50), PRETO)
    return img


def cena_chamada(o):
    img = Image.new("RGB", (W, H), VERMELHO)
    d = ImageDraw.Draw(img)
    logo(d, W / 2 - 90, 380, r=90)
    centro_ajustado(d, 650, "Corre que acaba!", "titulo", 96, BRANCO)
    d.rounded_rectangle([90, 900, W - 90, 1080], radius=90, fill=PRETO)
    centro(d, 935, "LINK NA BIO", fonte("titulo", 96), AMARELO)
    centro(d, 1200, SITE, fonte("negrito", 60), BRANCO)
    centro(d, 1290, INSTAGRAM, fonte("semi", 48), BRANCO)
    centro(d, 1760, "#publi  Link de afiliado. Preço pode mudar.", fonte("semi", 34), "#FFE2DC")
    return img


# ---------- foto e voz ----------

def baixar_foto(url: str) -> Image.Image | None:
    if not url or not url.startswith("https://"):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DescontouBot)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            dados = r.read(8_000_000)
        im = Image.open(io.BytesIO(dados))
        im.load()
        return im.convert("RGBA")
    except Exception as e:
        print(f"[video] foto indisponível: {e}")
        return None


async def _falar(texto: str, destino: Path):
    import edge_tts  # instalado no GitHub Actions
    await edge_tts.Communicate(texto, VOZ, rate=RITMO).save(str(destino))


_ABERTURA = None


def abertura() -> Path | None:
    """Coro de ópera cantando "Descontouuu" (gerado uma vez por rodada e reaproveitado)."""
    global _ABERTURA
    if _ABERTURA is not None:
        return _ABERTURA or None
    destino = RAIZ / "saida" / "cache" / "abertura.wav"
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        import coro
        tmp = Path(tempfile.mkdtemp(prefix="coro-"))
        try:
            grave, aguda = tmp / "grave.mp3", tmp / "aguda.mp3"
            import edge_tts
            asyncio.run(edge_tts.Communicate("Descontou!", "pt-BR-AntonioNeural", rate="-10%").save(str(grave)))
            asyncio.run(edge_tts.Communicate("Descontou!", VOZ, rate="-10%").save(str(aguda)))
        except Exception:
            if not shutil.which("espeak-ng"):
                raise
            grave = coro.falar_espeak("Descontou", tmp / "grave.wav", True)
            aguda = coro.falar_espeak("Descontou", tmp / "aguda.wav", False)
        coro.gerar(destino, grave, aguda)
        _ABERTURA = destino
    except Exception as e:
        print(f"[video] coro de abertura indisponível ({type(e).__name__}: {e}); usando a narração.")
        _ABERTURA = False
    return _ABERTURA or None


def narrar(textos: list[str], pasta: Path) -> list[Path | None]:
    saida = []
    for i, t in enumerate(textos):
        bruto, arq = pasta / f"voz{i}.mp3", pasta / f"voz{i}.wav"
        try:
            asyncio.run(_falar(falado(t), bruto))   # pronúncia brasileira de nomes em inglês
            # tira o silêncio que a voz sintética deixa no começo e no fim
            corta = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
            rodar(["ffmpeg", "-y", "-i", str(bruto), "-af", f"{corta},areverse,{corta},areverse",
                   "-ar", "44100", "-ac", "2", str(arq)])
            saida.append(arq if arq.exists() and arq.stat().st_size > 1000 else None)
        except Exception as e:
            print(f"[video] narração indisponível ({type(e).__name__}); seguindo sem voz.")
            return [None] * len(textos)
    return saida


def duracao(arq: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(arq)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


# ---------- montagem ----------

def rodar(cmd: list):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falhou: " + r.stderr[-800:])


def montar(o: dict, destino: Path, com_voz: bool = True) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="descontou-"))
    try:
        foto = baixar_foto(o.get("imagem", ""))
        if ESTILO == "vitrine":
            import vitrine
            cenas = [vitrine.cena_gancho(o), vitrine.cena_produto(o, foto), vitrine.cena_preco(o, foto),
                     vitrine.cena_chamada(o)]
        else:
            cenas = [cena_gancho(o), cena_produto(o, foto), cena_preco(o, foto), cena_chamada(o)]
        vozes = narrar(roteiro(o), tmp) if com_voz else [None] * 4
        exatas = {}
        if ABERTURA == "som":
            vozes[0], exatas[0] = abertura_som(vozes[0], tmp)
            if vozes[1]:
                vozes[1] = atrasar(vozes[1], ATRASO_PRODUTO, tmp / "voz1-atraso.wav")
        else:
            coro_wav = abertura() if com_voz else None
            if coro_wav:
                vozes[0] = coro_wav
        clipes = []
        for i, (img, voz) in enumerate(zip(cenas, vozes)):
            png = tmp / f"cena{i}.png"
            img.save(png)
            folga = 0.05 if i == 0 else 0.4
            d = max(DURACAO_PADRAO[i], duracao(voz) + folga) if voz else DURACAO_PADRAO[i]
            if i in exatas:                      # duração já calculada no quadro exato
                d = exatas[i]
            n = int(round(d * FPS))
            d = n / FPS                          # imagem e som cortados no mesmo quadro
            # leve zoom nas cenas com produto, entrada suave nas outras
            if i in (1, 2) and ESTILO != "vitrine":
                vf = (f"scale={W*2}:{H*2},zoompan=z='min(zoom+0.0007,1.06)':d={n}:"
                      f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},format=yuv420p")
            else:
                vf = f"fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.15"
                if ESTILO == "vitrine" and i > 0:   # corte seco: o produto aparece inteiro no 1º quadro
                    vf = f"fps={FPS},format=yuv420p"
            entrada_audio = ["-i", str(voz)] if voz else ["-f", "lavfi", "-t", f"{d:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
            clipe = tmp / f"clipe{i}.mp4"
            rodar(["ffmpeg", "-y", "-loop", "1", "-t", f"{d:.3f}", "-i", str(png), *entrada_audio,
                   "-filter_complex", f"[0:v]{vf}[v];[1:a]apad,atrim=0:{d:.3f},aresample=44100[a]",
                   "-map", "[v]", "-map", "[a]", "-t", f"{d:.3f}",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(FPS),
                   "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", str(clipe)])
            clipes.append(clipe)
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{c}'\n" for c in clipes))
        rodar(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
               "-movflags", "+faststart", str(destino)])
        return destino
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def atrasar(arq: Path, seg: float, destino: Path) -> Path:
    ms = int(round(seg * 1000))
    rodar(["ffmpeg", "-y", "-i", str(arq), "-af", f"adelay={ms}|{ms}", "-ar", "44100", "-ac", "2", str(destino)])
    return destino


def abertura_som(fala: Path | None, pasta: Path) -> tuple[Path, float]:
    """Som de achadinho + a narradora dizendo "Descontou!" ao mesmo tempo. Devolve (wav, duração exata)."""
    import numpy as np
    import coro   # ler_wav
    import som
    x = som.sinal()
    voz = coro.ler_wav(fala) if fala else np.zeros(0)
    ini = int(FALA_INICIO * som.SR)
    fim_fala = (ini + len(voz)) / som.SR if len(voz) else 0
    total = max(LOGO_MIN, fim_fala + 0.12)
    total = round(total * FPS) / FPS                     # termina num quadro exato
    n = int(round(total * som.SR))
    mix = np.zeros(n)
    k = min(len(x), n)
    mix[:k] += x[:k] * 0.55                              # o som fica por baixo da voz
    if len(voz):
        k = min(len(voz), n - ini)
        mix[ini:ini + k] += voz[:k] * 1.0
    cauda = int(0.12 * som.SR)
    mix[-cauda:] *= np.linspace(1, 0, cauda)             # sem corte seco na troca de cena
    mix /= max(np.max(np.abs(mix)), 1e-9) / 0.89
    destino = pasta / "abertura-som.wav"
    som.gravar(destino, mix)
    return destino, total


def nome_arquivo(o: dict) -> str:
    t = unicodedata.normalize("NFD", o["titulo"].lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = "".join(c if c.isalnum() else "-" for c in t)
    t = "-".join(p for p in t.split("-") if p)[:50]
    return f"{t or 'oferta'}-{str(o['id'])[-8:]}.mp4"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--id")
    ap.add_argument("--todas", action="store_true")
    ap.add_argument("--max", type=int, default=3)
    ap.add_argument("--sem-voz", action="store_true")
    ap.add_argument("--saida", default=str(RAIZ / "saida" / "videos"))
    a = ap.parse_args()
    ofertas = json.loads((RAIZ / "site" / "ofertas.json").read_text(encoding="utf-8")).get("ofertas", [])
    alvo = [o for o in ofertas if o["id"] == a.id] if a.id else ofertas[: a.max] if a.todas else []
    if not alvo:
        sys.exit("Nenhuma oferta encontrada. Use --id <id> ou --todas.")
    for o in alvo:
        arq = montar(o, Path(a.saida) / nome_arquivo(o), com_voz=not a.sem_voz)
        print(f"[ok] {arq}")
