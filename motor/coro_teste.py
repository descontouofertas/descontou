"""Abertura cantada: um cantor de ópera (solo) cantando "Descontouuu", com o final acentuado.

Como funciona (tudo gerado aqui, sem usar áudio de terceiros):
  1. Uma voz fala "Descontou" (edge-tts no GitHub; espeak-ng serve para teste).
  2. O vocoder WORLD separa a fala em tom, timbre e sopro.
  3. Cada sílaba vira uma nota de uma melodia dramática em ré menor. O "touuu" final fica sustentado, com vibrato.
  4. Uma voz só, de tenor/barítono, com crescendo e vibrato largo no "touuu" (o acento do final).
  5. Reverberação de teatro de ópera. (O modo coro antigo continua disponível: gerar(..., solo=False).)

Uso: python motor/coro.py saida.wav [fala_grave.wav] [fala_aguda.wav]
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SR = 44100
FP = 5.0                      # passo de análise do WORLD, em ms
# melodia (semitons em relação a Ré4) e duração de cada sílaba "Des - con - touuu"
MELODIA = [(-5, 0.30), (0, 0.34), (3, 1.85)]       # Lá3 → Ré4 → Fá4 sustentado, com acento
VOZES = [  # (semitons de transposição, ganho, fonte, deslocamento de formantes)
    (0, 1.00, "aguda", 1.00), (0.08, 0.80, "aguda", 1.02),        # sopranos
    (-3, 0.85, "aguda", 0.97), (-2.92, 0.70, "aguda", 0.99),      # contraltos
    (-8, 0.95, "grave", 1.00), (-7.9, 0.75, "grave", 1.02),       # tenores
    (-15, 0.90, "grave", 0.95), (-14.93, 0.70, "grave", 0.97),    # baixos
]
REF_RE4 = 293.66
# Interpretação do solo, copiada da gravação de referência do Miguel (tenor em sala de ensaio):
# registro agudo (Sol4 → Lá4 → Si4 sustentado), vibrato rápido (~5,8 Hz, ±55 cents) que já entra
# no começo da nota longa, ataque com "scoop" de baixo e uma pequena caída no fim da frase.
TENOR = dict(melodia=[(5, 0.26), (7, 0.30), (9, 2.0)], vib_taxa=5.8, vib_prof=0.55, vib_atraso=0.12,
             vib_rampa=0.25, scoop=-1.0, queda_final=-0.6, brilho=6.0, formante=1.05)


def ler_wav(caminho: Path, sr: int = SR) -> np.ndarray:
    """Lê qualquer áudio como float mono em `sr` (via ffmpeg)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(caminho), "-ac", "1", "-ar", str(sr),
                        "-f", "f64le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float64).copy()


def gravar_wav(caminho: Path, estereo: np.ndarray, sr: int = SR):
    dados = (np.clip(estereo, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "2", "-i", "-",
                    str(caminho)], input=dados, check=True)


def segmentos_sonoros(f0: np.ndarray, minimo: int = 6) -> list[tuple[int, int]]:
    """Trechos com tom (vogais e consoantes sonoras), ignorando pedacinhos."""
    seg, ini = [], None
    for i, v in enumerate(np.append(f0 > 0, False)):
        if v and ini is None:
            ini = i
        elif not v and ini is not None:
            if i - ini >= minimo:
                seg.append((ini, i))
            ini = None
    return seg


def silabas(f0: np.ndarray, energia: np.ndarray | None = None) -> list[tuple[int, int]]:
    """Três trechos sonoros: De | scon | tou.

    Acha os 3 núcleos de vogal (picos de energia com tom) e corta nos vales entre eles.
    Último recurso: divide o trecho falado no tempo.
    """
    sonoro = f0 > 0
    if energia is not None and sonoro.sum() > 20:
        e = np.convolve(energia, np.ones(5) / 5, mode="same")
        ev = np.where(sonoro, e, -np.inf)
        picos = [i for i in range(1, len(ev) - 1) if np.isfinite(ev[i]) and ev[i] >= ev[i - 1] and ev[i] >= ev[i + 1]]
        escolhidos = []
        for i in sorted(picos, key=lambda i: -ev[i]):
            if all(abs(i - j) >= 14 for j in escolhidos):
                escolhidos.append(i)
            if len(escolhidos) == 3:
                break
        if len(escolhidos) == 3:
            p = sorted(escolhidos)
            cortes = [p[0] - 60] + [p[k] + int(np.argmin(e[p[k]:p[k + 1]])) for k in range(2)] + [p[2] + 120]
            seg = []
            for k in range(3):
                a, b = max(cortes[k], 0), min(cortes[k + 1], len(f0))
                idx = np.nonzero(sonoro[a:b])[0]
                if len(idx) < 4:
                    break
                seg.append((a + idx[0], a + idx[-1] + 1))
            if len(seg) == 3:
                return seg
    v = np.nonzero(sonoro)[0]
    ini, fim = (v[0], v[-1] + 1) if len(v) else (0, len(f0))
    n = fim - ini
    return [(ini, ini + n * 30 // 100), (ini + n * 36 // 100, ini + n * 62 // 100), (ini + n * 68 // 100, fim)]


def mapa_quadros(sil: list[tuple[int, int]], total: int, melodia=None) -> tuple[np.ndarray, np.ndarray]:
    """Para cada quadro de saída: qual quadro da fala usar e qual nota (índice da sílaba, -1 = consoante)."""
    origem, nota = [], []
    ataque = int(40 / FP)                   # os primeiros 40 ms de cada sílaba saem no ritmo natural
    pos = max(0, sil[0][0] - int(30 / FP))  # um respiro antes do "D"
    for k, ((a, b), (_, dur)) in enumerate(zip(sil, melodia or MELODIA)):
        origem += list(range(pos, a)); nota += [-1] * (a - pos)          # consoantes surdas (s, t)
        alvo = int(dur * 1000 / FP)
        at = min(ataque, (b - a) // 2)
        origem += list(range(a, a + at)); nota += [k] * at
        resto = alvo - at
        if k == len(sil) - 1:
            # sílaba final "tou": como um tenor brasileiro, segura o "ô" aberto (início da vogal)
            # e só fecha no "u" no fim da nota: "tôôôôu", em vez de um "u" apertado o tempo todo.
            o_a = a + at
            o_b = max(o_a + 2, a + int((b - a) * 0.45))
            u_b = max(o_b + 1, b - (b - a) // 8)
            n_o = int(resto * 0.82)
            base = np.linspace(o_a, o_b - 1, max(n_o // 3, 2))
            idx_o = np.interp(np.arange(n_o), np.linspace(0, n_o - 1, len(base) * 2 - 1),
                              np.concatenate([base, base[-2::-1]]))       # vai e volta: sem "congelar"
            idx = np.concatenate([idx_o, np.linspace(o_b, u_b - 1, resto - n_o)])
        else:
            idx = np.linspace(a + at, b - 1, max(resto, 1))
        origem += list(np.round(idx).astype(int)); nota += [k] * len(idx)
        pos = b
    return np.clip(np.array(origem), 0, total - 1), np.array(nota)


def deslocar_formantes(sp: np.ndarray, fator: float) -> np.ndarray:
    if abs(fator - 1) < 1e-3:
        return sp
    n = sp.shape[1]
    x = np.arange(n)
    return np.stack([np.interp(x / fator, x, linha, right=linha[-1]) for linha in sp])


def brilho_tenor(sp: np.ndarray, sr: int, db: float) -> np.ndarray:
    """Realça o "formante do cantor" (~2,5–3,3 kHz), o brilho metálico do tenor lírico."""
    f = np.linspace(0, sr / 2, sp.shape[1])
    ganho_db = db * np.exp(-0.5 * ((f - 2900) / 450) ** 2)
    return sp * (10 ** (ganho_db / 10))[None, :]


def cantar(fala: np.ndarray, sr: int, transp: float, formante: float, rng, acento: bool = False,
           estilo: dict | None = None) -> np.ndarray:
    import pyworld as pw
    est = estilo or {}
    melodia = est.get("melodia", MELODIA)
    ultima = len(melodia) - 1
    x = fala.astype(np.float64)
    f0, t = pw.harvest(x, sr, frame_period=FP, f0_floor=60, f0_ceil=600)
    sp = pw.cheaptrick(x, f0, t, sr)
    ap = pw.d4c(x, f0, t, sr)
    energia = np.log(np.sum(sp, axis=1) + 1e-12)
    sil = silabas(f0, energia)
    origem, nota = mapa_quadros(sil, len(f0), melodia)
    sp2, ap2 = sp[origem], ap[origem]
    sonoro = f0[origem] > 0
    tempo = np.arange(len(origem)) * FP / 1000
    # melodia + vibrato na nota longa + pequena desafinação humana
    semis = np.array([melodia[k][0] if k >= 0 else 0 for k in nota], dtype=float) + transp
    semis += rng.normal(0, 0.06)
    inicio_final = np.argmax(nota == ultima)
    t_ini = tempo - tempo[inicio_final]
    atraso, rampa = est.get("vib_atraso", 0.35), est.get("vib_rampa", 0.6)
    t_final = np.clip(t_ini - atraso, 0, None)
    taxa = est.get("vib_taxa", 5.2) + rng.uniform(-0.25, 0.25)
    fase = rng.uniform(0, 2 * np.pi)
    prof = est.get("vib_prof", 0.65 if acento else 0.45)
    vib = prof * np.minimum(t_final / rampa, 1) * np.sin(2 * np.pi * taxa * t_final + fase)
    semis += np.where(nota == ultima, vib, 0)
    if acento:   # ataque operístico: a nota final começa um pouco abaixo e "sobe" até o tom
        scoop = est.get("scoop", -1.2)
        semis += np.where((nota == ultima) & (t_ini < 0.18), scoop * (1 - np.clip(t_ini / 0.18, 0, 1)), 0)
    dur_final = tempo[-1] - tempo[inicio_final]
    if est.get("queda_final"):   # fim da frase: a voz cai levemente, como o tenor da referência
        t_q = np.clip((t_ini - (dur_final - 0.35)) / 0.35, 0, 1)
        semis += np.where(nota == ultima, est["queda_final"] * t_q ** 2, 0)
    # deslize suave entre as notas (portamento)
    semis = np.convolve(np.pad(semis, 6, mode="edge"), np.ones(13) / 13, mode="valid")
    novo_f0 = REF_RE4 * 2 ** (semis / 12)
    # sílabas cantadas ficam sonoras do começo ao fim; consoantes surdas continuam surdas
    novo_f0 = np.where((nota >= 0) & (sonoro | (nota == ultima)), novo_f0, 0)
    ap2 = np.where(novo_f0[:, None] > 0, np.minimum(ap2, 0.35) * 0.6 + 0.12, ap2)   # um pouco de sopro
    sp2 = deslocar_formantes(sp2, formante * est.get("formante", 1.0))
    if est.get("brilho"):
        sp2 = brilho_tenor(sp2, sr, est["brilho"])
    if acento:   # crescendo no "touuu": cresce até 70% da nota e segura forte
        t_pos = np.clip(t_ini, 0, None)
        ganho = np.where(nota == ultima, 0.55 + 0.6 * np.clip(t_pos / (0.7 * dur_final), 0, 1), 0.7)
        if estilo:   # o volume pulsa junto com o vibrato (como numa voz real), ±1,5 dB
            ganho = ganho * np.where(nota == ultima, 10 ** (1.5 * np.minimum(t_final / rampa, 1)
                                                            * np.sin(2 * np.pi * taxa * t_final + fase) / 20), 1)
        sp2 = sp2 * (ganho ** 2)[:, None]
    y = pw.synthesize(np.ascontiguousarray(novo_f0), np.ascontiguousarray(sp2), np.ascontiguousarray(ap2), sr,
                      frame_period=FP)
    return y


def reverb(sinal: np.ndarray, sr: int, segundos: float, rng) -> np.ndarray:
    n = int(sr * segundos)
    t = np.arange(n) / sr
    ruido = rng.normal(0, 1, n)
    # sala "escura": o brilho morre mais rápido que os graves (filtro passa-baixa que fecha com o tempo)
    grave = np.convolve(ruido, np.ones(24) / 24, mode="same")
    medio = np.convolve(ruido, np.ones(6) / 6, mode="same")
    mistura = np.exp(-t / 0.18)
    ir = (medio * mistura + grave * 2.2 * (1 - mistura)) * np.exp(-t / (segundos / 6.5))
    ir[: int(0.012 * sr)] = 0                        # pré-atraso
    ir /= np.sqrt(np.sum(ir ** 2))
    m = len(sinal) + n
    tam = 1 << (m - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(sinal, tam) * np.fft.rfft(ir, tam), tam)[:m]


def orgao(freqs: list[float], dur: float, sr: int) -> np.ndarray:
    t = np.arange(int(dur * sr)) / sr
    s = np.zeros_like(t)
    for f in freqs:
        for h, g in ((1, 1), (2, 0.5), (3, 0.28), (4, 0.18), (6, 0.08)):
            s += g * np.sin(2 * np.pi * f * h * t * (1 + 0.0015 * np.sin(2 * np.pi * 0.3 * t)))
    env = np.minimum(t / 0.35, 1) * np.minimum((dur - t) / 0.6, 1)
    return s * np.clip(env, 0, 1)


def bumbo(sr: int) -> np.ndarray:
    t = np.arange(int(1.4 * sr)) / sr
    f = 38 + 70 * np.exp(-t * 9)
    return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 3.2)


def gerar(destino: Path, fala_grave: Path, fala_aguda: Path | None = None, semente: int = 7,
          solo: bool = True) -> Path:
    rng = np.random.default_rng(semente)
    falas = {"grave": ler_wav(fala_grave), "aguda": ler_wav(fala_aguda or fala_grave)}
    if fala_aguda is None:                  # uma só voz: sobe o timbre para fazer as vozes agudas
        VOZ_FORM = {"aguda": 1.12, "grave": 1.0}
    else:
        VOZ_FORM = {"aguda": 1.0, "grave": 1.0}
    if solo:
        return _gerar_solo(destino, falas["grave"], rng)
    canais = []
    for transp, ganho, fonte, form in VOZES:
        y = cantar(falas[fonte], SR, transp, form * VOZ_FORM[fonte], rng) * ganho
        cauda_voz = int(0.25 * SR)               # cada cantor termina suave, sem corte seco
        y[-cauda_voz:] *= np.linspace(1, 0, cauda_voz) ** 1.5
        y = np.concatenate([np.zeros(int(rng.uniform(0, 0.03) * SR)), y])     # cantores não entram juntos
        pan = rng.uniform(-0.6, 0.6)
        canais.append((y, pan))
    n = max(len(y) for y, _ in canais)
    coro = np.zeros((2, n))
    for y, pan in canais:
        y = y / (np.max(np.abs(y)) + 1e-9)
        coro[0, : len(y)] += y * np.sqrt((1 - pan) / 2)
        coro[1, : len(y)] += y * np.sqrt((1 + pan) / 2)
    coro /= np.max(np.abs(coro)) + 1e-9
    # acorde de ré menor por baixo, entrando com a nota longa
    ini_longa = int((MELODIA[0][1] + MELODIA[1][1]) * SR)
    pad = orgao([73.42, 146.83, 174.61, 220.0], n / SR - ini_longa / SR + 0.4, SR) * 0.10
    hit = bumbo(SR) * 0.55
    seco = coro.copy()
    for c in range(2):
        seco[c, ini_longa: ini_longa + len(pad)] += pad[: n - ini_longa]
        seco[c, ini_longa: ini_longa + len(hit)] += hit[: n - ini_longa]
    rampa = int(0.3 * SR)
    seco[:, -rampa:] *= np.linspace(1, 0, rampa)
    cauda = int(0.9 * SR)
    saida = np.zeros((2, n + cauda))
    for c in range(2):
        mol = reverb(seco[c], SR, 2.4, rng)[: n + cauda]
        saida[c, :n] += seco[c] * 0.72
        saida[c] += mol * 0.42
    fade = np.linspace(1, 0, int(0.5 * SR)) ** 2
    saida[:, -len(fade):] *= fade
    saida /= np.max(np.abs(saida)) / 0.89
    gravar_wav(destino, saida.T)
    return destino


def _gerar_solo(destino: Path, fala: np.ndarray, rng) -> Path:
    """Um tenor só, com o final acentuado, num teatro."""
    y = cantar(fala, SR, 0, 1.0, rng, acento=True, estilo=TENOR)
    fim = int(0.22 * SR)
    y[-fim:] *= np.linspace(1, 0, fim) ** 1.3
    y /= np.max(np.abs(y)) + 1e-9
    cauda = int(1.0 * SR)
    saida = np.zeros((2, len(y) + cauda))
    for c in range(2):
        mol = reverb(y, SR, 1.9, rng)[: len(y) + cauda]
        saida[c, : len(y)] += y * 0.85
        saida[c] += mol * 0.32
    fade = np.linspace(1, 0, int(0.45 * SR)) ** 2
    saida[:, -len(fade):] *= fade
    saida /= np.max(np.abs(saida)) / 0.89
    gravar_wav(destino, saida.T)
    return destino


def falar_espeak(texto: str, destino: Path, grave: bool) -> Path:
    voz = "pt-br+m3" if grave else "pt-br+f3"
    subprocess.run(["espeak-ng", "-v", voz, "-s", "120", "-w", str(destino), texto], check=True)
    return destino


if __name__ == "__main__":
    saida = Path(sys.argv[1] if len(sys.argv) > 1 else "abertura.wav")
    if len(sys.argv) > 2:
        gerar(saida, Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
    else:
        tmp = Path(tempfile.mkdtemp())
        gerar(saida, falar_espeak("Descontou", tmp / "g.wav", True), falar_espeak("Descontou", tmp / "a.wav", False))
    print(f"[ok] {saida}")
