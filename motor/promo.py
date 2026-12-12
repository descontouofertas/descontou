"""Shorts "comerciais" do Descontou: o site real rolando no celular + narração + trilha.

Gera algumas versões (roteiros diferentes) a partir da mesma captura do site:
    python motor/reel_site.py capturar tmp/site
    python motor/promo.py tmp/site promos/
Cada versão sai como promos/promo-N.mp4 + promos/promo-N.txt (título e descrição para o YouTube).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import institucional as I  # noqa: E402  (narrar, trilha, ler, gravar, SR)
import reel_site  # noqa: E402
import som  # noqa: E402

SR = I.SR

# Janelas das cenas do reel_site (início, fim) — a voz entra 0,1 s depois da cena.
JANELAS = [(0.0, 1.4), (1.4, 4.6), (4.6, 8.4), (8.4, 11.6), (11.6, 14.6), (14.6, 17.2), (17.2, 20.0)]

ROTEIROS = [
    {
        "titulo": "O site das ofertas verificadas 🔥 Shopee, Mercado Livre e Amazon #shorts",
        "falas": [
            "Descontou!",
            "Todo dia, a melhor oferta em destaque.",
            "Os maiores descontos da Shopee, do Mercado Livre e da Amazon.",
            "Filtre por casa, beleza, moda e tecnologia.",
            "Na Amazon, você confere o preço direto na loja.",
            "Preço conferido e link direto da loja.",
            "Todas as ofertas no link da bio!",
        ],
    },
    {
        "titulo": "Pare de cair em desconto falso 🚫 Achadinhos verificados #shorts",
        "falas": [
            "Descontou!",
            "Cansou de desconto falso?",
            "A gente caça as promoções de verdade pra você.",
            "Casa, beleza, moda e tecnologia num lugar só.",
            "Shopee, Mercado Livre e Amazon.",
            "Com link direto da loja, sem enrolação.",
            "Corre no link da bio!",
        ],
    },
    {
        "titulo": "Achadinhos do dia em 20 segundos ⚡ descontouofertas.com.br #shorts",
        "falas": [
            "Descontou!",
            "Quer economizar sem perder tempo?",
            "Aqui só entra desconto que vale a pena.",
            "Escolha a categoria e ache rapidinho.",
            "Ofertas novas todos os dias.",
            "O preço muda rápido, então não vacila.",
            "Link na bio: descontou ofertas ponto com ponto bê erre!",
        ],
    },
]

DESCRICAO = """{gancho}
No Descontou você encontra as melhores ofertas da Shopee, Mercado Livre e Amazon num só lugar, com preço conferido e link direto da loja.

👉 Todas as ofertas: https://descontouofertas.com.br
📸 Instagram: @descontouofertas__

Os preços mudam rápido: confira sempre o valor na loja antes de comprar.
#publi: alguns links são de afiliado — você não paga nada a mais.

#achadinhos #promoção #ofertas #shopee"""


def caber(fala: np.ndarray, janela: float, tmp: Path, i: int) -> np.ndarray:
    """Se a fala não cabe na janela da cena, acelera um pouco (no máximo 18%)."""
    dur = len(fala) / SR
    if dur <= janela or dur == 0:
        return fala
    fator = min(dur / janela, 1.18)
    a, b = tmp / f"lento{i}.wav", tmp / f"rapido{i}.wav"
    I.gravar(a, fala)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a), "-af", f"atempo={fator:.3f}", "-ac", "1",
                    "-ar", str(SR), str(b)], check=True)
    return I.ler(b)


def audio(falas_txt: list[str], tmp: Path, total: float) -> Path:
    n = int(total * SR)
    voz = np.zeros(n)
    for i, (txt, (ini, fim)) in enumerate(zip(falas_txt, JANELAS)):
        f = I.narrar(txt, tmp / f"f{i}.wav")
        off = 0.10 if i == 0 else 0.15
        f = caber(f, (fim - ini) - off - 0.15, tmp, i)
        j = int((ini + off) * SR)
        k = max(0, min(len(f), n - j))
        voz[j:j + k] += f[:k]
    mix = voz.copy()
    s = som.sinal()
    mix[: min(len(s), n)] += s[: min(len(s), n)] * 0.55
    ini_mus = JANELAS[0][1]
    tr = I.trilha(total - ini_mus)
    env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
    duck = 1 - 0.65 * np.clip(env / 0.05, 0, 1)
    j = int(ini_mus * SR)
    k = min(len(tr), n - j)
    mix[j:j + k] += tr[:k] * 0.30 * duck[j:j + k]
    mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
    wav = tmp / "audio.wav"
    I.gravar(wav, mix)
    return wav


def gerar(pasta_site: Path, destino: Path) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="promo-"))
    mudo = tmp / "mudo.mp4"
    reel_site.montar(pasta_site, mudo)
    total = reel_site.DUR
    feitos = []
    for k, r in enumerate(ROTEIROS, 1):
        sub = tmp / f"v{k}"
        sub.mkdir()
        wav = audio(r["falas"], sub, total)
        out = destino / f"promo-{k}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mudo), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                        str(out)], check=True)
        gancho = r["falas"][1]
        (destino / f"promo-{k}.txt").write_text(
            r["titulo"] + "\n---\n" + DESCRICAO.format(gancho=gancho + " 🔥"), encoding="utf-8")
        feitos.append(out)
        print(f"[promo] {out}")
    return feitos


if __name__ == "__main__":
    gerar(Path(sys.argv[1]), Path(sys.argv[2]))
