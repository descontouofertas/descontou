"""Vídeo "TOP 5 descontos do dia" com a mamãe dona de casa das historinhas (formato Reels/Shorts, < 60 s).

Estrutura:
  1. Gancho (~3 s): a mamãe surpresa, os 5 produtos pulando na tela, "TOP 5 DESCONTOS DE HOJE".
  2. Contagem regressiva #5 → #1 (maior desconto por último, segura a atenção):
     cada produto tem 2 planos — a mamãe descobre o produto (adesivo grande + raios) e
     depois mostra o produto na mão com o cartão de preço (de/por, -%).
  3. Fim: "Quer ficar sabendo das próximas ofertas? É só curtir e seguir a página!".

Reaproveita o desenho, os cenários, a voz (Francisca, edge-tts) e a trilha de historia.py.
Uso:
    python motor/top_ofertas.py exemplos/top/top5.json
O JSON: {"saida": "exemplos/top/top5.mp4", "itens": [{"id": "...", "nome": "Conjunto de linho"}, ...]}
(itens na ordem #5 → #1). Os preços vêm do site/ofertas.json no momento da geração.
"""
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cairocffi as cairo
import numpy as np
from PIL import Image

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import historia as HI  # noqa: E402
import vitrine as V  # noqa: E402
import institucional as I  # noqa: E402

W, H, FPS, SR = HI.W, HI.H, HI.FPS, HI.SR
RAIZ = HI.RAIZ
NUM = {1: "um", 2: "dois", 3: "três", 4: "quatro", 5: "cinco", 6: "seis", 7: "sete"}


def _preco_falado(v):
    reais, cent = int(v), int(round((v - int(v)) * 100))
    if cent == 0:
        return f"{reais} reais"
    return f"{reais} e {cent:02d}"


def roteiro_item(o, nome, rank):
    r = HI.montar_roteiro(o)
    r["quem"] = "mae"
    tipo = r["tipo"]
    ondes, noites = HI.CENAS_ONDE.get(tipo, (("sala", "cozinha", "varanda"), (False, False, False)))
    p = V._pct(o)
    a = dict(cena="descoberta", onde=ondes[1], noite=noites[1],
             fala=f"Número {NUM[rank]}: {nome.lower()}!", l1=f"#{rank}", l2=nome.upper())
    b = dict(cena="uso", onde=ondes[2], noite=noites[2],
             fala=f"Por só {_preco_falado(float(o['preco']))}. {p}% off!",
             l1=f"-{p}% OFF", l2=f"SÓ {V._brl(float(o['preco']))}")
    r["cenas"] = [a, b]
    r["onde"], r["noite"] = a["onde"], a["noite"]
    return r


def cena_fim(td, lojas):
    q = I.Quadro(V.VERM)
    q.camada(lambda dr, c: dr.text((V.M, 300), "QUER SABER", font=V._f("painel", 150), fill=V.BRANCO), td, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 450), "DAS PRÓXIMAS", font=V._f("painel", 150), fill=V.BRANCO), td, 0.12)
    q.camada(lambda dr, c: dr.text((V.M, 600), "OFERTAS?", font=V._f("painel", 210), fill=V.TINTA), td, 0.24)
    q.camada(lambda dr, c: dr.text((V.M, 880), "É só curtir e seguir", font=V._f("texto7", 62), fill=V.BRANCO), td, 1.6)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 970, "A PÁGINA!", V._f("painel", 170), fundo=V.AMAR, pad=(32, 18)), td, 1.8)
    q.camada(lambda dr, c: dr.text((V.M, 1230), "Links de todas as ofertas na bio", font=V._f("texto7", 50), fill=V.BRANCO), td, 2.6)

    def rod(dr, c):
        dr.text((V.M, 1330), V.SITE, font=V._f("mono6", 56), fill=V.BRANCO)
        dr.text((V.M, 1410), V.INSTAGRAM, font=V._f("mono", 50), fill=V.BRANCO)
        dr.line([V.M, 1720, W - V.M, 1720], fill=V.BRANCO, width=3)
        dr.text((V.M, 1750), f"#publi · Links de afiliado · Preço pode mudar", font=V._f("mono", 30), fill=V.BRANCO)
    q.camada(rod, td, 2.8)
    # coração pulsando (curtir)
    if td > 2.0:
        k = HI.ease((td - 2.0) / 0.3) * (1 + 0.08 * math.sin((td - 2.0) * 7))
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(s)
        c.translate(890, 1060); c.scale(k * 1.25, k * 1.25)
        c.move_to(0, 40); c.curve_to(-120, -40, -60, -120, 0, -60); c.curve_to(60, -120, 120, -40, 0, 40)
        c.close_path(); c.set_source_rgb(1, 1, 1); c.fill_preserve()
        c.set_source_rgb(*[int(V.TINTA[i:i + 2], 16) / 255 for i in (1, 3, 5)]); c.set_line_width(8); c.stroke()
        q.img.alpha_composite(HI.cairo_para_pil(s))
    return HI.transicao(q.img, td)


def gerar(cfg_path):
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    ofs = {o["id"]: o for o in json.loads(HI.OFERTAS.read_text(encoding="utf-8"))["ofertas"]}
    itens = [(ofs[i["id"]], i["nome"]) for i in cfg["itens"] if i["id"] in ofs and float(ofs[i["id"]].get("preco") or 0)]
    if len(itens) < 3:
        raise SystemExit("ofertas insuficientes (saíram do site?)")
    n = len(itens)
    tmp = Path(tempfile.mkdtemp(prefix="top-"))
    try:
        fotos = [HI.foto_produto(o, tmp) for o, _ in itens]
        filmes = []
        for k, ((o, nome), foto) in enumerate(zip(itens, fotos)):
            rank = n - k
            r = roteiro_item(o, nome, rank)
            filmes.append((HI.Filme(o, r, foto), r))
        # gancho: mamãe na sala, surpresa, com os adesivos de todos os produtos
        o0 = itens[-1][0]
        rg = HI.montar_roteiro(o0); rg["quem"] = "mae"
        maxp = max(V._pct(o) for o, _ in itens)
        gancho = dict(cena="descoberta", onde="sala", noite=False,
                      fala=f"Os {NUM.get(n, n)} maiores descontos de hoje, e ainda estão valendo!",
                      l1=f"TOP {n} DESCONTOS", l2=f"DE HOJE · ATÉ -{maxp}%")
        gancho.update({k: v.replace("{maxp}", str(maxp)) for k, v in cfg.get("gancho", {}).items()})
        rg["cenas"] = [gancho]; rg["onde"], rg["noite"] = "sala", False
        fg = HI.Filme(o0, rg, None)
        fg.grande = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        mini = [HI.adesivo(f, 250) for f in fotos]
        lojas = " e ".join(sorted({o["loja"] for o, _ in itens}))
        fim_fala = "Quer ficar sabendo das próximas ofertas? É só curtir e seguir a paginha!"

        # sequência de planos: (tipo, filme, cena)
        planos = [("gancho", fg, gancho)]
        for f, r in filmes:
            planos += [("item", f, r["cenas"][0]), ("item", f, r["cenas"][1])]
        planos.append(("fim", None, dict(fala=fim_fala)))

        falas = [HI._narrar(p[2]["fala"], tmp / f"f{i}.wav") for i, p in enumerate(planos)]
        lead, respiro = 0.12, 0.22
        dur = []
        for (tp, _, cn), f in zip(planos, falas):
            minimo = 1.7 if tp == "item" else 2.4
            dur.append(max(minimo, round((lead + len(f) / SR + respiro) * FPS) / FPS))
        dur[-1] = max(dur[-1] + 1.2, 4.8)
        total = sum(dur)
        print(f"[top] {len(planos)} planos, {total:.1f} s")
        if total > 58 and not cfg.get("so_quadros"):
            raise SystemExit(f"vídeo longo demais: {total:.1f} s")
        ns = int(round(total * SR))
        voz = np.zeros(ns); ini = 0.0
        for i, f in enumerate(falas):
            off = int((ini + lead) * SR); k = min(len(f), ns - off)
            voz[off:off + k] += f[:k]; ini += dur[i]
        tr = I.trilha(total, bpm=104)
        tr = np.pad(tr, (0, max(0, ns - len(tr))))[:ns]
        env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
        mix = voz + tr * 0.24 * (1 - 0.6 * np.clip(env / 0.05, 0, 1))
        mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
        wav = tmp / "audio.wav"
        I.gravar(wav, mix)
        destino = RAIZ / cfg["saida"]
        destino.parent.mkdir(parents=True, exist_ok=True)
        so = cfg.get("so_quadros")  # testes: [segundos...] -> salva PNGs em vez do vídeo
        proc = None
        if not so:
            proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                     "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium",
                                     "-tune", "animation", "-crf", "21", "-maxrate", "1000k", "-bufsize", "2000k",
                                     "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
                                     "-movflags", "+faststart", str(destino)], stdin=subprocess.PIPE)
        tg = 0.0
        alvo = sorted(so or [])
        for (tp, filme, cena), d in zip(planos, dur):
            nq = int(round(d * FPS))
            for qd in range(nq):
                t = tg + qd / FPS; td = qd / FPS
                if so and not any(abs(t - s) < 0.5 / FPS for s in alvo):
                    continue
                if tp == "fim":
                    img = cena_fim(td, lojas)
                else:
                    img = filme.quadro(cena, t, td, d)
                    if tp == "gancho":
                        for j, m in enumerate(mini):
                            kj = HI.ease_io((td - 0.25 - 0.18 * j) / 0.35)
                            if kj <= 0:
                                continue
                            ang = math.pi * (0.15 + 0.7 * j / max(1, len(mini) - 1))
                            x = 540 - 330 * math.cos(ang); y = 860 - 260 * math.sin(ang)
                            pop = 1 + 0.12 * math.sin(math.pi * min(1, (td - 0.25 - 0.18 * j) / 0.35))
                            HI.colar(img, m, x, y, 0.9 * kj * pop, 6 * math.sin(td * 2 + j))
                if so:
                    img.convert("RGB").save(destino.parent / f"teste-{t:05.2f}.png")
                else:
                    proc.stdin.write(img.convert("RGB").tobytes())
            tg += d
        if proc:
            proc.stdin.close(); proc.wait()
        # legenda do post
        linhas = [cfg.get("titulo", f"TOP {n} descontos de hoje 🔥 até {maxp}% OFF").replace("{maxp}", str(maxp)), ""]
        for k, (o, nome) in enumerate(itens):
            linhas.append(f"#{n - k} {nome}: de {V._brl(float(o['preco_antigo']))} por {V._brl(float(o['preco']))} (-{V._pct(o)}%) · {o['loja']}")
        linhas += ["", "❤️ Quer ficar sabendo das próximas ofertas? Curte e segue a página!",
                   "👉 Todos os links na bio: descontouofertas.com.br", "⚠️ Preço pode mudar a qualquer momento",
                   "#publi #achadinhos #promoção #descontos #ofertasdodia", "", "Links diretos:"]
        for k, (o, nome) in enumerate(itens):
            linhas.append(f"#{n - k} {nome}: {o['link']}")
        destino.with_suffix(".txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
        print(f"[ok] {destino} — {total:.1f} s")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    gerar(sys.argv[1])
