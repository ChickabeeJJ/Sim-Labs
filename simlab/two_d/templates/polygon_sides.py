"""Every bounce adds a side: a ball inside a spinning regular polygon. Each wall hit adds one
side (triangle -> square -> ... -> almost a circle) and plays the next note of a rising
scale. The ball's speed is paced so the target lands at ~20-25 s. Payoff: the target number of sides."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d import hud
from simlab.two_d.canvas import hsv

NAME = "polygon_sides"
CX, CY = 540, 1000


def sample_params(rng):
    return {
        "start": int(rng.choice([3, 3, 4])),
        "target": int(rng.choice([20, 24, 30, 36])),
        "R": float(rng.uniform(410, 470)),
        "omega": float(rng.uniform(0.35, 0.9)) * float(rng.choice([-1, 1])),
        "speed": float(rng.uniform(800, 1000)),
        "target_s": float(rng.uniform(20, 25)),
        "gravity": float(rng.choice([0.0, 0.0, 900.0])),
        "ball_r": float(rng.uniform(16, 24)),
        "hue0": float(rng.random()),
        "timbre": str(rng.choice(["mallet", "bell", "glass"])),
        "scale": str(rng.choice(["pentatonic", "major", "lydian"])),
        "root": float(rng.choice([130.8, 146.8, 164.8, 196.0])),
        "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18", "#0d0710"])),
    }


class Sim:
    fps = 60
    max_seconds = 40
    hold_seconds = 1.2
    voices = 3

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.n = P["start"]
        self.p = np.array([CX + rng.uniform(-30, 30), CY + rng.uniform(-30, 30)])
        a = rng.uniform(0, 2 * math.pi)
        self.speed = P["speed"]
        self.v = np.array([math.cos(a), math.sin(a)]) * self.speed
        self.rot = rng.uniform(0, 2 * math.pi)
        self.hits, self.last_hit = 0, -1.0
        self.flash = 0.0
        self.trail = []
        self.events, self.end_t, self.payoff_at = [], None, None
        self.bed = {"root": P["root"], "scale": P["scale"], "level": .045}

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def normals(self, n=None, rot=None):
        n = n or self.n
        rot = self.rot if rot is None else rot
        a = rot + math.pi / n * (2 * np.arange(n) + 1)       # outward normal of each edge
        return np.stack([np.cos(a), np.sin(a)], 1), self.P["R"] * math.cos(math.pi / n)

    def step(self, dt):
        P, r = self.P, self.P["ball_r"]
        subs = 8
        h = dt / subs
        for _ in range(subs):
            self.rot += P["omega"] * h
            if P["gravity"]:
                self.v[1] += P["gravity"] * h
            self.p += self.v * h
            nrm, apo = self.normals()
            rel = self.p - (CX, CY)
            d = apo - nrm @ rel                                 # distance to each edge (inside > 0)
            k = int(np.argmin(d))
            if d[k] >= r:
                continue
            nk = nrm[k]
            wall_v = P["omega"] * np.array([-rel[1], rel[0]])     # the spinning wall's velocity there
            vrel = self.v - wall_v
            vn = vrel @ nk
            self.p -= (r - d[k]) * nk                          # back inside
            if vn <= 0:
                continue
            self.v = self.v - 2 * vn * nk
            sp = float(np.hypot(*self.v)) + 1e-9
            self.v *= self.speed / sp                          # energy-conserving look
            if self.t - self.last_hit < 0.06 or self.end_t is not None:
                continue
            self.last_hit = self.t
            self.hits += 1
            self.events.append({"t": self.t, "kind": "note", "timbre": P["timbre"], "intensity": .75,
                                "pitch": scale_freq(self.n - P["start"], P["root"], P["scale"]),
                                "pan": float(rel[0] / 600)})
            self.n += 1
            self.flash = 1.0
            if self.n >= P["target"]:
                self.payoff_at = self.t
                self.end_t = self.t + 1.0
                self.events.append({"t": self.t, "kind": "shatter", "intensity": .5})
        if self.end_t is None:                                 # pacing: steer speed along the side schedule
            want = P["start"] + (P["target"] - P["start"]) * self.t / P["target_s"]
            self.speed = float(np.clip(self.speed * (1 + (0.8 if self.n < want else -0.8) * dt), 380, 2100))
            if not P["gravity"]:
                self.v *= self.speed / (float(np.hypot(*self.v)) + 1e-9)
        self.flash = max(0.0, self.flash - dt * 5)
        self.trail.append(self.p.copy())
        del self.trail[:-10]

    def quality(self):
        return self.payoff_at is not None and 10 <= self.payoff_at <= 34

    def payoff(self):
        return None if self.payoff_at is None else (f"{self.n} SIDES!", self.payoff_at)

    def facts(self):
        return {"start": self.P["start"], "target": self.P["target"], "sides": self.n, "hits": self.hits,
                "gravity": bool(self.P["gravity"])}

    def draw(self, c, t):
        P = self.P
        R = P["R"]
        col = hsv(P["hue0"] + 0.025 * self.n, .7)
        a = self.rot + 2 * math.pi * np.arange(self.n + 1) / self.n
        pts = [(CX + R * math.cos(x), CY + R * math.sin(x)) for x in a]
        c.polyline(pts, 9 + 5 * self.flash, col)
        for x, y in pts[:-1]:
            c.glow_dot(x, y, 26, col, .5 + self.flash)
        for j, q in enumerate(self.trail[:-1]):
            c.circle(q[0], q[1], P["ball_r"] * (0.4 + 0.6 * j / len(self.trail)), (1, 1, 1), alpha=.08 + .25 * j / len(self.trail))
        c.circle(self.p[0], self.p[1], P["ball_r"], (1, 1, 1), glow=.7)
        hud.title(c, "Every bounce adds a side", 300, 64)
        c.text(str(self.n), 540, 1640, 120)
        c.text(f"sides  -  goal {P['target']}", 540, 1730, 40, color=(.7, .7, .75), bold=False)
