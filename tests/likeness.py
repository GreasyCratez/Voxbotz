"""How well do the bands of the output move like the bands of the speech that went in? (after STOI: short-time correlation
of one-third octave envelopes, 0..1). likeness.py <in> <out> [offset seconds]"""
import sys, wave, glob, os, numpy as np
def rd(p):
    w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels())[:, 0] / 32768; return x, w.getframerate()
def env(x, sr):
    N, H = 1024, 512; n = (len(x) - N) // H; w = np.hanning(N)
    S = np.abs(np.fft.rfft(np.stack([x[i * H:i * H + N] * w for i in range(n)]), axis=1)) ** 2; f = np.fft.rfftfreq(N, 1 / sr)
    c = 160 * 2 ** (np.arange(17) / 3); return np.stack([np.sqrt(S[:, (f >= a * 2 ** (-1 / 6)) & (f < a * 2 ** (1 / 6))].sum(1) + 1e-12) for a in c], 1)
def score(a, b):
    n = min(len(a), len(b)); a, b = a[:n], b[:n]; on = a.sum(1) > a.sum(1).max() * 0.02; a, b = a[on], b[on]; T = 30; r = []
    for i in range(0, max(1, len(a) - T), 5):
        x, y = a[i:i + T], b[i:i + T]; x = x - x.mean(0); y = y - y.mean(0); r.append((x * y).sum(0) / np.sqrt((x * x).sum(0) * (y * y).sum(0) + 1e-20))
    r = np.array(r); r2 = []
    for i in range(0, len(a), 3):                         # and the shape across the bands at one moment (the vowel)
        x, y = np.log(a[i] + 1e-4), np.log(b[i] + 1e-4); r2.append(np.corrcoef(x, y)[0, 1])
    return r.mean(0), np.nanmean(r2)
if __name__ == "__main__":
    A, B = sys.argv[1:3]; T, V = [], []
    for p in sorted(glob.glob(A + "/*.wav"))[::4]:
        a, sr = rd(p); b, _ = rd(os.path.join(B, os.path.basename(p))); a = np.concatenate([np.zeros(int(0.25 * sr)), a])
        best = max((score(env(a, sr), env(b[k:], sr)) for k in (0, 300, 600, 900)), key=lambda q: q[0].mean()); T.append(best[0]); V.append(best[1])
    T = np.array(T).mean(0); print("time %.3f  shape %.3f   bands " % (T.mean(), np.mean(V)) + " ".join("%.2f" % x for x in T), " ".join(sys.argv[3:]))
