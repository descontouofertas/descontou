"""Som de abertura "achadinho": arpejo de marimba + sino agudo + brilho de moedas (gerado por código).

Uso: python motor/som.py saida.wav
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 44100


def _nota(n: int) -> float:
    return 440 * 2 ** ((n - 69) / 12)


def _sino(f, d, amp=1.0, bril=1.0):
    t = np.arange(int(d * SR)) / SR
    mod = np.sin(2 * np.pi * f * 3.5 * t) * bril * 2.2 * np.exp(-t * 6)
    s = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 2.2)
    s += 0.35 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 4)
    s += 0.18 * np.sin(2 * np.pi * f * 4.07 * t) * np.exp(-t * 7)
    return s * np.minimum(t / 0.004, 1) * amp


def _marimba(f, d, amp=1.0):
    t = np.arange(int(d * SR)) / SR
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t * 5) + 0.5 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 14)
         + 0.2 * np.sin(2 * np.pi * f * 10 * t) * np.exp(-t * 30))
    return s * np.minimum(t / 0.002, 1) * amp


def _brilho(d, amp=0.15, semente=1):
    r = np.random.default_rng(semente)
    n = int(d * SR)
    s = np.zeros(n)
    for _ in range(28):
        i = int(r.uniform(0, 0.7) * n)
        f = r.uniform(3000, 8000)
        t = np.arange(int(0.08 * SR)) / SR
        g = np.sin(2 * np.pi * f * t) * np.exp(-t * 40) * r.uniform(0.3, 1)
        k = max(0, min(len(g), n - i))
        s[i:i + k] += g[:k]
    return s * amp


def _misturar(partes, total):
    out = np.zeros(int(total * SR))
    for ini, sig in partes:
        i = int(ini * SR)
        k = max(0, min(len(sig), len(out) - i))
        out[i:i + k] += sig[:k]
    return out


def _reverb(x, seg=0.9, wet=0.2, semente=3):
    r = np.random.default_rng(semente)
    n = int(seg * SR)
    t = np.arange(n) / SR
    ir = r.normal(0, 1, n) * np.exp(-t / (seg / 6))
    ir = np.convolve(ir, np.ones(8) / 8, "same")
    ir /= np.sqrt((ir ** 2).sum())
    m = len(x) + n
    tam = 1 << (m - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, tam) * np.fft.rfft(ir, tam), tam)[:m]
    out = np.zeros(m)
    out[:len(x)] += x
    return out + wet * y


def sinal() -> np.ndarray:
    """O som em float mono, 44,1 kHz, pico 0,89."""
    notas = [72, 76, 79, 84, 88]
    x = _misturar([(i * 0.07, _marimba(_nota(n), 0.9, 0.8)) for i, n in enumerate(notas)]
                  + [(0.35, _sino(_nota(91), 1.3, 0.45)), (0.3, _brilho(1.0))], 1.8)
    x = _reverb(x)
    return x / np.max(np.abs(x)) * 0.89


def gravar(destino: Path, x: np.ndarray):
    est = np.stack([x, x], 1)
    dados = (np.clip(est, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    str(destino)], input=dados, check=True)


if __name__ == "__main__":
    gravar(Path(sys.argv[1] if len(sys.argv) > 1 else "som-abertura.wav"), sinal())
