"""How different do the programs sound, and how much like a voice? Reads the probe's renders (build/demo/*.wav).

    python tools/run_probe.py --wav && python tools/tone_check.py [name ...]

For every program: the long-term spectrum in third octaves (200 Hz .. 8 kHz), as a curve of dB around its own mean.
  peaks    how far the curve's bumps stand out of its own smooth trend (dB, the two biggest averaged): fixed resonances
           in the 400 .. 3500 Hz range are what makes a sound vowel-like
  centre   the spectral centre in Hz: bright or dark
  nearest  the program whose curve is closest, and how far apart (dB RMS): a small number = they sound alike
"""
import sys, wave, pathlib
import numpy as np

root = pathlib.Path(__file__).resolve().parents[1]
BANDS = 200.0 * 2 ** (np.arange(17) / 3.0)


def curve(path):
    with wave.open(str(path)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        x = np.frombuffer(w.readframes(n), "<i2").astype(np.float64).reshape(-1, ch).mean(axis=1) / 32768
    x = x[: int(sr * 4.6)]
    size, hop = 8192, 4096
    win = np.hanning(size)
    spec = np.mean([np.abs(np.fft.rfft(x[i:i + size] * win)) ** 2 for i in range(0, len(x) - size, hop)], axis=0)
    f = np.fft.rfftfreq(size, 1 / sr)
    db = np.array([10 * np.log10(1e-12 + spec[(f >= b / 2 ** (1 / 6)) & (f < b * 2 ** (1 / 6))].sum()) for b in BANDS])
    centre = float((f * spec).sum() / spec.sum())
    return db - db.mean(), centre


def peaks(c):
    trend = np.polyval(np.polyfit(np.arange(len(c)), c, 2), np.arange(len(c)))
    r = (c - trend)[3:13]                       # 400 .. 3200 Hz
    return float(np.sort(r)[-2:].mean())


def main():
    names = sys.argv[1:]
    files = sorted((root / "build/demo").glob("*.wav"))
    data = {p.stem: curve(p) for p in files}
    keys = list(data)
    M = np.array([data[k][0] for k in keys])
    D = np.sqrt(((M[:, None, :] - M[None, :, :]) ** 2).mean(axis=2))
    np.fill_diagonal(D, 99)
    rows = []
    for i, k in enumerate(keys):
        j = int(D[i].argmin())
        rows.append((k, peaks(M[i]), data[k][1], keys[j], D[i, j]))
    for k, p, c, near, d in rows:
        if not names or k in names:
            print("%-22s peaks %4.1f dB  centre %5.0f Hz  nearest %-22s %4.1f dB" % (k, p, c, near, d))
    P = np.array([r[1] for r in rows]); N = np.array([r[4] for r in rows]); C = np.array([r[2] for r in rows])
    off = D[np.triu_indices(len(keys), 1)]
    print("ALL %d: peaks median %.1f dB (max %.1f) | nearest neighbour median %.1f dB | any two programs median %.1f dB | "
          "centre %d .. %d Hz (median %d)" % (len(keys), np.median(P), P.max(), np.median(N), np.median(off), C.min(), C.max(), np.median(C)))
    if "--curves" in sys.argv:
        for k in names:
            if k in data: print(k, " ".join("%+.0f" % v for v in data[k][0]))


if __name__ == "__main__":
    main()
