"""Reel mudo (20 s) apresentando o site: o site real rolando dentro de um celular + títulos animados.

Uso:
    python motor/reel_site.py capturar tmp/site      # tira print do site real (Playwright)
    python motor/reel_site.py montar tmp/site saida.mp4
A música é colocada depois, no próprio Instagram.
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import vitrine as V  # noqa: E402

W, H, FPS = 1080, 1920, 30
import os
URL = os.environ.get("SITE_URL", "https://descontouofertas.com.br/")
VW, VH, DPR = 390, 844, 2          # celular
TELA_W = 640                        # largura da tela do celular no vídeo
ESC = TELA_W / (VW * DPR)           # px da captura -> px do vídeo
TELA_X = (W - TELA_W) // 2
TELA_Y = 560
DUR = 20.0


def capturar(pasta: Path, chrome: str | None = None):
    from playwright.sync_api import sync_playwright
    pasta.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": VW, "height": VH}, device_scale_factor=DPR, is_mobile=True,
                        has_touch=True, locale="pt-BR")
        pg.goto(URL, wait_until="networkidle")
        # força o carregamento das fotos "lazy" rolando a página
        alt = pg.evaluate("document.body.scrollHeight")
        for y in range(0, alt, 500):
            pg.evaluate(f"window.scrollTo(0,{y})")
            pg.wait_for_timeout(120)
        pg.evaluate("window.scrollTo(0,0)")
        pg.wait_for_timeout(1500)
        pos = pg.evaluate("""() => {
          const y = s => { const e = document.querySelector(s); return e && !e.hidden ? e.getBoundingClientRect().top + scrollY : null; };
          return {hero: y('#hero'), maiores: y('#maiores'), filtros: y('#filtros'), grade: y('#grade'),
                  amazon: y('#secAmazon'), como: y('.como'), altura: document.body.scrollHeight};
        }""")
        pg.screenshot(path=str(pasta / "site.png"), full_page=True)
        (pasta / "pos.json").write_text(json.dumps(pos))
        b.close()
    print("[ok] captura", pos)


# ---------- animação ----------

def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


def camada(base, desenhar, k, dy=60, dx=0):
    if k <= 0:
        return
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    desenhar(ImageDraw.Draw(c))
    if k < 1:
        c.putalpha(c.getchannel("A").point(lambda v: int(v * k)))
    base.alpha_composite(c, (int(dx * (1 - k)), int(dy * (1 - k))))


# roteiro: (início, fim, título linha 1, linha 2 (destaque), posição na página)
CENAS = [
    (1.4, 4.6, "A MELHOR OFERTA", "DO DIA", "topo"),
    (4.6, 8.4, "OS MAIORES", "DESCONTOS", "grade"),
    (8.4, 11.6, "FILTRE POR", "CASA · BELEZA · MODA · TECH", "filtros"),
    (11.6, 14.6, "AMAZON:", "PREÇO DIRETO NA LOJA", "amazon"),
    (14.6, 17.2, "PREÇO CONFERIDO", "LINK DIRETO DA LOJA", "como"),
]


def montar(pasta: Path, destino: Path):
    site = Image.open(pasta / "site.png").convert("RGB")
    pos = json.loads((pasta / "pos.json").read_text())
    site = site.resize((TELA_W, int(site.height * ESC)), Image.LANCZOS)
    tela_h = H - TELA_Y - 40
    alvo = {}
    for c in CENAS:
        y = 70 if c[4] == "topo" else (pos.get(c[4]) or 0)
        alvo[c[4]] = max(0, min(int((y - 70) * DPR * ESC), site.height - tela_h))

    def rolagem(t):
        # rola suavemente até o alvo de cada cena, no começo dela
        y = 0
        for ini, fim, _, _, chave in CENAS:
            if t >= ini:
                ant = y
                y = alvo[chave]
                k = ease_io((t - ini) / 0.9)
                if k < 1:
                    return ant + (y - ant) * k
        return y

    # celular (moldura) desenhado uma vez
    moldura = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(moldura)
    d.rounded_rectangle([TELA_X - 22, TELA_Y - 22, TELA_X + TELA_W + 22, H + 120], radius=70, fill=V.TINTA)
    mascara = Image.new("L", (TELA_W, tela_h), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, TELA_W, tela_h + 80], radius=50, fill=255)

    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "64k", "-t", f"{DUR}", "-movflags", "+faststart", str(destino)],
                            stdin=subprocess.PIPE)
    n = int(DUR * FPS)
    for q in range(n):
        t = q / FPS
        img = Image.new("RGBA", (W, H), V.PAPEL)
        if t < 1.4:                                      # abertura: logo
            g = V.cena_gancho({"titulo": "", "loja": ""}).convert("RGBA")
            dr = ImageDraw.Draw(g)
            dr.rectangle([0, 1090, W, 1210], fill=V.PAPEL)
            fr = V._f("mono6", 40)
            txt = "O SITE DAS OFERTAS VERIFICADAS"
            V._etiqueta(dr, (W - dr.textlength(txt, font=fr)) / 2 - 26, 1110, txt, fr, fundo=V.DET, cor=V.BRANCO, pad=(26, 16))
            img = g
        elif t < 17.2:
            # celular entra subindo
            k = ease((t - 1.4) / 0.5)
            dy = int(700 * (1 - k))
            img.alpha_composite(moldura, (0, dy))
            y = int(rolagem(t))
            recorte = site.crop((0, y, TELA_W, y + tela_h))
            img.paste(recorte, (TELA_X, TELA_Y + dy), mascara)
            # faixa de cima
            dr = ImageDraw.Draw(img)
            V._faixa(dr, "DESCONTOUOFERTAS.COM.BR", "DESCONTOU.")
            for ini, fim, l1, l2, _ in CENAS:
                if ini <= t < fim:
                    tl = t - ini
                    camada(img, lambda dr: dr.text((V.M, 175), l1, font=V._f("painel", 120), fill=V.TINTA), ease(tl / 0.3))
                    def dest(dr, l2=l2):
                        f = V._f("painel", 120)
                        while dr.textlength(l2, font=f) > W - 2 * V.M - 50 and f.size > 50:
                            f = V._f("painel", f.size - 6)
                        V._etiqueta(dr, V.M, 320, l2, f, fundo=V.AMAR if "AMAZON" not in l1 else V.VERM,
                                    cor=V.TINTA if "AMAZON" not in l1 else V.BRANCO, pad=(22, 12))
                    camada(img, dest, ease((tl - 0.15) / 0.3))
        else:                                            # fim: chamada
            tl = t - 17.2
            img = Image.new("RGBA", (W, H), V.VERM)
            camada(img, lambda dr: dr.text((V.M, 520), "TODAS AS", font=V._f("painel", 210), fill=V.BRANCO), ease(tl / 0.3))
            camada(img, lambda dr: dr.text((V.M, 720), "OFERTAS:", font=V._f("painel", 210), fill=V.TINTA), ease((tl - 0.12) / 0.3))
            camada(img, lambda dr: V._etiqueta(dr, V.M, 1010, "LINK NA BIO", V._f("painel", 150), fundo=V.AMAR, pad=(32, 18)), ease((tl - 0.3) / 0.3))
            camada(img, lambda dr: dr.text((V.M, 1300), "descontouofertas.com.br", font=V._f("mono6", 56), fill=V.BRANCO), ease((tl - 0.45) / 0.3))
            camada(img, lambda dr: dr.text((V.M, 1390), V.INSTAGRAM, font=V._f("mono", 48), fill=V.BRANCO), ease((tl - 0.55) / 0.3))
        proc.stdin.write(img.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"[ok] {destino}")


if __name__ == "__main__":
    if sys.argv[1] == "capturar":
        capturar(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        montar(Path(sys.argv[2]), Path(sys.argv[3]))
