"""Procedural, physics-synced sound design.

Simulations emit events: {"t": seconds, "kind": str, "intensity": 0..1,
"pitch": optional Hz, "pan": -1..1}. `render_events` turns them into a
stereo 48 kHz float track: every sound is synthesised from scratch (no
samples, no copyright risk) and then mixed through a small room reverb and
a soft limiter.
"""
from __future__ import annotations

import math
import wave
from collections import defaultdict

import numpy as np
from scipy import signal

SR = 48_000
from simlab.common.music import SCALES, scale_freq  # noqa: E402,F401


# --------------------------------------------------------------------------- helpers
def _t(dur):
    return np.arange(int(dur * SR)) / SR


def _env(n, attack=0.002, decay=0.3):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t / max(decay, 1e-4))


def _noise(n, rng):
    return rng.standard_normal(n).astype(np.float64)


def _bp(x, lo, hi, order=2):
    lo = max(20.0, min(lo, SR / 2 - 200))
    hi = max(lo + 50, min(hi, SR / 2 - 100))
    sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _lp(x, fc, order=2):
    sos = signal.butter(order, min(fc, SR / 2 - 100), btype="low", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _hp(x, fc, order=2):
    sos = signal.butter(order, max(fc, 20), btype="high", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _swept_bp(x, f_start, f_end, q=2.0, segs=16):
    """Band-pass with a centre frequency that glides (overlap-add segments)."""
    n = len(x)
    out = np.zeros(n)
    seg = max(1, n // segs)
    win = np.hanning(seg * 2)
    for i in range(segs + 1):
        s0 = max(0, (i - 1) * seg)
        s1 = min(n, (i + 1) * seg)
        if s1 <= s0:
            continue
        frac = i / segs
        fc = f_start * (f_end / f_start) ** frac
        bw = fc / q
        y = _bp(x[s0:s1], fc - bw / 2, fc + bw / 2)
        off = s0 - (i - 1) * seg
        w = win[off: off + (s1 - s0)]
        out[s0:s0 + len(w)] += y[: len(w)] * w
    return out


def _modal(freqs, amps, decays, dur, rng, attack=0.001):
    t = _t(dur)
    out = np.zeros_like(t)
    for f, a, d in zip(freqs, amps, decays):
        if f >= SR / 2 - 500:
            continue
        ph = rng.uniform(0, 2 * np.pi)
        out += a * np.sin(2 * np.pi * f * t + ph) * np.exp(-t / d)
    out *= np.clip(t / attack, 0, 1)
    return out


# --------------------------------------------------------------------------- voices
def v_note(rng, pitch=440.0, intensity=1.0, timbre="mallet"):
    if timbre == "bell":
        ratios, amps, dec = [1, 2.0, 3.01, 4.17, 5.43], [1, .5, .3, .18, .1], [1.6, 1.0, .7, .45, .3]
        dur = 2.2
    elif timbre == "glass":
        ratios, amps, dec = [1, 2.76, 5.40], [1, .4, .15], [.9, .35, .2]
        dur = 1.3
    elif timbre == "soft":
        ratios, amps, dec = [1, 2, 3], [1, .18, .05], [.9, .5, .3]
        dur = 1.4
    else:  # mallet / marimba-ish
        ratios, amps, dec = [1, 3.93, 9.2], [1, .32, .08], [.55, .12, .05]
        dur = 1.0
    freqs = [pitch * r * (1 + rng.uniform(-.002, .002)) for r in ratios]
    y = _modal(freqs, amps, [d * (0.8 + 0.4 * intensity) for d in dec], dur, rng, attack=0.003)
    return y * (0.35 + 0.65 * intensity)


def v_metal(rng, pitch=None, intensity=1.0):
    f0 = pitch or rng.uniform(320, 900)
    ratios = [1, 2.32, 4.25, 6.63, 9.38, 13.1, 16.9]
    freqs = [f0 * r * rng.uniform(.985, 1.015) for r in ratios]
    amps = [1, .8, .6, .45, .3, .2, .12]
    decays = [rng.uniform(.5, 1.3) / (1 + .25 * i) for i in range(len(ratios))]
    dur = 1.6
    y = _modal(freqs, amps, decays, dur, rng)
    click = _hp(_noise(int(.015 * SR), rng), 2500) * _env(int(.015 * SR), .0005, .004)
    y[: len(click)] += click * 1.5
    return y * (0.25 + 0.75 * intensity) * 0.5


def v_glass(rng, pitch=None, intensity=1.0):
    f0 = pitch or rng.uniform(1800, 3800)
    return v_note(rng, f0, intensity, "glass") * 0.6


def v_wood(rng, pitch=None, intensity=1.0):
    f0 = pitch or rng.uniform(180, 480)
    y = _modal([f0, f0 * 2.61, f0 * 4.1], [1, .5, .25], [.06, .03, .02], .25, rng)
    n = int(.02 * SR)
    y[:n] += _bp(_noise(n, rng), 800, 4000) * _env(n, .0005, .005) * .6
    return y * (0.3 + 0.7 * intensity)


def v_thud(rng, pitch=None, intensity=1.0):
    dur = .35
    t = _t(dur)
    f = (pitch or rng.uniform(55, 85)) * (1 + 1.5 * np.exp(-t / .02))
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * _env(len(t), .001, .09)
    n = int(.04 * SR)
    y[:n] += _lp(_noise(n, rng), 900) * _env(n, .0005, .012) * .7
    return y * (0.3 + 0.7 * intensity)


def v_squish(rng, pitch=None, intensity=1.0):
    dur = rng.uniform(.18, .32) * (0.8 + 0.5 * intensity)
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = _swept_bp(_noise(n, rng), rng.uniform(250, 400), rng.uniform(900, 1500), q=1.6)
    shape = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    body *= shape
    # wet crackle: sparse lowpassed clicks
    crack = np.zeros(n)
    k = int(12 + 30 * intensity)
    idx = rng.integers(0, n, k)
    crack[idx] = rng.uniform(-1, 1, k)
    crack = _bp(crack, 600, 3500) * shape * 2.5
    # blorp: falling low sine
    f = (pitch or rng.uniform(110, 170)) * (1.4 - 0.7 * t / dur)
    blorp = np.sin(2 * np.pi * np.cumsum(f) / SR) * shape * .5
    y = body * 1.6 + crack + blorp
    return y * (0.3 + 0.7 * intensity) * .7


def v_rubber(rng, pitch=None, intensity=1.0):
    dur = .45
    t = _t(dur)
    f0 = pitch or rng.uniform(120, 220)
    f = f0 * (1 + .35 * np.exp(-t / .05)) * (1 + .03 * np.sin(2 * np.pi * 18 * t))
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), .002, .12)
    return y * (0.3 + 0.7 * intensity)


def v_pop(rng, pitch=None, intensity=1.0):
    dur = .09
    t = _t(dur)
    f = (pitch or 900) * np.exp(-t / .02) + 180
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), .0008, .025)
    y += _hp(_noise(len(t), rng), 1500) * _env(len(t), .0003, .006) * .5
    return y * (0.3 + 0.7 * intensity)


def v_bubble(rng, pitch=None, intensity=1.0):
    """Bubble-wrap pop: the film ruptures in a sharp broadband snap (1-9 kHz, ~3 ms), often with a
    second smaller tear click a millisecond or two later, a short puff of escaping air and a very
    faint low thump from the sheet. No tonal 'bloop' (that is a different, liquid kind of pop)."""
    dur = .06
    n = int(dur * SR)
    out = np.zeros(n)
    snap = _bp(_noise(n, rng), 1200, min(9000, SR / 2 - 100)) * _env(n, .00008, rng.uniform(.0018, .0032))
    out += snap * 1.6
    if rng.random() < .7:                                  # tear click
        d = int(rng.uniform(.0008, .0028) * SR)
        c2 = _bp(_noise(n - d, rng), 2000, min(9000, SR / 2 - 100)) * _env(n - d, .00005, .0012)
        out[d:] += c2 * rng.uniform(.4, .8)
    puff = _bp(_noise(n, rng), 300, 1400) * _env(n, .0004, .012)
    out += puff * .35
    t = np.arange(n) / SR
    out += np.sin(2 * np.pi * rng.uniform(170, 260) * t) * _env(n, .0004, .007) * .18
    return out * (0.35 + 0.65 * intensity)


def v_shatter(rng, pitch=None, intensity=1.0):
    dur = .7
    out = np.zeros(int(dur * SR))
    for _ in range(int(10 + 20 * intensity)):
        g = v_glass(rng, rng.uniform(2500, 7000), rng.uniform(.2, .7))[: int(.35 * SR)]
        g = g * np.exp(-np.arange(len(g)) / SR / .06)
        s = int(rng.exponential(.08) * SR)
        if s + len(g) < len(out):
            out[s: s + len(g)] += g
    n = int(.05 * SR)
    out[:n] += _hp(_noise(n, rng), 1200) * _env(n, .0005, .015)
    return out * (0.3 + 0.7 * intensity) * .6


def v_crack(rng, pitch=None, intensity=1.0):
    y = np.zeros(int(.5 * SR))
    n = int(.03 * SR)
    y[:n] += _bp(_noise(n, rng), 400, 6000) * _env(n, .0003, .007) * 1.4
    th = v_thud(rng, rng.uniform(60, 100), intensity)
    y[: len(th)] += th * .7
    return y * (0.3 + 0.7 * intensity)


def v_slice(rng, pitch=None, intensity=1.0):
    dur = .35
    n = int(dur * SR)
    t = np.arange(n) / SR
    sw = _swept_bp(_noise(n, rng), 2500, 9000, q=3) * np.exp(-t / .07) * np.clip(t / .004, 0, 1)
    ring = np.sin(2 * np.pi * (pitch or rng.uniform(2600, 4200)) * t) * np.exp(-t / .12) * .25
    return (sw * 1.5 + ring) * (0.3 + 0.7 * intensity)


def v_whoosh(rng, pitch=None, intensity=1.0):
    dur = .6
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = _swept_bp(_noise(n, rng), 300, 2400, q=1.2) * np.sin(np.pi * t / dur) ** 2
    return y * (0.3 + 0.7 * intensity) * 1.4


def v_tick(rng, pitch=None, intensity=1.0):
    n = int(.03 * SR)
    y = _modal([pitch or 2200], [1], [.01], .03, rng) + _hp(_noise(n, rng), 3000) * _env(n, .0002, .003) * .4
    return y * (0.3 + 0.7 * intensity) * .6


def v_splash(rng, pitch=None, intensity=1.0):
    """Liquid impact: a filtered noise body plus a cloud of rising bubble chirps."""
    dur = 0.55 + 0.4 * intensity
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = _lp(_noise(n, rng), 1800 + 2500 * intensity) * np.exp(-t / (0.07 + 0.1 * intensity))
    out = body * 0.9
    for _ in range(int(8 + 30 * intensity)):
        t0 = rng.exponential(0.12)
        d = rng.uniform(0.015, 0.05)
        m = int(d * SR)
        s0 = int(t0 * SR)
        if s0 + m >= n:
            continue
        tt = np.arange(m) / SR
        f0 = rng.uniform(500, 1600)
        f = f0 * (1 + 2.5 * tt / d)            # bubbles chirp upwards
        out[s0:s0 + m] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d) * rng.uniform(0.15, 0.4)
    return out * (0.3 + 0.7 * intensity)


def v_pour(rng, pitch=None, intensity=1.0):
    """A second of steady pouring: band-limited rumble with fine bubble texture."""
    n = int(1.1 * SR)
    t = np.arange(n) / SR
    y = _bp(_noise(n, rng), 300, 2200) * (0.6 + 0.4 * np.sin(2 * np.pi * 3.1 * t + rng.uniform(0, 6)))
    y *= np.clip(t / 0.05, 0, 1) * np.clip((1.1 - t) / 0.1, 0, 1)
    return y * (0.3 + 0.7 * intensity)


def v_zap(rng, pitch=None, intensity=1.0):
    """Electric arc / Thunderbolt crackle: buzz + rapid snapping sparks."""
    dur = 0.55 + 0.35 * intensity
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or rng.uniform(110, 180)
    buzz = np.tanh(3.5 * np.sin(2 * np.pi * f0 * t + 4.0 * np.sin(2 * np.pi * 38 * t)))
    crackle = _bp(_noise(n, rng), 1800, 9500)
    gate = (rng.random(n) > 0.985).astype(np.float64)
    sparks = np.convolve(gate, np.exp(-np.arange(int(0.012 * SR)) / (0.002 * SR)), mode="same")
    env = np.clip(t / 0.008, 0, 1) * np.exp(-t / (0.22 + 0.2 * intensity))
    y = (0.38 * _bp(buzz, 140, 3200) + 0.9 * crackle * (0.25 + 1.8 * sparks)) * env
    return y * (0.4 + 0.6 * intensity)


def v_flame(rng, pitch=None, intensity=1.0):
    """Flamethrower / magma roar: sweeping resonant noise with crackle."""
    dur = 0.85 + 0.35 * intensity
    n = int(dur * SR)
    t = np.arange(n) / SR
    roar = _swept_bp(_noise(n, rng), 260, 1100, q=1.4, segs=12)
    sub = _lp(_noise(n, rng), 220) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * t))
    env = np.clip(t / 0.06, 0, 1) * np.clip((dur - t) / 0.25, 0, 1)
    y = (roar * 0.9 + sub * 0.7) * env
    return y * (0.4 + 0.6 * intensity)


def v_psychic(rng, pitch=None, intensity=1.0):
    """Telekinetic barrier / Psychic pulse: shimmering detuned harmonics + sub hum."""
    dur = 0.9 + 0.3 * intensity
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or 220.0
    vib = 1.0 + 0.025 * np.sin(2 * np.pi * 7.5 * t)
    ph = np.cumsum(2 * np.pi * f0 * vib / SR)
    y = 0.5 * np.sin(ph) + 0.35 * np.sin(ph * 1.502) + 0.28 * np.sin(ph * 2.005) + 0.2 * np.sin(ph * 3.01)
    y += 0.3 * np.sin(2 * np.pi * (f0 * 0.5) * t)
    env = np.clip(t / 0.08, 0, 1) * np.clip((dur - t) / 0.28, 0, 1)
    return y * env * (0.4 + 0.6 * intensity)


def v_freeze(rng, pitch=None, intensity=1.0):
    """Ice crystallisation: high crystalline shimmer cascade + crisp frost crack."""
    dur = 0.8
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    f0 = pitch or 1800.0
    for k in range(10):
        s0 = int(k * 0.045 * SR)
        m = min(n - s0, int(0.32 * SR))
        if m <= 0:
            continue
        tt = np.arange(m) / SR
        fk = f0 * (1.0 + 0.14 * k) * rng.uniform(0.98, 1.02)
        y[s0:s0 + m] += (np.sin(2 * np.pi * fk * tt) + 0.4 * np.sin(2 * np.pi * fk * 2.71 * tt)) * np.exp(-tt / 0.09)
    frost = _hp(_noise(n, rng), 4500) * np.exp(-t / 0.18) * 0.35
    return (y * 0.45 + frost) * (0.35 + 0.65 * intensity)


def v_boom(rng, pitch=None, intensity=1.0):
    """Heavy explosion / hydraulic overload impact: sub drop + transient punch."""
    dur = 0.95
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or 115.0
    freq = f0 * np.exp(-t / 0.14) + 28.0
    sub = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / 0.28)
    blast = _lp(_noise(n, rng), 1400) * np.exp(-t / 0.16)
    snap = _bp(_noise(int(0.03 * SR), rng), 800, 4500) * _env(int(0.03 * SR), 0.001, 0.01)
    y = np.tanh((sub * 1.4 + blast * 0.9) * 1.6)
    y[:len(snap)] += snap * 0.9
    return y * (0.45 + 0.55 * intensity)


def v_teleport(rng, pitch=None, intensity=1.0):
    """Fast psychic/ghost warp blink: sweeping sine chirp + airy shimmer."""
    dur = 0.38
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or 340.0
    f = f0 * (1.0 + 4.5 * (t / dur) ** 1.6)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / dur)
    y += 0.35 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR) * np.sin(np.pi * t / dur)
    return y * (0.4 + 0.6 * intensity)


def v_hydraulic(rng, pitch=None, intensity=1.0):
    """Industrial hydraulic press descent servo hum + subtle pneumatic hiss."""
    dur = 0.95
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or 68.0
    hum = 0.55 * np.sin(2 * np.pi * f0 * t) + 0.3 * np.sin(2 * np.pi * f0 * 2.0 * t) + 0.15 * np.sin(2 * np.pi * f0 * 3.0 * t)
    hiss = _bp(_noise(n, rng), 1200, 4200) * 0.22
    env = np.clip(t / 0.08, 0, 1) * np.clip((dur - t) / 0.14, 0, 1)
    return (hum + hiss) * env * (0.3 + 0.7 * intensity)


def v_crunch(rng, pitch=None, intensity=1.0):
    """Satisfying layered mechanical crunch / crush (rollers, wood, brittle stone)."""
    dur = 0.42
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = _bp(_noise(n, rng), 350, 3800) * np.exp(-t / 0.09)
    for _ in range(int(6 + 10 * intensity)):
        s0 = int(rng.uniform(0, 0.22) * SR)
        m = min(n - s0, int(0.025 * SR))
        if m > 4:
            y[s0:s0 + m] += _bp(_noise(m, rng), 900, 6000) * _env(m, 0.0005, 0.006) * 1.4
    return y * (0.35 + 0.65 * intensity)


def v_heavy_whoosh(rng, pitch=None, intensity=1.0):
    """Descending heavy air-rush right before a massive weight slams down."""
    dur = 0.42
    n = int(dur * SR)
    t = np.arange(n) / SR
    f_hi = 1400 + 800 * intensity
    y = _swept_bp(_noise(n, rng), f_hi, 180.0, q=1.4)
    env = (t / dur) ** 1.8 * np.clip((dur - t) / 0.04, 0, 1)
    y = y * env * 1.6
    # Subtle low pressure rumble under the wind rush
    y += _lp(_noise(n, rng), 260) * env * 0.7
    return y * (0.35 + 0.65 * intensity)


def v_sub_boom(rng, pitch=None, intensity=1.0):
    """Deep cinematic sub-bass impact drop (32-80 Hz) + concrete transient punch + rumble tail."""
    dur = 1.15
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or (42.0 if intensity > 0.75 else 56.0)
    f = f0 * (1.0 + 3.2 * np.exp(-t / 0.022)) * np.exp(-t * 0.35)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.001, 0.38)
    # Tight punch transient + stone impact noise
    punch = _lp(_noise(n, rng), 1100) * _env(n, 0.0004, 0.025) * 1.4
    rumble = _bp(_noise(n, rng), 45, 240) * _env(n, 0.004, 0.42) * 0.85
    y = sub * 1.45 + punch + rumble
    y = np.tanh(y * 1.25)
    return y * (0.35 + 0.65 * intensity)


def v_glass_stress(rng, pitch=None, intensity=1.0):
    """High-tension tempered-glass creak & hairline fracture ticks under heavy load."""
    dur = 0.45
    n = int(dur * SR)
    out = np.zeros(n)
    k = int(6 + 10 * intensity)
    for i in range(k):
        s0 = int((i / k) * 0.30 * SR + rng.uniform(0, 0.03) * SR)
        m = min(n - s0, int(0.06 * SR))
        if m > 16:
            f = rng.uniform(2800, 6800)
            tt = np.arange(m) / SR
            tick = np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.012) * 0.55
            tick += _hp(_noise(m, rng), 3200) * _env(m, 0.0002, 0.004) * 1.2
            out[s0:s0 + m] += tick * rng.uniform(0.5, 1.0)
    return out * (0.35 + 0.65 * intensity)


def v_glass_crash(rng, pitch=None, intensity=1.0):
    """Full cinematic tempered-glass shatter: sharp initial snap + 38 sparkling raining shards + low body."""
    dur = 1.25
    n = int(dur * SR)
    out = np.zeros(n)
    # Initial sharp snap + low thump body
    n0 = int(0.08 * SR)
    out[:n0] += _bp(_noise(n0, rng), 900, 9500) * _env(n0, 0.0003, 0.018) * 1.7
    th = v_thud(rng, rng.uniform(65, 95), intensity * 0.85)
    out[: len(th)] += th * 0.8
    # Dense cascading high-frequency crystalline shards raining onto concrete
    n_shards = int(20 + 26 * intensity)
    for i in range(n_shards):
        t0 = rng.exponential(0.18) if i > 6 else rng.uniform(0.0, 0.04)
        s0 = int(t0 * SR)
        if s0 >= n - 200:
            continue
        f0 = rng.uniform(2400, 7800)
        d = rng.uniform(0.04, 0.22)
        m = min(n - s0, int(d * SR))
        tt = np.arange(m) / SR
        g = (np.sin(2 * np.pi * f0 * tt) + 0.45 * np.sin(2 * np.pi * f0 * 1.63 * tt)) * np.exp(-tt / (d * 0.35))
        out[s0:s0 + m] += g * rng.uniform(0.12, 0.38)
    return out * (0.35 + 0.65 * intensity)


def v_wood_crash(rng, pitch=None, intensity=1.0):
    """Splintering oak timber crack + cascading hollow wooden plank clatter."""
    dur = 0.95
    n = int(dur * SR)
    out = np.zeros(n)
    # Initial structural snap + deep woody thud
    n0 = int(0.07 * SR)
    out[:n0] += _bp(_noise(n0, rng), 350, 4200) * _env(n0, 0.0004, 0.016) * 1.6
    th = v_thud(rng, rng.uniform(75, 115), intensity * 0.9)
    out[: len(th)] += th * 0.95
    # Clattering planks
    for i in range(int(8 + 14 * intensity)):
        s0 = int(rng.exponential(0.16) * SR)
        w = v_wood(rng, rng.uniform(190, 620), rng.uniform(0.35, 0.9))
        end = min(n, s0 + len(w))
        if end > s0:
            out[s0:end] += w[: end - s0] * 0.42
    return out * (0.35 + 0.65 * intensity)


def v_metal_clang(rng, pitch=None, intensity=1.0):
    """Heavy industrial steel-on-steel anvil impact + ringing overtones."""
    f0 = pitch or rng.uniform(210, 420)
    m = v_metal(rng, pitch=f0, intensity=intensity)
    th = v_thud(rng, pitch=f0 * 0.28, intensity=intensity)
    n = max(len(m), len(th))
    out = np.zeros(n)
    out[: len(m)] += m * 1.25
    out[: len(th)] += th * 0.95
    return out * (0.35 + 0.65 * intensity)


def v_spring_boing(rng, pitch=None, intensity=1.0):
    """Heavy steel coil spring compression + elastic rebound twang with metallic harmonics."""
    dur = 0.85
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = pitch or rng.uniform(115, 165)
    # Rising tension release + damped spring oscillation FM wobble
    wobble = 1.0 + 0.24 * np.exp(-t / 0.18) * np.sin(2 * np.pi * (9.5 + 3.5 * intensity) * t)
    glide = 0.72 + 0.34 * (1.0 - np.exp(-t / 0.09))
    freq = f0 * glide * wobble
    ph = 2 * np.pi * np.cumsum(freq) / SR
    # Steel coil metallic overtones (inharmonic helical modes)
    coil = (
        1.00 * np.sin(ph) * np.exp(-t / 0.34)
        + 0.62 * np.sin(ph * 2.18) * np.exp(-t / 0.24)
        + 0.38 * np.sin(ph * 3.71) * np.exp(-t / 0.17)
        + 0.22 * np.sin(ph * 5.83) * np.exp(-t / 0.11)
    )
    # Crisp initial steel-plate contact click + low punch
    n0 = int(0.03 * SR)
    click = _bp(_noise(n0, rng), 1100, 6200) * _env(n0, 0.0004, 0.008) * 0.95
    y = coil * np.clip(t / 0.003, 0, 1)
    y[:n0] += click
    y = np.tanh(y * 1.15)
    return y * (0.35 + 0.65 * intensity)


VOICES = {
    "note": v_note, "metal": v_metal, "glass": v_glass, "wood": v_wood, "thud": v_thud,
    "squish": v_squish, "rubber": v_rubber, "pop": v_pop, "bubble": v_bubble, "shatter": v_shatter,
    "crack": v_crack, "slice": v_slice, "whoosh": v_whoosh, "tick": v_tick, "splash": v_splash, "pour": v_pour,
    "zap": v_zap, "flame": v_flame, "psychic": v_psychic, "freeze": v_freeze, "boom": v_boom,
    "teleport": v_teleport, "hydraulic": v_hydraulic, "crunch": v_crunch,
    "heavy_whoosh": v_heavy_whoosh, "sub_boom": v_sub_boom, "glass_stress": v_glass_stress,
    "glass_crash": v_glass_crash, "wood_crash": v_wood_crash, "metal_clang": v_metal_clang,
    "spring_boing": v_spring_boing,
}


LOUD = {"note": .8, "tick": .35, "wood": .45, "pop": .7, "bubble": .75, "shatter": .65, "whoosh": .45, "glass": .5,
        "metal": .6, "thud": .65, "squish": .8, "rubber": .7, "slice": .7, "crack": .65,
        "splash": .8, "pour": .45, "zap": .75, "flame": .7, "psychic": .7, "freeze": .75,
        "boom": .92, "teleport": .75, "hydraulic": .45, "crunch": .75,
        "heavy_whoosh": .55, "sub_boom": .98, "glass_stress": .65, "glass_crash": .92,
        "wood_crash": .85, "metal_clang": .85, "spring_boing": .82}


# --------------------------------------------------------------------------- beds
def drone(duration, rng, root=110.0, scale="pentatonic", level=0.08):
    t = _t(duration)
    out = np.zeros((len(t), 2))
    chord = [0, 2, 4, 7] if scale != "minor_pent" else [0, 1, 3, 5]
    for i, st in enumerate(chord):
        f = scale_freq(st, root, scale)
        for ch, det in enumerate((-0.15, 0.15)):
            lfo = 0.6 + 0.4 * np.sin(2 * np.pi * rng.uniform(.03, .09) * t + rng.uniform(0, 6))
            out[:, ch] += np.sin(2 * np.pi * (f + det) * t + rng.uniform(0, 6)) * lfo / (1 + i * .6)
    out = _lp(out.T, 900).T
    fade = np.clip(t / 2.5, 0, 1) * np.clip((duration - t) / 1.5, 0, 1)
    out *= fade[:, None]
    return out / (np.abs(out).max() + 1e-9) * level


def _reverb_ir(rng, seconds=1.6, decay=0.45):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    for ch in range(2):
        ir[:, ch] = rng.standard_normal(n) * np.exp(-t / decay)
        ir[:, ch] = _lp(ir[:, ch], 5000)
    ir[: int(.012 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True)) + 1e-9
    return ir


# --------------------------------------------------------------------------- mixer
def render_events(events, duration, seed=0, bed=None, max_per_window=4, window=0.02,
                  reverb_mix=0.18, target_rms=0.11):
    """Return float32 array (N, 2). `bed` = dict(root, scale, level) for a drone."""
    rng = np.random.default_rng(seed)
    n_total = int(duration * SR) + SR
    mix = np.zeros((n_total, 2))

    # voice limiting: at most `max_per_window` events per kind per window,
    # louder ones win; dropped energy is folded into gain of the kept ones.
    buckets = defaultdict(list)
    for e in events:
        if 0 <= e["t"] < duration:
            buckets[(e["kind"], int(e["t"] / window))].append(e)
    kept = []
    for (_, _), evs in buckets.items():
        evs.sort(key=lambda e: -e.get("intensity", 1))
        k = evs[:max_per_window]
        boost = min(1.6, math.sqrt(len(evs) / len(k)))
        for e in k:
            e = dict(e)
            e["gain"] = e.get("gain", 1.0) * boost
            kept.append(e)

    cache = {}
    for e in kept:
        kind = e["kind"]
        inten = float(np.clip(e.get("intensity", 1.0), 0, 1))
        pitch = e.get("pitch")
        timbre = e.get("timbre", "mallet")
        key = (kind, round(pitch or 0, 1), timbre, round(inten, 1), int(rng.integers(0, 3)))
        if key not in cache:
            fn = VOICES[kind]
            if kind == "note":
                y0 = fn(rng, pitch=pitch or 440, intensity=inten, timbre=timbre)
            else:
                y0 = fn(rng, pitch=pitch, intensity=inten)
            cache[key] = y0 / (np.abs(y0).max() + 1e-9) * (0.3 + 0.7 * inten)
        y = cache[key] * e.get("gain", 1.0) * LOUD.get(kind, .7) * (0.85 + 0.3 * rng.random())
        pan = float(np.clip(e.get("pan", 0.0), -1, 1))
        lg, rg = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        s = int(e["t"] * SR)
        end = min(n_total, s + len(y))
        mix[s:end, 0] += y[: end - s] * lg
        mix[s:end, 1] += y[: end - s] * rg

    if reverb_mix > 0:
        ir = _reverb_ir(rng)
        wet = np.stack([signal.fftconvolve(mix[:, c], ir[:, c])[:n_total] for c in range(2)], axis=1)
        mix = mix * (1 - reverb_mix) + wet * reverb_mix * 2.2

    mix = mix[: int(duration * SR)]
    rms = np.sqrt(np.mean(mix ** 2)) + 1e-9
    mix *= min(target_rms / rms, 40.0)
    if bed:
        mix += drone(duration, rng, bed.get("root", 110), bed.get("scale", "pentatonic"), bed.get("level", 0.06))
    # soft limiter
    mix = np.tanh(mix * 1.1) / np.tanh(1.1)
    peak = np.abs(mix).max()
    if peak > 0.95:
        mix *= 0.95 / peak
    fade = np.ones(len(mix))
    f = int(.03 * SR)
    fade[-f:] = np.linspace(1, 0, f)
    mix *= fade[:, None]
    return mix.astype(np.float32)


def write_wav(path, stereo):
    data = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
