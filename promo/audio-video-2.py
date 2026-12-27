# -*- coding: utf-8 -*-
"""Audio za PALLAS TikTok video #2: glazba 100 BPM + SFX + TTS glas, timeline od t=0 (trimano na startVideo)."""
import math, random, wave, array, os

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
DUR = 14.5
N = int(SR * DUR)
L = array.array('f', [0.0]) * N
R = array.array('f', [0.0]) * N
rnd = random.Random(43)

COUNT_START = 0.0
COUNT_DUR = 7.0
REVEAL = 7.0
RULE = 8.6
END = 11.2


def mix(start, samples, gain=1.0, pan=0.0):
    i0 = int(start * SR)
    gl = gain * (1.0 - max(0.0, pan))
    gr = gain * (1.0 + min(0.0, pan))
    for i, s in enumerate(samples):
        j = i0 + i
        if 0 <= j < N:
            L[j] += s * gl
            R[j] += s * gr


def env_ad(n, attack, decay):
    out = [0.0] * n
    a = max(1, int(attack)); d = max(1, int(decay))
    for i in range(n):
        out[i] = i / a if i < a else math.exp(-(i - a) / (d / 3.0))
    return out


def sine(freq, dur, attack=0.005, decay=None, harm=()):
    n = int(dur * SR)
    if decay is None:
        decay = dur
    e = env_ad(n, attack * SR, decay * SR)
    w = 2 * math.pi * freq / SR
    out = [0.0] * n
    for i in range(n):
        v = math.sin(w * i)
        for k, amp in harm:
            v += amp * math.sin(w * k * i)
        out[i] = v * e[i]
    return out


def noise_burst(dur, decay=None, attack=0.002):
    n = int(dur * SR)
    if decay is None:
        decay = dur
    e = env_ad(n, attack * SR, decay * SR)
    return [(rnd.random() * 2 - 1) * e[i] for i in range(n)]


def kick(dur=0.22):
    n = int(dur * SR)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 45 + 110 * math.exp(-t * 28)
        ph += 2 * math.pi * f / SR
        out[i] = math.sin(ph) * math.exp(-t * 16)
    return out


def pad_chord(freqs, dur):
    n = int(dur * SR)
    out = [0.0] * n
    a = int(0.3 * SR)
    rel = int(0.4 * SR)
    for f in freqs:
        w = 2 * math.pi * f / SR
        w2 = 2 * math.pi * f * 1.005 / SR
        for i in range(n):
            env = 1.0
            if i < a:
                env = i / a
            elif i > n - rel:
                env = max(0.0, (n - i) / rel)
            out[i] += (math.sin(w * i) + 0.6 * math.sin(w2 * i)) * env
    return out


def read_wav_mono(path):
    w = wave.open(path, "rb")
    ch = w.getnchannels(); sw = w.getsampwidth(); sr = w.getframerate()
    raw = w.readframes(w.getnframes())
    w.close()
    assert sw == 2, "expect 16-bit"
    n = len(raw) // 2
    a = array.array('h')
    a.frombytes(raw)
    if ch == 2:
        a = array.array('h', [(a[i] + a[i + 1]) // 2 for i in range(0, len(a) - 1, 2)])
    # trim silence at start/end
    thr = 400
    s = 0
    while s < len(a) and abs(a[s]) < thr:
        s += 1
    e = len(a) - 1
    while e > s and abs(a[e]) < thr:
        e -= 1
    a = a[max(0, s - 400):min(len(a), e + 1600)]
    if sr != SR:
        ratio = SR / sr
        out = [0.0] * int(len(a) * ratio)
        for i in range(len(out)):
            j = i / ratio
            j0 = int(j)
            if j0 + 1 < len(a):
                fr = j - j0
                out[i] = (a[j0] * (1 - fr) + a[j0 + 1] * fr) / 32768.0
        return out
    return [x / 32768.0 for x in a]


# ---------------- MUSIC ----------------
BPM = 100.0
BEAT = 60.0 / BPM
BAR = BEAT * 4
CHORDS = [
    ([110.00, 130.81, 164.81, 220.00], 55.00),
    ([87.31, 110.00, 130.81, 174.61], 43.65),
    ([130.81, 164.81, 196.00, 261.63], 65.41),
    ([98.00, 123.47, 146.83, 196.00], 49.00),
]
n_bars = int(math.ceil(DUR / BAR)) + 1
for b in range(n_bars):
    bar_start = b * BAR
    freqs, bass_f = CHORDS[b % 4]
    mix(bar_start, pad_chord(freqs, BAR + 0.3), gain=0.022)
    for off, g in ((0.0, 0.10), (2.5 * BEAT, 0.085)):
        t = bar_start + off
        if t > 0.001:
            mix(t, sine(bass_f, 0.40, attack=0.004, decay=0.33, harm=((2, 0.25),)), gain=g)
    for k in range(4):
        t = bar_start + k * BEAT
        if t >= 0:
            mix(t, kick(), gain=0.15)
        for h in range(2):
            th = t + h * BEAT / 2
            if th >= 0:
                mix(th, noise_burst(0.045, decay=0.03), gain=0.020 if h == 0 else 0.032, pan=0.25)
        if k in (1, 3):
            mix(t, noise_burst(0.14, decay=0.09), gain=0.04, pan=-0.2)


def arp(start, notes, step=0.09, gain=0.10, dur=0.5):
    for i, f in enumerate(notes):
        mix(start + i * step, sine(f, dur, attack=0.003, decay=dur * 0.7, harm=((2, 0.18),)), gain=gain, pan=(-0.25 if i % 2 else 0.25))


arp(REVEAL + 0.06, [523.25, 659.25, 783.99, 1046.50], step=0.085, gain=0.085, dur=0.55)
arp(END + 0.08, [523.25, 659.25, 783.99, 1046.50, 1318.51], step=0.085, gain=0.08, dur=0.9)

# ---------------- SFX ----------------
mix(0.0, noise_burst(0.40, decay=0.28, attack=0.12), gain=0.045)
mix(0.02, sine(520, 0.09, attack=0.002, decay=0.06), gain=0.12)
mix(0.10, sine(660, 0.09, attack=0.002, decay=0.06), gain=0.09)
for k in range(7):
    f = 1450 if k < 5 else 1800
    g = 0.07 if k < 5 else 0.12
    mix(COUNT_START + k, sine(f, 0.05, attack=0.001, decay=0.035), gain=g)
mix(REVEAL + 0.22, sine(1318.51, 0.75, attack=0.002, decay=0.55, harm=((2, 0.2), (3, 0.08))), gain=0.15)
mix(REVEAL + 0.22, sine(1975.53, 0.6, attack=0.002, decay=0.45), gain=0.08)
mix(RULE, noise_burst(0.3, decay=0.22, attack=0.16), gain=0.04)
mix(END + 0.05, sine(1046.50, 1.1, attack=0.003, decay=0.85, harm=((2, 0.15),)), gain=0.11)

# ---------------- VOICE (TTS) ----------------
VOICE_GAIN = 0.62
for fname, start in (("vo1r.wav", 0.06), ("vo2r.wav", 2.02), ("vo3r.wav", REVEAL + 0.10), ("vo4r.wav", END + 0.12)):
    p = os.path.join(HERE, fname)
    if os.path.exists(p):
        v = read_wav_mono(p)
        mix(start, v, gain=VOICE_GAIN)
        print("voice", fname, "at", start, "dur", round(len(v) / SR, 2))
    else:
        print("missing", p)

# ---------------- MASTER ----------------
fade_n = int(0.7 * SR)
for i in range(fade_n):
    j = N - 1 - i
    g = i / fade_n
    L[j] *= g
    R[j] *= g
fi = int(0.008 * SR)
for i in range(fi):
    g = i / fi
    L[i] *= g
    R[i] *= g

peak = max(max(abs(x) for x in L), max(abs(x) for x in R), 1e-9)
norm = 0.9 / peak
out_path = os.path.join(HERE, "audio2.wav")
w = wave.open(out_path, "wb")
w.setnchannels(2)
w.setsampwidth(2)
w.setframerate(SR)
frames = bytearray()
for i in range(N):
    l = int(max(-1.0, min(1.0, L[i] * norm)) * 32767)
    r = int(max(-1.0, min(1.0, R[i] * norm)) * 32767)
    frames += l.to_bytes(2, "little", signed=True) + r.to_bytes(2, "little", signed=True)
w.writeframes(bytes(frames))
w.close()
print("written", out_path, "peak", round(peak, 3), "dur", round(N / SR, 2))
