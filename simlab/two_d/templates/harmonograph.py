"""Harmonograph: two damped pendulums drive a pen; the drawing spirals inward
into a glowing rainbow rosette. Frequencies near simple ratios make the art."""
import math

import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "harmonograph"
CX, CY = 540, 1000

RATIOS = [(2, 3), (3, 4), (1, 2), (3, 5), (4, 5), (1, 3), (2, 5)]


def sample_params(rng):
    a, b = RATIOS[int(rng.integers(len(RATIOS)))]
    return {"a": a, "b": b, "detune": float(rng.uniform(0.004, 0.02)), "phase": float(rng.uniform(0, math.pi)),
            "damp": float(rng.uniform(0.018, 0.035)), "speed": float(rng.uniform(0.55, 0.8)), "hue0": float(rng.random()),
            "rotary": bool(rng.random() < .5), "scale": str(rng.choice(["pentatonic", "lydian"])),
            "root": float(rng.choice([196.0, 220.0])), "bg": str(rng.choice(["#05060a", "#07080c", "#0d0710"]))}


class Sim:
    fps = 60
    max_seconds = 44
    hold_seconds = 1.5
    glow_gain = 1.1

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.paper = None
        self.prev = None
        self.events, self.done = [], False
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .09}
        self.last_turn = 0

    def pen(self, tau):
        P = self.P
        f1, f2 = P["a"], P["b"] * (1 + P["detune"])
        d = math.exp(-P["damp"] * tau)
        x = 400 * d * (math.sin(f1 * tau + P["phase"]) * .7 + (math.sin(f2 * tau) * .3 if P["rotary"] else 0))
        y = 400 * d * (math.sin(f2 * tau) * .7 + (math.cos(f1 * tau) * .3 if P["rotary"] else 0))
        return CX + x, CY + y

    def step(self, dt):
        tau = self.t * self.P["speed"] * 2 * math.pi
        turn = int(tau / (2 * math.pi))
        if turn != self.last_turn:
            self.last_turn = turn
            self.events.append({"t": self.t, "kind": "note", "timbre": "glass", "intensity": .45,
                                "pitch": scale_freq(turn % 8 + 4, self.P["root"], self.P["scale"])})
        if self.t > self.max_seconds - 0.1:
            self.done = True

    def facts(self):
        return {"ratio": f"{self.P['a']}:{self.P['b']}"}

    def draw(self, c, t):
        P = self.P
        if self.paper is None:
            self.paper = np.zeros_like(c.img)
        tau1 = t * P["speed"] * 2 * math.pi
        tau0 = max(0.0, (t - 1 / 60) * P["speed"] * 2 * math.pi)
        ts = np.linspace(tau0, tau1, 40)
        pts = np.array([self.pen(x) for x in ts])
        col = hsv(P["hue0"] + t * 0.02, .75) * 0.9
        f = np.linspace(0, 1, 12)[:, None]
        segs = pts[:-1][None] + (pts[1:] - pts[:-1])[None] * f[..., None]
        xs, ys = segs[..., 0].ravel(), segs[..., 1].ravel()
        buf = c.img
        c.img = self.paper
        c.splat(xs, ys, np.repeat(col[None], len(xs), 0) * 0.6)
        c.img = buf
        c.img += self.paper
        x, y = pts[-1]
        c.circle(x, y, 7, (1, 1, 1), glow=.6)
        hud.title(c, f"Two pendulums, ratio {P['a']}:{P['b']}", 260, 60)
