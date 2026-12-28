"""Original soft background music, made by this code (slow warm chords, a few quiet bells). Free to use."""
from common import Problem, ffmpeg

RATE, CHORD, FADE = 48000, 8, 3
CHORDS = [[48, 55, 60, 64, 71], [45, 52, 57, 60, 67], [41, 53, 57, 60, 64], [43, 50, 55, 59, 62]]  # Cmaj7 Am7 Fmaj7 G


def make(path, seconds):
    try:
        import numpy as np
    except ImportError:
        raise Problem("numpy is missing. Start this script with `uv run`, or install requirements.txt")
    rng = np.random.default_rng(4)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    n, t = (CHORD + FADE) * RATE, np.arange((CHORD + FADE) * RATE) / RATE
    env = np.sin(np.clip(np.minimum(t, CHORD + FADE - t) / FADE, 0, 1) * np.pi / 2) ** 2
    pads = []
    for c in CHORDS:
        p = np.zeros((n, 2))
        for j, m in enumerate(c):
            for side in (0, 1):
                for det in (-.0015, .0015):
                    w = 2 * np.pi * hz(m) * (1 + det * (1 if side else -1.3)) * t + rng.random() * 6
                    p[:, side] += (np.sin(w) + .25 * np.sin(2 * w) + .08 * np.sin(3 * w)) / (1 + .35 * j)
        pads.append(p * env[:, None])
    bars = int(seconds // CHORD) + 1
    out = np.zeros(((bars * CHORD + 20) * RATE, 2))
    bt = np.arange(4 * RATE) / RATE
    ring = np.exp(-bt * 1.3) * np.minimum(1, bt / .02)
    for i in range(bars):
        a = i * CHORD * RATE
        out[a:a + n] += pads[i % 4]
        for b in (1.5, 3.5, 6):
            m, s, g = rng.choice(CHORDS[i % 4][2:]) + 12, a + int(b * RATE), rng.uniform(.3, .7)
            y = .55 * ring * np.sin(2 * np.pi * hz(m) * bt)
            out[s:s + len(y), 0] += y * g
            out[s:s + len(y), 1] += y * (1 - g)
    out = out[:int(seconds * RATE)]
    raw = path.with_suffix(".raw")
    (out / np.abs(out).max() * .5 * 32767).astype("<i2").tofile(raw)
    ffmpeg("-f", "s16le", "-ar", RATE, "-ac", 2, "-i", raw, "-af", "lowpass=f=1400", path)
    raw.unlink()
