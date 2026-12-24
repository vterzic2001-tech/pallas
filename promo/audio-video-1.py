# -*- coding: utf-8 -*-
"""Sintetizira audio za PALLAS TikTok video #1 (glazba 100 BPM + SFX), sinkronizirano s timelineom."""
import math, random, wave, array, os, sys

SR = 44100
DUR = 26.2
N = int(SR * DUR)
L = array.array('f', [0.0]) * N
R = array.array('f', [0.0]) * N
rnd = random.Random(42)

T0 = 0.42             # stvarni pomak timelinea u snimljenom videu (izmjereno po frameovima: countdown zavrsava ~15.0 s)
Q_APPEAR = T0 + 2.7
OPTS_APPEAR = T0 + 3.3
COUNT_START = T0 + 4.6
REVEAL = T0 + 14.6
RULE = T0 + 17.2
END = T0 + 21.2


def mix(start, samples, gain=1.0, pan=0.0):
    """pan -1..1"""
    i0 = int(start * SR)
    gl = gain * (1.0 - max(0.0, pan))
    gr = gain * (1.0 + min(0.0, pan))
    for i, s in enumerate(samples):
        j = i0 + i
        if 0 <= j < N:
            L[j] += s * gl
            R[j] += s * gr


def env_ad(n, attack, decay):
    """attack/decay in samples -> list envelope 0..1"""
    out = [0.0] * n
    a = max(1, int(attack)); d = max(1, int(decay))
    for i in range(n):
        if i < a:
            out[i] = i / a
        else:
            out[i] = math.exp(-(i - a) / (d / 3.0))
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
    a = int(0.35 * SR)
    rel = int(0.5 * SR)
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


# ---------------- MUSIC ----------------
BPM = 100.0
BEAT = 60.0 / BPM          # 0.6 s
BAR = BEAT * 4             # 2.4 s
# chords: Am, F, C, G  (frekvencije u Hz)
CHORDS = [
    ([110.00, 130.81, 164.81, 220.00], 55.00),   # Am
    ([87.31, 110.00, 130.81, 174.61], 43.65),    # F
    ([130.81, 164.81, 196.00, 261.63], 65.41),   # C
    ([98.00, 123.47, 146.83, 196.00], 49.00),    # G
]

n_bars = int(math.ceil(DUR / BAR)) + 1
for b in range(n_bars):
    bar_start = b * BAR
    freqs, bass_f = CHORDS[b % 4]
    # pad (cijeli bar, tih)
    mix(bar_start, pad_chord(freqs, BAR + 0.3), gain=0.028, pan=0.0)
    # bass: beats 0 and 2.5 (pluck)
    for off, g in ((0.0, 0.11), (2.5 * BEAT, 0.09)):
        t = bar_start + off
        if t > 0.2:
            mix(t, sine(bass_f, 0.42, attack=0.004, decay=0.35, harm=((2, 0.25),)), gain=g, pan=0.0)
    # kick + hat + clap od pojave pitanja
    if bar_start + BAR > Q_APPEAR:
        for k in range(4):
            t = bar_start + k * BEAT
            if t >= Q_APPEAR - 0.05:
                mix(t, kick(), gain=0.17, pan=0.0)
            # hat na svaku osminu
            for h in range(2):
                th = t + h * BEAT / 2
                if th >= Q_APPEAR - 0.05:
                    mix(th, noise_burst(0.045, decay=0.03), gain=0.022 if h == 0 else 0.035, pan=0.25)
            # clap na 2. i 4. dobu
            if k in (1, 3) and t >= Q_APPEAR:
                mix(t, noise_burst(0.14, decay=0.09), gain=0.045, pan=-0.2)

# arpeggio na reveal i end
def arp(start, notes, step=0.09, gain=0.10, dur=0.5):
    for i, f in enumerate(notes):
        mix(start + i * step, sine(f, dur, attack=0.003, decay=dur * 0.7, harm=((2, 0.18),)), gain=gain, pan=(-0.25 if i % 2 else 0.25))

arp(REVEAL + 0.06, [523.25, 659.25, 783.99, 1046.50], step=0.085, gain=0.085, dur=0.55)
arp(END + 0.08, [523.25, 659.25, 783.99, 1046.50, 1318.51], step=0.085, gain=0.08, dur=0.9)

# ---------------- SFX ----------------
# intro whoosh
mix(0.0, noise_burst(0.45, decay=0.32, attack=0.22), gain=0.05, pan=0.0)
# pop za pitanje i opcije
mix(Q_APPEAR, sine(520, 0.09, attack=0.002, decay=0.06), gain=0.13, pan=0.0)
mix(OPTS_APPEAR, sine(660, 0.09, attack=0.002, decay=0.06), gain=0.10, pan=0.0)
# tick svake sekunde odbrojavanja (zadnje 3 glasnije i vise)
for k in range(10):
    f = 1450 if k < 7 else 1800
    g = 0.075 if k < 7 else 0.13
    mix(COUNT_START + k, sine(f, 0.05, attack=0.001, decay=0.035), gain=g, pan=0.0)
# ding na otkrivanju
mix(REVEAL + 0.05, sine(1318.51, 0.75, attack=0.002, decay=0.55, harm=((2, 0.2), (3, 0.08))), gain=0.15, pan=0.0)
mix(REVEAL + 0.05, sine(1975.53, 0.6, attack=0.002, decay=0.45), gain=0.08, pan=0.0)
# blagi whoosh na kartici pravila
mix(RULE, noise_burst(0.3, decay=0.22, attack=0.16), gain=0.04, pan=0.0)
# zavrsni chime
mix(END + 0.05, sine(1046.50, 1.1, attack=0.003, decay=0.85, harm=((2, 0.15),)), gain=0.12, pan=0.0)

# ---------------- MASTER ----------------
# fade out na kraju
fade_n = int(0.8 * SR)
for i in range(fade_n):
    j = N - 1 - i
    g = i / fade_n
    L[j] *= g
    R[j] *= g
# fade in 10 ms
fi = int(0.01 * SR)
for i in range(fi):
    g = i / fi
    L[i] *= g
    R[i] *= g

peak = max(max(abs(x) for x in L), max(abs(x) for x in R), 1e-9)
norm = 0.86 / peak
out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio1.wav")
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
