"""Short de 15 s do Descontou com gancho forte nos primeiros 2 segundos.

Gancho: "Para de pagar preço cheio!" — o primeiro quadro já mostra a recompensa
(produto real com o preço cheio sendo riscado e o desconto carimbado).
Uso (no GitHub, onde a voz edge-tts funciona):
    python motor/short_hook.py exemplos/short-hook-15s.mp4
"""
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
from PIL import ImageDraw

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import vitrine as V  # noqa: E402
import institucional as I  # noqa: E402

W, H, FPS, SR = I.W, I.H, I.FPS, I.SR
TOTAL = 15.0
OFERTAS = AQUI.parent / "site" / "ofertas.json"

ROTEIRO = [
    ("gancho", "Para de pagar preço cheio!"),
    ("grade", "A gente caça os maiores descontos do dia."),
    ("lojas", "Shopee, Mercado Livre e Amazon, com preço conferido."),
    ("cta", "Descontou! Todas as ofertas no link da bio."),
]


def _oferta_gancho():
    """Oferta real usada no gancho: a de maior desconto que tem foto em exemplos/fotos."""
    try:
        ofs = json.loads(OFERTAS.read_text(encoding="utf-8"))["ofertas"]
    except Exception:
        ofs = []
    melhor = None
    for o in ofs:
        if not o.get("preco") or not o.get("preco_antigo") or o["preco"] >= o["preco_antigo"]:
            continue
        if not (I.FOTOS / f"{o['id']}.jpg").exists() or f"{o['id']}.jpg" in {g for g, _ in I.GRADE}:
            continue
        p = 1 - o["preco"] / o["preco_antigo"]
        if 0.25 <= p <= 0.85 and (melhor is None or p > melhor[0]):
            melhor = (p, o)
    if melhor:
        return melhor[1]
    return {"id": "shopee-23998928641", "titulo": "Air Fryer 6,5L 3 em 1", "preco_antigo": 599.99,
            "preco": 419.99, "adicionado": "2026-12-12T13:00:00Z"}


OF = _oferta_gancho()
FOTO = I._foto(f"{OF['id']}.jpg", (0, 0, 560, 560))
PCT = round((1 - OF["preco"] / OF["preco_antigo"]) * 100)
try:
    DIA = (datetime.strptime(OF["adicionado"][:10], "%Y-%m-%d")).strftime("%d/%m")
except Exception:
    DIA = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m")


def cena_gancho(t, d):
    q = I.Quadro()
    dr = ImageDraw.Draw(q.img)
    # quadro 1 já completo (sem fade): título + produto + preço cheio
    V._faixa(dr, "OFERTAS VERIFICADAS", "DESCONTOU.")
    dr.text((V.M, 200), "PARA DE PAGAR", font=V._f("painel", 150), fill=V.TINTA)
    V._etiqueta(dr, V.M, 370, "PREÇO CHEIO!", V._f("painel", 150), fundo=V.VERM, cor=V.BRANCO, pad=(26, 12))
    x0, y0 = (W - 560) // 2, 640
    q.img.alpha_composite(FOTO, (x0, y0))
    dr.rectangle([x0, y0, x0 + 560, y0 + 560], outline=V.TINTA, width=5)
    titulo = OF["titulo"] if len(OF["titulo"]) <= 34 else OF["titulo"][:33] + "…"
    ft = V._f("texto7", 46)
    dr.text(((W - dr.textlength(titulo, font=ft)) / 2, 1230), titulo, font=ft, fill=V.TINTA)
    de = "R$ " + V._brl(OF["preco_antigo"]).replace("R$", "").strip()
    fd = V._f("mono6", 96)
    wd = dr.textlength(de, font=fd)
    xd, yd = (W - wd) / 2, 1320
    dr.text((xd, yd), de, font=fd, fill=V.TINTA if t < 0.45 else V.CINZA)
    k = I.ease((t - 0.35) / 0.25)            # risco vermelho no preço cheio
    if k > 0:
        dr.line([(xd - 10, yd + 62), (xd - 10 + (wd + 20) * k, yd + 58)], fill=V.VERM, width=14)
    k = (t - 0.6) / 0.3                       # carimbo do desconto
    if k > 0:
        s = I.pop(k)
        f = V._f("painel", int(150 * s))
        txt = f"−{PCT}%"
        bb = dr.textbbox((0, 0), txt, font=f)
        bx, by = x0 + 560 - (bb[2] - bb[0]) - 10, y0 - 40
        dr.rectangle([bx - 24, by - 14, bx + bb[2] - bb[0] + 24, by + bb[3] - bb[1] + 24], fill=V.VERM)
        dr.text((bx - bb[0], by - bb[1] + 4), txt, font=f, fill=V.BRANCO)
    if t >= 0.85:                             # preço novo
        por = "R$ " + V._brl(OF["preco"]).replace("R$", "").strip()
        fp = V._f("painel", 150)
        k = I.ease((t - 0.85) / 0.25)
        V._etiqueta(dr, (W - dr.textlength(por, font=fp)) / 2 - 26, 1450 + int(40 * (1 - k)), por, fp,
                    fundo=V.AMAR, cor=V.TINTA, pad=(26, 10))
    fn = V._f("mono", 30)
    nota = f"Preço conferido em {DIA} · pode mudar a qualquer momento"
    dr.text(((W - dr.textlength(nota, font=fn)) / 2, 1790), nota, font=fn, fill=V.CINZA)
    return q.rgb()


def cena_grade(t, d):
    q = I.Quadro()
    I._faixa(q, t)
    q.camada(lambda dr, c: dr.text((V.M, 230), "OS MAIORES", font=V._f("painel", 150), fill=V.TINTA), t, 0.0)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 400, "DESCONTOS DO DIA", V._f("painel", 120), fundo=V.AMAR, pad=(24, 12)), t, 0.12)
    lado = (W - 2 * V.M - 30) // 2
    for i, (foto, pct) in enumerate(I.GRADE):
        x = V.M + (i % 2) * (lado + 30)
        y = 640 + (i // 2) * (lado + 30)
        img = I._foto(foto, (0, 0, lado, lado))
        def cel(dr, c, x=x, y=y, img=img):
            c.alpha_composite(img, (x, y))
            dr.rectangle([x, y, x + lado, y + lado], outline=V.VERM, width=5)
        q.camada(cel, t, 0.25 + i * 0.15, dur=0.25, dy=60)
        k = (t - 0.5 - i * 0.15) / 0.3
        if k > 0:
            s = I.pop(k)
            f = V._f("painel", int(96 * s))
            dr = ImageDraw.Draw(q.img)
            bb = dr.textbbox((0, 0), pct, font=f)
            dr.rectangle([x, y, x + bb[2] - bb[0] + 36, y + bb[3] - bb[1] + 36], fill=V.VERM)
            dr.text((x + 18 - bb[0], y + 18 - bb[1]), pct, font=f, fill=V.BRANCO)
    return q.rgb()


def cena_cta(t, d):
    q = I.Quadro(V.VERM)
    q.camada(lambda dr, c: dr.text((V.M, 430), "DESCONTOU.", font=V._f("painel", 196), fill=V.BRANCO), t, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 700), "TODAS AS OFERTAS", font=V._f("painel", 118), fill=V.TINTA), t, 0.35)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 900, "LINK NA BIO", V._f("painel", 160), fundo=V.AMAR, pad=(32, 18)), t, 0.6)
    def rod(dr, c):
        dr.text((V.M, 1220), V.SITE, font=V._f("mono6", 54), fill=V.BRANCO)
        dr.text((V.M, 1300), V.INSTAGRAM, font=V._f("mono", 48), fill=V.BRANCO)
        dr.line([V.M, 1720, W - V.M, 1720], fill=V.BRANCO, width=3)
        dr.text((V.M, 1750), "#publi · Links de afiliado · Preço pode mudar", font=V._f("mono", 30), fill=V.BRANCO)
    q.camada(rod, t, 0.9)
    return q.rgb()


CENAS = {"gancho": cena_gancho, "grade": cena_grade, "lojas": I.cena_lojas, "cta": cena_cta}


def gerar(destino: Path):
    tmp = Path(tempfile.mkdtemp(prefix="hook-"))
    try:
        falas = [I.narrar(txt, tmp / f"f{i}.wav") for i, (_, txt) in enumerate(ROTEIRO)]
        lead, respiro = 0.12, 0.3
        duracoes = []
        for i, f in enumerate(falas):
            df = len(f) / SR
            duracoes.append(round(((0.08 if i == 0 else lead) + df + respiro) * FPS) / FPS)
        sobra = TOTAL - sum(duracoes)
        if sobra < 0:      # não cabe: acelera tudo um pouco (máx. 12 %), nunca corta fala
            fator = min(1.12, (sum(duracoes)) / TOTAL)
            for i in range(len(falas)):
                a, b = tmp / f"f{i}.wav", tmp / f"r{i}.wav"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a), "-af", f"atempo={fator:.3f}",
                                "-ar", str(SR), "-ac", "1", str(b)], check=True)
                falas[i] = I.ler(b)
            duracoes = [round(((0.08 if i == 0 else lead) + len(f) / SR + respiro) * FPS) / FPS for i, f in enumerate(falas)]
            sobra = TOTAL - sum(duracoes)
        duracoes[-1] += max(0.0, sobra)      # o resto fica no fim, para ler o link
        total = sum(duracoes)
        n = int(round(total * SR))
        voz = np.zeros(n)
        ini = 0.0
        for i, f in enumerate(falas):
            off = int((ini + (0.08 if i == 0 else lead)) * SR)
            k = min(len(f), n - off)
            voz[off:off + k] += f[:k]
            ini += duracoes[i]
        tr = I.trilha(total)
        tr = np.pad(tr, (0, max(0, n - len(tr))))
        env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
        duck = 1 - 0.65 * np.clip(env / 0.05, 0, 1)
        mix = voz + tr[:n] * 0.30 * duck
        mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
        wav = tmp / "audio.wav"
        I.gravar(wav, mix)
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast",
                                 "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                                 "-movflags", "+faststart", str(destino)], stdin=subprocess.PIPE)
        for (cena, _), d in zip(ROTEIRO, duracoes):
            ultimo = None
            for q in range(int(round(d * FPS))):
                t = q / FPS
                if t > 3.2 and ultimo is not None:
                    proc.stdin.write(ultimo)
                    continue
                ultimo = CENAS[cena](t, d).tobytes()
                proc.stdin.write(ultimo)
        proc.stdin.close()
        proc.wait()
        print(f"[ok] {destino} — {total:.2f} s, cenas: " + ", ".join(f"{c}={d:.2f}" for (c, _), d in zip(ROTEIRO, duracoes)))
        (destino.with_suffix(".txt")).write_text(
            "Para de pagar preço cheio! 🔥 Achadinhos verificados #shorts\n---\n"
            "Para de pagar preço cheio! 🔥\nNo Descontou você encontra os maiores descontos da Shopee, do Mercado Livre e da Amazon "
            "num só lugar, com preço conferido e link direto da loja.\n\n"
            "👉 Todas as ofertas: https://descontouofertas.com.br\n📸 Instagram: @descontouofertas__\n\n"
            f"O preço mostrado foi conferido em {DIA} e pode mudar a qualquer momento.\n"
            "#publi: alguns links são de afiliado — você não paga nada a mais.\n\n#achadinhos #promoção #ofertas #shopee",
            encoding="utf-8")
        return destino
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    gerar(Path(sys.argv[1] if len(sys.argv) > 1 else "short-hook-15s.mp4"))
