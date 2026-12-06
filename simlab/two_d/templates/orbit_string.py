"""String art from orbits: points on a circle connected by the rule
i -> i*k (mod N) while k slowly increases. Cardioids, nephroids and roses
emerge and dissolve; each new whole number chimes."""
import math

import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "orbit_string"
CX, CY, R = 540, 1000, 440


def sample_params(rng):
    k0 = float(rng.integers(2, 6))
    return {"n": int(rng.integers(150, 480)), "k0": k0,
            "k1": float(k0 + rng.integers(4, 12)), "R": float(rng.uniform(380, 460)), "hue0": float(rng.random()),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([196.0, 220.0, 261.6])),
            "bg": str(rng.choice(["#05060a", "#07080c", "#0d0710"]))}


class Sim:
    fps = 60
    hold_seconds = 1.0
    max_seconds = 46
    glow_gain = 1.2

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.events, self.done = [], False
        self.last_int = int(P["k0"])
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .07}

    def k(self, t):
        P = self.P
        f = min(1.0, t / (self.max_seconds - 2))
        return P["k0"] + (P["k1"] - P["k0"]) * f

    def step(self, dt):
        k = self.k(self.t)
        q = int(k * 4)
        if q != getattr(self, "last_q", q):
            self.events.append({"t": self.t, "kind": "note", "timbre": "soft", "intensity": .4,
                                "pitch": scale_freq(q % 10 + 5, self.P["root"], self.P["scale"])})
        self.last_q = q
        if int(k) != self.last_int:
            self.last_int = int(k)
            self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": .9,
                                "pitch": scale_freq(self.last_int + 3, self.P["root"], self.P["scale"])})
        if self.t >= self.max_seconds - 1.0:
            self.done = True

    def facts(self):
        return {"points": self.P["n"], "from": self.P["k0"], "to": self.P["k1"]}

    def draw(self, c, t):
        P, n = self.P, self.P["n"]
        R = P.get("R", 440)
        k = self.k(t)
        i = np.arange(n)
        a0 = 2 * np.pi * i / n - np.pi / 2
        a1 = 2 * np.pi * (i * k % n) / n - np.pi / 2
        x0, y0 = CX + R * np.cos(a0), CY + R * np.sin(a0)
        x1, y1 = CX + R * np.cos(a1), CY + R * np.sin(a1)
        f = np.linspace(0, 1, 280)[:, None]
        xs = (x0 + (x1 - x0) * f).ravel()
        ys = (y0 + (y1 - y0) * f).ravel()
        cols = np.array([hsv(P["hue0"] + .8 * j / n + t * .01, .8) for j in range(n)], np.float32)
        c.splat(xs, ys, np.tile(cols, (280, 1)) * 0.55, glow=0.015)
        c.ring(CX, CY, R, 3, (.9, .92, 1), alpha=.5)
        hud.title(c, f"{n} points, times {k:.2f}", 260, 64)
        c.text("connect every point i to i x k", 540, 1650, 40, color=(.7, .7, .75), bold=False)
