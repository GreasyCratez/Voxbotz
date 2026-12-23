"""Spectrograms of some words, one row per word, one column per folder: look.py out.png folder[@offset] ... -- word numbers"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, likeness as k
from PIL import Image
i = sys.argv.index("--"); rows = []
for w in map(int, sys.argv[i + 1:]):
    r = []
    for a in sys.argv[2:i]:
        d, _, o = a.partition("@"); x, sr = k.rd("%s/%02d.wav" % (d, w)); x = x[int(float(o or 0) * sr):][:int(.75 * sr)]; x = np.pad(x, (0, int(.75 * sr) - len(x)))
        N = 512; S = np.array([np.abs(np.fft.rfft(x[j:j + N] * np.hanning(N), 2048))[:330] for j in range(0, len(x) - N, 96)]).T[::-1]
        S = 20 * np.log10(S / S.max() + 1e-5); r.append(np.pad(np.clip((S + 50) / 50 * 255, 0, 255).astype(np.uint8), 2, constant_values=90))
    rows.append(np.hstack(r))
Image.fromarray(np.vstack(rows)).resize((1300, 1500)).save(sys.argv[1])
