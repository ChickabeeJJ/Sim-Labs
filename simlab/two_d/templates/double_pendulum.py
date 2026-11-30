"""Hundreds of double pendulums that start almost identically (RK4, exact
equations of motion) — order turns into rainbow chaos."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "double_pendulum"
PX, PY = 540, 900
G = 9.81


def sample_params(rng):
    return {"n": int(rng.choice([100, 200, 300])), "eps": float(10 ** rng.uniform(-10, -8)),
            "th1": float(rng.uniform(2.2, 3.0)), "th2": float(rng.uniform(2.0, 3.1)),
            "hue0": float(rng.random()), "trail": bool(rng.random() < .7),
            "scale": str(rng.choice(["minor_pent", "pentatonic", "lydian"])), "root": float(rng.choice([110.0, 130.8, 146.8])),
            "bg": str(rng.choice(["#07080c", "#05060a", "#050a18"]))}


def deriv(s, L1=1.0, L2=1.0, m1=1.0, m2=1.0):
    t1, t2, w1, w2 = s
    d = t1 - t2
    den = 2 * m1 + m2 - m2 * np.cos(2 * d)
    a1 = (-G * (2 * m1 + m2) * np.sin(t1) - m2 * G * np.sin(t1 - 2 * t2)
          - 2 * np.sin(d) * m2 * (w2 * w2 * L2 + w1 * w1 * L1 * np.cos(d))) / (L1 * den)
    a2 = (2 * np.sin(d) * (w1 * w1 * L1 * (m1 + m2) + G * (m1 + m2) * np.cos(t1)
          + w2 * w2 * L2 * m2 * np.cos(d))) / (L2 * den)
    return np.array([w1, w2, a1, a2])


class Sim:
    fps = 60
    max_seconds = 40
    hold_seconds = 0
    trail_keep = .9
    voices = 3

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        n = P["n"]
        self.use_trails = P["trail"]
        self.s = np.zeros((4, n))
        self.s[0] = P["th1"]
        self.s[1] = P["th2"] + np.arange(n) * P["eps"]
        self.col = np.array([hsv(P["hue0"] + .85 * i / n, .8) for i in range(n)], np.float32)
        self.scale_px = 290
        self.events, self.done = [], False
        self.prev_top = np.cos(self.s[1]) < -0.99
        self.bed = {"root": P["root"], "scale": P["scale"], "level": .06}
        self.time_scale = 0.6  # 1 s video = 0.6 s physics (1 m arms): smoother on screen

    def step(self, dt):
        h = dt * self.time_scale / 6
        for _ in range(6):
            s = self.s
            k1 = deriv(s)
            k2 = deriv(s + h / 2 * k1)
            k3 = deriv(s + h / 2 * k2)
            k4 = deriv(s + h * k3)
            self.s = s + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        # chime whenever a lower arm flips over the top
        top = np.cos(self.s[1]) < -0.99
        flips = np.nonzero(top & ~self.prev_top)[0]
        self.prev_top = top
        for j, i in enumerate(flips[:6]):
            self.events.append({"t": self.t + j * .01, "kind": "note", "timbre": "glass", "intensity": .4,
                                "pitch": scale_freq(int(i * 7 / len(self.col)) + 7, self.P["root"], self.P["scale"]),
                                "pan": math.sin(self.s[1, i]) * .7})

    def facts(self):
        return {"pendulums": self.P["n"], "eps": self.P["eps"]}

    def draw(self, c, t):
        L = self.scale_px
        t1, t2 = self.s[0], self.s[1]
        x1, y1 = PX + L * np.sin(t1), PY + L * np.cos(t1)
        x2, y2 = x1 + L * np.sin(t2), y1 + L * np.cos(t2)
        if self.use_trails:
            c.splat(x2, y2, self.col * .6, target="trail")
        # arms as additive point samples (fast for hundreds of pendulums)
        f = np.linspace(0, 1, 40)[:, None]
        n = len(t1)
        ax = np.concatenate([(PX + (x1 - PX) * f).ravel(), (x1 + (x2 - x1) * f).ravel()])
        ay = np.concatenate([(PY + (y1 - PY) * f).ravel(), (y1 + (y2 - y1) * f).ravel()])
        cols = np.tile(self.col, (80, 1)) * (4.0 / max(1, n ** 0.5))
        c.splat(ax, ay, cols)
        for i in range(0, n, max(1, n // 250)):
            c.circle(x2[i], y2[i], 7, self.col[i], glow=.15 if n <= 100 else 0)
        c.circle(PX, PY, 7, (1, 1, 1))
        eps = self.P["eps"]
        e = int(math.floor(math.log10(eps)))
        hud.title(c, f"{n} double pendulums", 250, 66)
        c.text(f"each off by {eps / 10 ** e:.0f}e{e} radians", 540, 330, 40, color=(.75, .75, .8), bold=False)
