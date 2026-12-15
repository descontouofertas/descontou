"""Finaliza um vídeo feito em outra IA (anime realista) no padrão Descontou.

Recebe um .json com o vídeo de origem, a oferta e o roteiro, e gera um Short 1080x1920 com:
legendas grandes no topo, narração pt-BR (edge-tts), carta de preço com a foto real do produto,
trilha leve e a tela final vermelha « Esse achadinho está no DESCONTOU · LINK NA BIO ».

Uso:
    python motor/finalizar_ia.py exemplos/ia/utensilios-silicone.json
Formato do .json:
{
  "video": "exemplos/ia/utensilios-silicone-ia.mp4",
  "oferta": "shopee-19297921250",
  "saida": "exemplos/ia/short-utensilios-silicone.mp4",
  "titulo_yt": "...",           # título do Short (1ª linha do .txt)
  "falas": [ {"ini": 0.0, "fala": "...", "l1": "...", "l2": "...", "preco": false}, ... ],
  "fim": ["COZINHA", "LINDA."],
  "cta": "Esse achadinho tá no Descontou! ...",
  "hashtags": "#publi #achadinhos #anime #casa #promoção"
}
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import historia as HI  # noqa: E402
import institucional as I  # noqa: E402
import vitrine as V  # noqa: E402

W, H, FPS, SR = HI.W, HI.H, HI.FPS, HI.SR
RAIZ = AQUI.parent


def quadros_origem(video, tmp):
    """Extrai os quadros do vídeo da IA já em 1080x1920 e 30 fps (corte central se a proporção diferir)."""
    pasta = tmp / "q"
    pasta.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                    f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS}",
                    "-q:v", "2", str(pasta / "%05d.jpg")], check=True)
    return sorted(pasta.glob("*.jpg"))


def main(cfg_path):
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    ofertas = {o["id"]: o for o in json.loads((RAIZ / "site" / "ofertas.json").read_text(encoding="utf-8"))["ofertas"]}
    o = ofertas[cfg["oferta"]]
    tmp = Path(tempfile.mkdtemp(prefix="ia-"))
    try:
        foto = HI.foto_produto(o, tmp)
        card = HI.etiqueta_preco(o, foto)
        frames = quadros_origem(RAIZ / cfg["video"], tmp)
        dur_ia = len(frames) / FPS

        # narração: cada fala começa no seu "ini" (ou logo depois da anterior, se ela ainda não acabou)
        falas, fim_ant = [], 0.0
        for i, f in enumerate(cfg["falas"]):
            a = HI._narrar(f["fala"], tmp / f"f{i}.wav")
            ini = max(f["ini"], fim_ant + 0.2)
            falas.append((ini, a))
            fim_ant = ini + len(a) / SR
        cta_a = HI._narrar(cfg["cta"], tmp / "cta.wav")
        ini_cta = max(dur_ia, fim_ant + 0.3)
        dur_cta = max(3.6, len(cta_a) / SR + 1.0)
        total = ini_cta + dur_cta
        n = int(round(total * SR))
        voz = np.zeros(n)
        for ini, a in falas + [(ini_cta + 0.25, cta_a)]:
            off = int(ini * SR)
            k = min(len(a), n - off)
            voz[off:off + k] += a[:k]
        tr = I.trilha(total, bpm=88)
        tr = np.pad(tr, (0, max(0, n - len(tr))))[:n]
        env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
        mix = voz + tr * 0.22 * (1 - 0.6 * np.clip(env / 0.05, 0, 1))
        mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
        wav = tmp / "audio.wav"
        I.gravar(wav, mix)

        # janelas de legenda: cada fala vale até o início da próxima (ou fim do trecho da IA)
        inicios = [f["ini"] for f in cfg["falas"]] + [ini_cta]
        saida = RAIZ / cfg["saida"]
        saida.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "slow",
                                 "-crf", "21", "-maxrate", "1400k", "-bufsize", "2800k", "-profile:v", "high",
                                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
                                 "-movflags", "+faststart", str(saida)], stdin=subprocess.PIPE)
        nq = int(round(total * FPS))
        ultimo = None
        for q in range(nq):
            t = q / FPS
            if t < ini_cta:
                idx = min(q, len(frames) - 1)
                if ultimo is None or idx != ultimo[0]:
                    ultimo = (idx, Image.open(frames[idx]).convert("RGBA"))
                img = ultimo[1].copy()
                img.alpha_composite(HI.vinheta_leve)
                for j, f in enumerate(cfg["falas"]):
                    if inicios[j] <= t < inicios[j + 1]:
                        td = t - inicios[j]
                        HI.legenda(img, f.get("l1", ""), f.get("l2", ""), HI.ease(td / 0.35))
                        if f.get("preco"):
                            kp = HI.ease((td - 0.3) / 0.4)
                            if kp > 0:
                                HI.colar(img, card, 540 + int((1 - kp) * 900), 1600, 1.0)
            else:
                img = HI.cena_cta(o, cfg["fim"], t - ini_cta)
                img = HI.transicao(img, t - ini_cta)
            proc.stdin.write(img.convert("RGB").tobytes())
        proc.stdin.close()
        proc.wait()

        # legenda do post (1ª linha = título do Short, depois "---" para o youtube_um.py)
        p = V._pct(o)
        txt = "\n".join([
            cfg["titulo_yt"], "---",
            "❤️ Curte o vídeo e se inscreve no canal pra não perder nenhuma oferta!", "",
            f"{o['titulo']} com {p}% OFF" if p else o["titulo"],
            f"De {V._brl(float(o['preco_antigo']))} por {V._brl(float(o['preco']))} (-{p}%)" if p else V._brl(float(o["preco"])),
            f"🛒 {'No' if o['loja'] == 'Mercado Livre' else 'Na'} {o['loja']}", "",
            "👉 Todas as ofertas do dia: https://descontouofertas.com.br",
            "⚠️ Preço pode mudar a qualquer momento",
            cfg["hashtags"], "",
            f"Link direto: {o['link']}",
        ])
        saida.with_suffix(".txt").write_text(txt + "\n", encoding="utf-8")
        print(f"[ok] {saida} — {total:.1f} s")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# vinheta mais suave que a dos desenhos (o vídeo da IA já tem luz própria)
_v = np.array(HI.vinheta())
_v[..., 3] = (_v[..., 3] * 0.45).astype(np.uint8)
HI.vinheta_leve = Image.fromarray(_v, "RGBA")

if __name__ == "__main__":
    main(sys.argv[1])
