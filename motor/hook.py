"""Acrescenta um HOOK de ~2 s no início de uma historinha (ou de qualquer Short 1080x1920).

Padrões aplicados (pesquisa dez/2026 sobre retenção nos 3 primeiros segundos de Shorts):
- pattern interrupt: flash branco + zoom rápido + "boom" sonoro nos primeiros 0,8 s;
- choque visual: o produto enorme no primeiro quadro, sobre o vermelho Descontou;
- frase forte e verdadeira (preço real cortado), lida no 1º segundo e legível sem som (texto gigante);
- a promessa se resolve em 2-3 s (preço antigo riscado → preço novo) e a historinha começa logo em seguida.

Uso:  python motor/hook.py exemplos/hook/eudora.json
JSON: {"video": "historias/....mp4", "oferta": "<id>", "linhas": ["EUDORA PELA", "METADE DO PREÇO?!"],
       "fala": "Eudora pela metade do preço?!", "saida": "exemplos/hook/short-eudora.mp4",
       "titulo_yt": "...", "hashtags": "#publi #achadinhos #anime #beleza #promoção"}
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import historia as HI  # noqa: E402
import institucional as I  # noqa: E402
import vitrine as V  # noqa: E402

W, H, FPS, SR = HI.W, HI.H, HI.FPS, HI.SR
RAIZ = AQUI.parent


def boom(dur=0.9):
    """Impacto grave + 'whoosh' curto, sintetizados (sem arquivo externo)."""
    t = np.arange(int(dur * SR)) / SR
    grave = np.sin(2 * np.pi * (90 * np.exp(-t * 6) + 38) * t) * np.exp(-t * 5.5)
    rng = np.random.default_rng(7)
    ruido = rng.standard_normal(len(t))
    ruido = np.convolve(ruido, np.ones(6) / 6, mode="same") * np.exp(-t * 22) * 0.35
    return (grave * 0.9 + ruido) * 0.8


def cartao_produto(foto, lado=760):
    c = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([0, 0, lado - 1, lado - 1], radius=60, fill="white", outline=V.TINTA, width=10)
    if foto is not None:
        f = foto.copy()
        f.thumbnail((int(lado * 0.84), int(lado * 0.84)))
        c.paste(f, ((lado - f.width) // 2, (lado - f.height) // 2))
    return c


def quadro_hook(t, dur, o, cartao, linhas):
    img = Image.new("RGBA", (W, H), V.VERM)
    d = ImageDraw.Draw(img)
    # raios de fundo girando devagar (movimento constante = olho preso)
    cx, cy = W / 2, 1020
    ang0 = t * 0.6
    for i in range(14):
        a = ang0 + i * (2 * np.pi / 14)
        p = [(cx, cy), (cx + 2200 * np.cos(a - 0.09), cy + 2200 * np.sin(a - 0.09)),
             (cx + 2200 * np.cos(a + 0.09), cy + 2200 * np.sin(a + 0.09))]
        d.polygon(p, fill="#FF5A3C")
    # produto: entra gigante e "bate" no lugar (zoom 1.45 → 1.0 em 0,28 s) + tremida curta
    k = HI.ease(min(1.0, t / 0.28))
    esc = 1.45 - 0.45 * k
    tremor = 14 * np.exp(-t * 9) * np.sin(t * 90)
    HI.colar(img, cartao, cx + tremor, cy, esc, ang=-3 * (1 - k))
    # texto gigante no topo (aparece já no 1º quadro: o hook precisa funcionar sem som)
    f1 = V._f("painel", 168)
    while d.textlength(linhas[0], font=f1) > W - 2 * V.M and f1.size > 90:
        f1 = V._f("painel", f1.size - 6)
    pop = 1.0 + 0.12 * np.exp(-t * 10)
    cam = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    dc = ImageDraw.Draw(cam)
    dc.text((W / 2, 110), linhas[0], font=f1, fill="white", anchor="mm", stroke_width=12, stroke_fill=V.TINTA)
    if len(linhas) > 1:
        f2 = V._f("painel", 132)
        while dc.textlength(linhas[1], font=f2) > W - 2 * V.M - 60 and f2.size > 70:
            f2 = V._f("painel", f2.size - 6)
        tw = dc.textlength(linhas[1], font=f2)
        x0 = (W - tw) / 2 - 26
        dc.rounded_rectangle([x0, 210, x0 + tw + 52, 360], radius=18, fill=V.AMAR, outline=V.TINTA, width=6)
        dc.text((W / 2, 285), linhas[1], font=f2, fill=V.TINTA, anchor="mm")
    cam = cam.resize((int(W * pop), int(420 * pop)), Image.LANCZOS)
    img.alpha_composite(cam, (int((W - cam.width) / 2), 70))
    # preço: antigo riscado → novo, a partir de 0,55 s (a promessa se resolve antes dos 3 s)
    kp = HI.ease((t - 0.55) / 0.3)
    if kp > 0:
        antigo, novo, p = V._brl(float(o["preco_antigo"])), V._brl(float(o["preco"])), V._pct(o)
        fa, fn, fp = V._f("painel7", 92), V._f("painel", 150), V._f("painel", 96)
        y = 1520 + int((1 - kp) * 200)
        wa = d.textlength(antigo, font=fa)
        d.text((W / 2, y), antigo, font=fa, fill="white", anchor="mm", stroke_width=6, stroke_fill=V.TINTA)
        d.line([(W / 2 - wa / 2 - 10, y + 4), (W / 2 + wa / 2 + 10, y - 4)], fill=V.TINTA, width=12)
        wn = d.textlength(novo, font=fn)
        y2 = y + 150
        d.rounded_rectangle([W / 2 - wn / 2 - 30, y2 - 85, W / 2 + wn / 2 + 30, y2 + 80], radius=20,
                            fill=V.AMAR, outline=V.TINTA, width=7)
        d.text((W / 2, y2), novo, font=fn, fill=V.TINTA, anchor="mm")
        selo = f"-{p}%"
        ws = d.textlength(selo, font=fp)
        sx, sy = W / 2 + wn / 2 - 10, y2 - 110
        d.rounded_rectangle([sx, sy - 60, sx + ws + 40, sy + 60], radius=16, fill=V.TINTA)
        d.text((sx + 20 + ws / 2, sy), selo, font=fp, fill="white", anchor="mm")
    # flash branco nos primeiros quadros (corte do feed)
    return HI.transicao(img, t, dur=0.16)


def main(cfg_path):
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    ofertas = {o["id"]: o for o in json.loads((RAIZ / "site" / "ofertas.json").read_text(encoding="utf-8"))["ofertas"]}
    o = ofertas[cfg["oferta"]]
    tmp = Path(tempfile.mkdtemp(prefix="hook-"))
    try:
        foto = HI.foto_produto(o, tmp)
        cartao = cartao_produto(foto)
        fala = HI._narrar(cfg["fala"], tmp / "hook.wav")
        dur = round(min(2.8, max(2.0, 0.12 + len(fala) / SR + 0.25)) * FPS) / FPS
        n = int(round(dur * SR))
        a = np.zeros(n)
        b = boom()
        a[:min(n, len(b))] += b[:n]
        off = int(0.12 * SR)
        k = min(len(fala), n - off)
        a[off:off + k] += fala[:k] * 1.05
        tr = I.trilha(dur, bpm=96)
        tr = np.pad(tr, (0, max(0, n - len(tr))))[:n]
        a += tr * 0.12
        a /= max(np.max(np.abs(a)), 1e-9) / 0.92
        wav = tmp / "hook_mix.wav"
        I.gravar(wav, a)

        hook_mp4 = tmp / "hook.mp4"
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium",
                                 "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                                 "-ac", "2", "-shortest", str(hook_mp4)], stdin=subprocess.PIPE)
        for q in range(int(round(dur * FPS))):
            proc.stdin.write(quadro_hook(q / FPS, dur, o, cartao, cfg["linhas"]).convert("RGB").tobytes())
        proc.stdin.close()
        proc.wait()

        saida = RAIZ / cfg["saida"]
        saida.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(hook_mp4), "-i", str(RAIZ / cfg["video"]),
                        "-filter_complex",
                        f"[0:v]fps={FPS},scale={W}:{H},setsar=1[v0];[1:v]fps={FPS},scale={W}:{H},setsar=1[v1];"
                        "[0:a]aresample=44100,aformat=channel_layouts=stereo[a0];"
                        "[1:a]aresample=44100,aformat=channel_layouts=stereo[a1];"
                        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                        "-maxrate", "1300k", "-bufsize", "2600k", "-profile:v", "high", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(saida)], check=True)

        p = V._pct(o)
        txt = "\n".join([
            cfg["titulo_yt"], "---",
            "❤️ Curte o vídeo e se inscreve no canal pra não perder nenhuma oferta!", "",
            f"{o['titulo']} com {p}% OFF",
            f"De {V._brl(float(o['preco_antigo']))} por {V._brl(float(o['preco']))} (-{p}%)",
            f"🛒 {'No' if o['loja'] == 'Mercado Livre' else 'Na'} {o['loja']}", "",
            "👉 Todas as ofertas do dia: https://descontouofertas.com.br",
            "⚠️ Preço pode mudar a qualquer momento",
            cfg["hashtags"], "",
            f"Link direto: {o['link']}",
        ])
        saida.with_suffix(".txt").write_text(txt + "\n", encoding="utf-8")
        print(f"[ok] {saida} — hook {dur:.1f} s")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1])
