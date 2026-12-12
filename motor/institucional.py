"""Reel institucional do Descontou (quem somos e a vantagem para quem segue), no estilo Vitrine.

Uso (no GitHub, onde a voz edge-tts funciona):
    python motor/institucional.py exemplos/reels-institucional.mp4
"""
import asyncio
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import vitrine as V  # noqa: E402
from pronuncia import falado  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 44100
FOTOS = AQUI.parent / "exemplos" / "fotos"
VOZ, RITMO = "pt-BR-FranciscaNeural", "-6%"

ROTEIRO = [
    ("logo", "Descontou!"),
    ("falso", "Cansado de procurar promoção e cair em desconto falso?"),
    ("caca", "A gente caça as ofertas por você."),
    ("lojas", "Todo dia, conferimos os preços na Shopee, no Mercado Livre e na Amazon."),
    ("grade", "Só entra oferta com desconto de verdade."),
    ("nichos", "Casa, beleza, moda e tecnologia."),
    ("vantagens", "Você compra direto na loja, com a mesma garantia, e não paga nada a mais."),
    ("cta", "Segue o Descontou e ativa as notificações. O link está na bio!"),
]


# ---------- animação ----------

def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def pop(x):
    """Entra crescendo um pouco além e volta (efeito de carimbo)."""
    x = min(max(x, 0.0), 1.0)
    return 1 + 0.18 * math.sin(math.pi * x) * (1 - x) if x < 1 else 1.0


class Quadro:
    def __init__(self, fundo=V.PAPEL):
        self.img = Image.new("RGBA", (W, H), fundo)

    def camada(self, desenhar, t, atraso=0.0, dur=0.35, dy=70, dx=0):
        """Desenha numa camada própria que entra deslizando e aparecendo."""
        k = ease((t - atraso) / dur)
        if k <= 0:
            return
        cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        desenhar(ImageDraw.Draw(cam), cam)
        if k < 1:
            a = cam.getchannel("A").point(lambda v: int(v * k))
            cam.putalpha(a)
        self.img.alpha_composite(cam, (int(dx * (1 - k)), int(dy * (1 - k))))

    def rgb(self):
        return self.img.convert("RGB")


def _foto(nome, caixa):
    p = FOTOS / nome
    x0, y0, x1, y1 = caixa
    base = Image.new("RGBA", (x1 - x0, y1 - y0), "white")
    if p.exists():
        f = Image.open(p).convert("RGBA")
        f.thumbnail((x1 - x0 - 30, y1 - y0 - 30))
        base.alpha_composite(f, ((base.width - f.width) // 2, (base.height - f.height) // 2))
    return base


def _check(d, x, y, s, cor):
    d.line([(x, y + s * 0.55), (x + s * 0.38, y + s * 0.9), (x + s, y + s * 0.1)], fill=cor, width=int(s * 0.16), joint="curve")


def _faixa(q, t):
    q.camada(lambda d, c: V._faixa(d, "OFERTAS VERIFICADAS", "DESCONTOU."), t, 0, 0.25, dy=-40)


# ---------- cenas ----------

def cena_logo(t, d):
    q = Quadro()
    def desenhar(dr, c):
        im = V.cena_gancho({"titulo": "", "loja": ""})
        c.paste(im.convert("RGBA"))
        dr.rectangle([0, 1090, W, 1210], fill=V.PAPEL)
        fr = V._f("mono6", 40)
        txt = "OFERTAS VERIFICADAS TODO DIA"
        V._etiqueta(dr, (W - dr.textlength(txt, font=fr)) / 2 - 26, 1110, txt, fr, fundo=V.DET, cor=V.BRANCO, pad=(26, 16))
    q.camada(desenhar, t, 0, 0.18, dy=0)
    return q.rgb()


def cena_falso(t, d):
    q = Quadro()
    _faixa(q, t)
    f = V._f("painel", 190)
    q.camada(lambda dr, c: dr.text((V.M, 300), "CANSADO DE", font=f, fill=V.TINTA), t, 0.05)
    q.camada(lambda dr, c: dr.text((V.M, 490), "DESCONTO", font=f, fill=V.TINTA), t, 0.25)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 700, "FALSO?", V._f("painel", 190), fundo=V.VERM, cor=V.BRANCO, pad=(28, 14)), t, 0.45)

    def etiqueta(dr, c):
        x, y = V.M, 1150
        dr.rectangle([x, y, W - V.M, y + 420], fill=V.BRANCO, outline=V.TINTA, width=5)
        dr.text((x + 50, y + 60), "DE R$ 199,90", font=V._f("mono", 64), fill=V.CINZA)
        dr.text((x + 50, y + 170), "POR R$ 189,90", font=V._f("mono6", 84), fill=V.TINTA)
        dr.text((x + 50, y + 310), "“MEGA PROMOÇÃO”", font=V._f("mono", 46), fill=V.CINZA)
    q.camada(etiqueta, t, 0.7, dy=90)
    k = ease((t - 1.3) / 0.35)
    if k > 0:   # X vermelho riscando a etiqueta
        dr = ImageDraw.Draw(q.img)
        x0, y0, x1, y1 = V.M + 30, 1180, W - V.M - 30, 1540
        dr.line([(x0, y0), (x0 + (x1 - x0) * k, y0 + (y1 - y0) * k)], fill=V.VERM, width=26)
        k2 = ease((t - 1.55) / 0.35)
        if k2 > 0:
            dr.line([(x1, y0), (x1 - (x1 - x0) * k2, y0 + (y1 - y0) * k2)], fill=V.VERM, width=26)
    return q.rgb()


def cena_caca(t, d):
    q = Quadro(V.VERM)
    f = V._f("painel", 230)
    q.camada(lambda dr, c: dr.text((V.M, 560), "A GENTE", font=f, fill=V.BRANCO), t, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 780), "CAÇA AS", font=f, fill=V.BRANCO), t, 0.15)
    q.camada(lambda dr, c: dr.text((V.M, 1000), "OFERTAS", font=f, fill=V.BRANCO), t, 0.3)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 1260, "POR VOCÊ.", V._f("painel", 150), fundo=V.AMAR, cor=V.TINTA, pad=(30, 16)), t, 0.5)

    def lupa(dr, c):
        cx, cy, r = 830, 330, 120
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=V.BRANCO, width=26)
        dr.line([(cx + r * 0.7, cy + r * 0.7), (cx + r * 1.6, cy + r * 1.6)], fill=V.BRANCO, width=34)
    q.camada(lupa, t, 0.2, dy=0, dx=120)
    return q.rgb()


def cena_lojas(t, d):
    q = Quadro()
    _faixa(q, t)
    q.camada(lambda dr, c: dr.text((V.M, 260), "PREÇO CONFERIDO", font=V._f("painel", 140), fill=V.TINTA), t, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 400), "TODO DIA EM:", font=V._f("painel", 140), fill=V.VERM), t, 0.15)
    for i, loja in enumerate(["SHOPEE", "MERCADO LIVRE", "AMAZON"]):
        y = 700 + i * 300
        def bloco(dr, c, y=y, loja=loja):
            dr.rectangle([V.M, y, W - V.M, y + 230], fill=V.BRANCO, outline=V.TINTA, width=5)
            tam = 120
            while dr.textlength(loja, font=V._f("painel", tam)) > W - 2 * V.M - 330 and tam > 60:
                tam -= 6
            dr.text((V.M + 50, y + 115 - tam * 0.5), loja, font=V._f("painel", tam), fill=V.TINTA)
            dr.rectangle([W - V.M - 200, y + 35, W - V.M - 40, y + 195], fill=V.VERM)
            _check(dr, W - V.M - 165, y + 70, 95, V.BRANCO)
        q.camada(bloco, t, 0.45 + i * 0.45, dur=0.3, dy=0, dx=-500)
    return q.rgb()


GRADE = [("shopee-16201374406.jpg", "−83%"), ("shopee-58204349628.jpg", "−77%"),
         ("shopee-21328568944.jpg", "−72%"), ("shopee-22599204309.jpg", "−67%")]


def cena_grade(t, d):
    q = Quadro()
    _faixa(q, t)
    q.camada(lambda dr, c: dr.text((V.M, 230), "SÓ DESCONTO", font=V._f("painel", 150), fill=V.TINTA), t, 0.0)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 400, "DE VERDADE", V._f("painel", 130), fundo=V.AMAR, pad=(24, 12)), t, 0.15)
    lado = (W - 2 * V.M - 30) // 2
    for i, (foto, pct) in enumerate(GRADE):
        x = V.M + (i % 2) * (lado + 30)
        y = 640 + (i // 2) * (lado + 30)
        img = _foto(foto, (0, 0, lado, lado))
        def cel(dr, c, x=x, y=y, img=img, pct=pct):
            c.alpha_composite(img, (x, y))
            dr.rectangle([x, y, x + lado, y + lado], outline=V.VERM, width=5)
        q.camada(cel, t, 0.45 + i * 0.22, dur=0.3, dy=60)
        k = (t - 0.75 - i * 0.22) / 0.3
        if k > 0:
            s = pop(k)
            f = V._f("painel", int(96 * s))
            dr = ImageDraw.Draw(q.img)
            bb = dr.textbbox((0, 0), pct, font=f)
            dr.rectangle([x, y, x + bb[2] - bb[0] + 36, y + bb[3] - bb[1] + 36], fill=V.VERM)
            dr.text((x + 18 - bb[0], y + 18 - bb[1]), pct, font=f, fill=V.BRANCO)
    return q.rgb()


def cena_nichos(t, d):
    q = Quadro(V.TINTA)
    f = V._f("painel", 260)
    for i, (n, cor) in enumerate([("CASA", V.BRANCO), ("BELEZA", V.VERM), ("MODA", V.BRANCO), ("TECH", V.AMAR)]):
        q.camada(lambda dr, c, i=i, n=n, cor=cor: dr.text((V.M, 330 + i * 300), n, font=f, fill=cor), t, i * 0.22, dur=0.28, dx=-300, dy=0)
    return q.rgb()


def cena_vantagens(t, d):
    q = Quadro()
    _faixa(q, t)
    q.camada(lambda dr, c: dr.text((V.M, 260), "VOCÊ COMPRA", font=V._f("painel", 150), fill=V.TINTA), t, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 410), "DIRETO NA LOJA", font=V._f("painel", 150), fill=V.VERM), t, 0.15)
    itens = ["Mesma garantia da loja", "Mesmo frete e entrega", "Sem pagar nada a mais"]
    for i, txt in enumerate(itens):
        y = 760 + i * 260
        def linha(dr, c, y=y, txt=txt):
            dr.rectangle([V.M, y, V.M + 150, y + 150], fill=V.VERM)
            _check(dr, V.M + 30, y + 30, 90, V.BRANCO)
            dr.text((V.M + 200, y + 38), txt, font=V._f("texto7", 64), fill=V.TINTA)
            dr.line([V.M, y + 200, W - V.M, y + 200], fill=V.VERM, width=4)
        q.camada(linha, t, 0.5 + i * 0.6, dur=0.3, dx=-200, dy=0)
    return q.rgb()


def cena_cta(t, d):
    q = Quadro(V.VERM)
    f = V._f("painel", 230)
    q.camada(lambda dr, c: dr.text((V.M, 420), "SEGUE O", font=f, fill=V.BRANCO), t, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 640), "DESCONTOU.", font=f, fill=V.TINTA), t, 0.15)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 960, "ATIVE AS NOTIFICAÇÕES", V._f("painel", 92), fundo=V.TINTA, cor=V.BRANCO, pad=(28, 16)), t, 0.45)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 1140, "LINK NA BIO", V._f("painel", 150), fundo=V.AMAR, pad=(32, 18)), t, 0.75)
    def rod(dr, c):
        dr.text((V.M, 1420), V.INSTAGRAM, font=V._f("mono6", 54), fill=V.BRANCO)
        dr.text((V.M, 1500), V.SITE, font=V._f("mono", 48), fill=V.BRANCO)
        dr.line([V.M, 1720, W - V.M, 1720], fill=V.BRANCO, width=3)
        dr.text((V.M, 1750), "#publi · Links de afiliado · Preço pode mudar", font=V._f("mono", 30), fill=V.BRANCO)
    q.camada(rod, t, 1.0)
    return q.rgb()


CENAS = {"logo": cena_logo, "falso": cena_falso, "caca": cena_caca, "lojas": cena_lojas, "grade": cena_grade,
         "nichos": cena_nichos, "vantagens": cena_vantagens, "cta": cena_cta}


# ---------- som ----------

def ler(arq: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(arq), "-ac", "1", "-ar", str(SR), "-f", "f64le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float64).copy()


def gravar(arq: Path, x: np.ndarray):
    dados = (np.clip(np.stack([x, x], 1), -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", str(arq)],
                   input=dados, check=True)


def narrar(texto: str, destino: Path):
    bruto = destino.with_suffix(".mp3")
    try:
        import edge_tts
        asyncio.run(edge_tts.Communicate(falado(texto), VOZ, rate=RITMO).save(str(bruto)))
    except Exception:
        subprocess.run(["espeak-ng", "-v", "pt-br+f3", "-s", "150", "-w", str(bruto.with_suffix(".tmp.wav")), texto],
                       check=True)
        bruto = bruto.with_suffix(".tmp.wav")
    corta = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(bruto), "-af", f"{corta},areverse,{corta},areverse",
                    "-ar", str(SR), "-ac", "1", str(destino)], check=True)
    return ler(destino)


def trilha(dur: float, bpm=112) -> np.ndarray:
    """Base leve e animada: bumbo, chimbal, baixo e acordes (Dó, Lá m, Fá, Sol)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    bt = 60 / bpm
    acordes = [(48, 52, 55), (45, 48, 52), (41, 45, 48), (43, 47, 50)]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    rng = np.random.default_rng(3)
    k = 0
    while k * bt < dur:
        i0 = int(k * bt * SR)
        # bumbo em todo tempo
        L = int(0.25 * SR)
        tt = np.arange(L) / SR
        bumbo = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 14)
        x[i0:i0 + L] += bumbo[: max(0, min(L, n - i0))] * 0.55
        # chimbal no contratempo
        j0 = int((k + 0.5) * bt * SR)
        Lh = int(0.05 * SR)
        ch = np.diff(rng.normal(0, 1, Lh + 1)) * np.exp(-np.arange(Lh) / SR * 70)
        if j0 < n:
            x[j0:j0 + Lh] += ch[: max(0, min(Lh, n - j0))] * 0.10
        # baixo e acorde a cada compasso (4 tempos)
        if k % 4 == 0:
            ac = acordes[(k // 4) % 4]
            Lc = int(4 * bt * SR)
            tc = np.arange(Lc) / SR
            env = np.minimum(tc / 0.02, 1) * np.exp(-tc * 0.9)
            som = sum(np.sin(2 * np.pi * hz(m + 12) * tc) + 0.3 * np.sin(4 * np.pi * hz(m + 12) * tc) for m in ac) / 3
            baixo = np.sin(2 * np.pi * hz(ac[0] - 12) * tc) * np.exp(-tc * 1.5)
            seg = (som * 0.16 + baixo * 0.35) * env
            x[i0:i0 + Lc] += seg[: max(0, min(Lc, n - i0))]
        k += 1
    f = np.minimum(t / 0.6, 1) * np.minimum((dur - t) / 1.2, 1)
    return x * np.clip(f, 0, 1)


# ---------- montagem ----------

def gerar(destino: Path):
    import som
    tmp = Path(tempfile.mkdtemp(prefix="inst-"))
    try:
        falas = [narrar(txt, tmp / f"f{i}.wav") for i, (_, txt) in enumerate(ROTEIRO)]
        # durações: cada cena dura a fala + respiro; a cena entra 0,15 s antes da voz
        lead, respiro = 0.15, 0.35
        duracoes = []
        for i, f in enumerate(falas):
            dur_fala = len(f) / SR
            if i == 0:
                duracoes.append(round(max(1.1, 0.10 + dur_fala + 0.12) * FPS) / FPS)
            else:
                duracoes.append(round((lead + dur_fala + respiro) * FPS) / FPS)
        duracoes[-1] += 1.2   # tempo para ler o fim
        total = sum(duracoes)
        n = int(round(total * SR))
        voz = np.zeros(n)
        ini = 0.0
        for i, f in enumerate(falas):
            off = int((ini + (0.10 if i == 0 else lead)) * SR)
            k = min(len(f), n - off)
            voz[off:off + k] += f[:k]
            ini += duracoes[i]
        s = som.sinal()
        k = min(len(s), n)
        mix = voz.copy()
        mix[:k] += s[:k] * 0.55
        inicio_musica = duracoes[0]
        tr = trilha(total - inicio_musica)
        # música abaixa quando a voz fala (ducking)
        env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
        duck = 1 - 0.65 * np.clip(env / 0.05, 0, 1)
        j = int(inicio_musica * SR)
        mix[j:j + len(tr)] += tr[: n - j] * 0.30 * duck[j:j + len(tr)]
        mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
        wav = tmp / "audio.wav"
        gravar(wav, mix)

        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast",
                                 "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                                 "-movflags", "+faststart", str(destino)], stdin=subprocess.PIPE)
        for (cena, _), d in zip(ROTEIRO, duracoes):
            nq = int(round(d * FPS))
            ultimo = None
            for q in range(nq):
                t = q / FPS
                if t > 3.2 and ultimo is not None:      # animações já terminaram: repete o quadro
                    proc.stdin.write(ultimo)
                    continue
                ultimo = CENAS[cena](t, d).tobytes()
                proc.stdin.write(ultimo)
        proc.stdin.close()
        proc.wait()
        print(f"[ok] {destino} — {total:.1f} s, cenas: " + ", ".join(f"{c}={d:.2f}" for (c, _), d in zip(ROTEIRO, duracoes)))
        return destino
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    gerar(Path(sys.argv[1] if len(sys.argv) > 1 else "reels-institucional.mp4"))
