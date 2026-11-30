"""Pendulum wave: pendulums whose periods are tuned so the pattern realigns
after one full cycle. Each bob chimes its own note when it passes the bottom."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "pendulum_wave"
G = 9.81


def sample_params(rng):
    return {"n": int(rng.choice([12, 15, 18, 21, 24])), "cycle": float(rng.choice([36, 40, 45])),
            "k0": int(rng.integers(30, 52)), "amp": float(rng.uniform(.3, .45)), "hue0": float(rng.random()),
            "layout": str(rng.choice(["side", "hanging"])), "timbre": str(rng.choice(["bell", "mallet", "glass"])),
            "scale": str(rng.choice(["pentatonic", "major", "lydian"])), "root": float(rng.choice([196.0, 220.0, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


class Sim:
    fps = 60
    hold_seconds = 0.4
    use_trails = True
    trail_keep = .8

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        n = P["n"]
        self.max_seconds = P["cycle"] + 0.5
        # pendulum i completes (k0 + i) oscillations per cycle
        self.T = np.array([P["cycle"] / (P["k0"] + i) for i in range(n)])
        self.L_m = G * (self.T / (2 * np.pi)) ** 2           # physical lengths (m)
        self.col = np.array([hsv(P["hue0"] + .8 * i / n, .75) for i in range(n)], np.float32)
        self.prev = np.ones(n)
        self.events, self.done = [], False
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .04}

    def theta(self, t):
        # small-amplitude solution with large-amplitude period correction folded into T
        return self.P["amp"] * np.cos(2 * np.pi * t / self.T)

    def step(self, dt):
        P = self.P
        th = self.theta(self.t)
        s = np.sign(th)
        crossed = np.nonzero((s != self.prev) & (self.prev != 0))[0]
        for i in crossed:
            self.events.append({"t": self.t, "kind": "note", "timbre": P["timbre"], "intensity": .6,
                                "pitch": scale_freq(int(i), P["root"], P["scale"]), "pan": (i / (P["n"] - 1) - .5) * 1.4})
        self.prev = s
        if self.t >= P["cycle"]:
            self.done = True

    def facts(self):
        return {"pendulums": self.P["n"], "cycle_s": self.P["cycle"]}

    def draw(self, c, t):
        P, n = self.P, self.P["n"]
        th = self.theta(t)
        if P["layout"] == "side":
            # viewed from the side: pivots spread across the top, rope lengths scaled to screen
            xs = np.linspace(140, 940, n)
            Ls = 520 + (self.L_m - self.L_m.min()) / (np.ptp(self.L_m) + 1e-9) * 650
            c.line(100, 440, 980, 440, 6, (.9, .92, 1))
            for i in range(n):
                bx, by = xs[i] + Ls[i] * math.sin(th[i]) * .9, 440 + Ls[i] * math.cos(th[i])
                c.line(xs[i], 440, bx, by, 2, (1, 1, 1), alpha=.35)
                c.splat([bx], [by], self.col[i:i + 1] * 3, target="trail")
                c.circle(bx, by, 17, self.col[i], glow=.5)
        else:
            # looking down the rail: all pivots coincide, bobs at increasing depth
            Ls = 380 + (self.L_m - self.L_m.min()) / (np.ptp(self.L_m) + 1e-9) * 900
            c.circle(540, 420, 8, (1, 1, 1))
            for i in range(n):
                bx, by = 540 + Ls[i] * math.sin(th[i]), 420 + Ls[i] * math.cos(th[i])
                c.line(540, 420, bx, by, 1.5, (1, 1, 1), alpha=.18)
                c.circle(bx, by, 16, self.col[i], glow=.5)
        hud.title(c, f"{n} pendulums, one rhythm", 250, 62)
