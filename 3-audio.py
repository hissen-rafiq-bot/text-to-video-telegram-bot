"""Generated background music + sound effects. No audio files, no keys: everything is synthesized."""
import wave
import numpy as np

SR = 44100
RNG = np.random.default_rng(7)

STYLES = {
    # name: (chords, seconds per chord, arpeggio on?, pulse on?, gain)
    "calm": ([(220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (261.63, 329.63, 392.00), (196.00, 246.94, 293.66)], 4.0, True, False, 1.0),
    "happy": ([(261.63, 329.63, 392.00), (196.00, 246.94, 293.66), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63)], 2.0, True, True, 0.9),
    "epic": ([(110.00, 164.81, 220.00), (87.31, 130.81, 174.61), (130.81, 196.00, 261.63), (98.00, 146.83, 196.00)], 4.0, False, True, 1.1),
    "dreamy": ([(174.61, 220.00, 329.63), (196.00, 261.63, 329.63), (220.00, 277.18, 329.63), (164.81, 207.65, 311.13)], 5.0, True, False, 0.9),
}


def _t(d):
    return np.arange(int(SR * d)) / SR


def _pad(freqs, dur, tri=False):
    t = _t(dur)
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.7, 0.0, 0.7):
            ph = 2 * np.pi * (f + det) * t
            s += (np.arcsin(np.sin(ph)) * 0.64 if tri else np.sin(ph)) + 0.3 * np.sin(2 * ph)
    env = np.minimum(1, np.minimum(t / 1.2, (dur - t) / 1.2))
    return s * env * 0.05


def music(total_s, style="calm"):
    chords, step, arp, pulse, gain = STYLES.get(style, STYLES["calm"])
    n = int(SR * (total_s + 1))
    out = np.zeros(n)
    i, pos = 0, 0.0
    while pos < total_s + 1:
        ch = chords[i % len(chords)]
        seg = _pad(ch, step + 1.2, tri=(style == "epic"))
        a = int(pos * SR)
        b = min(n, a + len(seg))
        out[a:b] += seg[: b - a]
        if arp:
            for k, f in enumerate(ch * 2):
                tt = _t(0.9)
                pl = np.sin(2 * np.pi * f * 2 * tt) * np.exp(-4 * tt) * 0.035
                s0 = a + int(k * step / 6 * SR)
                e0 = min(n, s0 + len(pl))
                if s0 < n:
                    out[s0:e0] += pl[: e0 - s0]
        if pulse:  # soft kick-like pulse on every beat
            beat = 0.5 if style == "happy" else 1.0
            x = 0.0
            while x < step:
                tt = _t(0.25)
                fr = 90 * np.exp(-12 * tt) + 45
                k_ = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-9 * tt) * 0.12
                s0 = a + int(x * SR)
                e0 = min(n, s0 + len(k_))
                if s0 < n:
                    out[s0:e0] += k_[: e0 - s0]
                x += beat
        pos += step
        i += 1
    return out[: int(SR * total_s)] * gain


# ---------- sound effects ----------
def _noise(d):
    return RNG.standard_normal(int(SR * d))


def _lp(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


def whoosh(dur=0.5):
    t = _t(dur)
    return _lp(_noise(dur), 40) * np.sin(np.pi * t / dur) ** 2 * 0.3


def swoosh_up(dur=0.45):
    t = _t(dur)
    x = _noise(dur)
    sweep = np.sin(2 * np.pi * np.cumsum(300 + 2500 * (t / dur) ** 2) / SR)
    return (_lp(x, 15) * 0.5 + sweep * 0.25) * np.sin(np.pi * t / dur) ** 1.5 * 0.35


def pop(dur=0.18):
    t = _t(dur)
    f = 600 * np.exp(-18 * t) + 180
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-22 * t) * 0.5


def click(dur=0.06):
    t = _t(dur)
    return _noise(dur) * np.exp(-90 * t) * 0.12


def ding(f=1320.0, dur=1.0):
    t = _t(dur)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t)) * np.exp(-5 * t) * 0.14


def sparkle(dur=0.9):
    out = np.zeros(int(SR * dur))
    for k, f in enumerate([1568, 1976, 2349, 2637, 3136]):
        tt = _t(0.4)
        s = np.sin(2 * np.pi * f * tt) * np.exp(-9 * tt) * 0.09
        a = int(k * 0.07 * SR)
        out[a:a + len(s)] += s[: len(out) - a]
    return out


def impact(dur=0.8):
    t = _t(dur)
    f = 120 * np.exp(-6 * t) + 40
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-5 * t)
    return (body * 0.5 + _lp(_noise(dur), 30) * np.exp(-14 * t) * 0.4) * 0.5


def riser(dur=0.9):
    t = _t(dur)
    x = _lp(_noise(dur), 6) * (t / dur) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / dur)) / SR) * (t / dur) ** 2
    return (x * 0.25 + tone * 0.12)


def typewriter(dur=0.5):
    out = np.zeros(int(SR * dur))
    for k in range(6):
        c = click() * (0.6 + 0.4 * RNG.random())
        a = int(k * 0.08 * SR)
        out[a:a + len(c)] += c[: len(out) - a]
    return out


SFX_SETS = {
    "mix": [whoosh, pop, swoosh_up, sparkle, click, impact, riser, typewriter, ding],
    "soft": [whoosh, swoosh_up, sparkle, pop],
    "punchy": [impact, riser, pop, click, swoosh_up],
}


def build_bed(path, slide_starts, total_s, music_style="calm", sfx="mix"):
    """slide_starts: start time (s) of each slide. Writes a 16-bit mono wav.
    music_style: calm/happy/epic/dreamy/none. sfx: mix/soft/punchy/none."""
    bed = music(total_s, music_style) if music_style != "none" else np.zeros(int(SR * total_s))

    def put(x, at):
        a = int(at * SR)
        if 0 <= a < len(bed):
            b = min(len(bed), a + len(x))
            bed[a:b] += x[: b - a]

    if sfx != "none":
        fx = SFX_SETS.get(sfx, SFX_SETS["mix"])
        put(ding(880), 0.05)
        for i, st in enumerate(slide_starts[1:]):
            put(fx[i % len(fx)](), max(0, st - 0.12))
        put(ding(660), max(0, total_s - 1.2))
    bed = np.clip(bed, -1, 1)
    data = (bed * 32767 * 0.9).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(data.tobytes())
