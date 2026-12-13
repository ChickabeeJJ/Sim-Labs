"""Butterfly effect: N balls that start a hair apart in a box/circle under gravity."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "chaos_balls"
CX, CY = 540, 1000


def sample_params(rng):
    return {"n": int(rng.choice([100, 200, 300, 500])), "eps": float(10 ** rng.uniform(-5, -3.3)),
            "shape": str(rng.choice(["circle", "circle", "peg", "stadium"])), "gravity": float(rng.uniform(1300, 1800)),
            "ball_r": float(rng.uniform(9, 14)), "hue0": float(rng.random()), "trail": bool(rng.random() < .5),
            "scale": str(rng.choice(["pentatonic", "lydian", "major", "minor_pent"])), "root": float(rng.choice([196.0, 220.0, 261.6])),
            "timbre": str(rng.choice(["mallet", "soft", "glass"])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18", "#0d0710"]))}


class Sim:
    fps = 60
    max_seconds = 36
    hold_seconds = 0
    voices = 5
    trail_keep = .82

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.use_trails = P["trail"]
        n = P["n"]
        self.p = np.zeros((n, 2))
        self.p[:, 0] = 120 + np.arange(n) * P["eps"]
        self.p[:, 1] = -250
        self.v = np.zeros((n, 2))
        self.v[:, 0] = P.get("vx", 380.0)
        self.r = P["ball_r"]
        self.col = np.array([hsv(P["hue0"] + .85 * i / n, .8) for i in range(n)], np.float32)
        self.events, self.done = [], False
        self.R = 430
        self.spread = 0.0
        self.t_div = None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .045}

    def _collide(self, h):
        P, R, r = self.P, self.R, self.r
        hit = np.zeros(len(self.p), bool)
        if P["shape"] in ("circle", "peg"):
            if P["shape"] == "peg":
                d = np.hypot(self.p[:, 0], self.p[:, 1])
                m = d < 90 + r
                if m.any():
                    n = self.p[m] / (d[m, None] + 1e-9)
                    vn = (self.v[m] * n).sum(1)
                    inn = vn < 0
                    self.v[m] -= (2 * np.where(inn, vn, 0))[:, None] * n
                    self.p[m] = n * (90 + r)
                    hit[np.nonzero(m)[0][inn]] = True
            d = np.hypot(self.p[:, 0], self.p[:, 1])
            m = d > R - r
            if m.any():
                n = self.p[m] / d[m, None]
                vn = (self.v[m] * n).sum(1)
                out = vn > 0
                self.v[m] -= (2 * np.where(out, vn, 0))[:, None] * n
                self.p[m] = n * (R - r)
                hit[np.nonzero(m)[0][out]] = True
        elif P["shape"] == "square":
            for ax in (0, 1):
                lo = self.p[:, ax] < -R + r
                hi = self.p[:, ax] > R - r
                self.v[lo, ax] = np.abs(self.v[lo, ax])
                self.v[hi, ax] = -np.abs(self.v[hi, ax])
                self.p[lo, ax] = -R + r
                self.p[hi, ax] = R - r
                hit |= lo | hi
        else:  # stadium: two semicircles (radius Rs) joined by straight sides
            Rs, half = 300, 220
            y = np.clip(self.p[:, 1], -half, half)
            dvec = self.p - np.stack([np.zeros_like(y), y], 1)
            d = np.hypot(dvec[:, 0], dvec[:, 1])
            m = d > Rs - r
            if m.any():
                n = dvec[m] / d[m, None]
                vn = (self.v[m] * n).sum(1)
                out = vn > 0
                self.v[m] -= (2 * np.where(out, vn, 0))[:, None] * n
                self.p[m] = np.stack([np.zeros(m.sum()), y[m]], 1) + n * (Rs - r)
                hit[np.nonzero(m)[0][out]] = True
        return hit

    def step(self, dt):
        P = self.P
        sub = 16
        h = dt / sub
        hits = np.zeros(len(self.p), bool)
        for _ in range(sub):
            self.v[:, 1] += P["gravity"] * h
            self.p += self.v * h
            hits |= self._collide(h)
        idx = np.nonzero(hits)[0]
        if len(idx):
            # pitch from where it hits the wall -> unison at first, chords once they diverge
            ang = np.arctan2(self.p[idx, 1], self.p[idx, 0])
            steps = ((ang + np.pi) / (2 * np.pi) * 10).astype(int)
            uniq, counts = np.unique(steps, return_counts=True)
            for s, cnt in zip(uniq, counts):
                k = idx[steps == s][0]
                self.events.append({"t": self.t, "kind": "note", "timbre": P["timbre"],
                                    "pitch": scale_freq(int(s) + 3, P["root"], P["scale"]),
                                    "intensity": min(1, .45 + .55 * cnt / len(self.p)),
                                    "pan": self.p[k, 0] / 500})
        self.spread = float(np.std(self.p[:, 0]) + np.std(self.p[:, 1]))
        if self.t_div is None and self.spread > 30:
            self.t_div = self.t

    payoff_hold = 2.4          # mid-video payoff: the banner leaves again

    def payoff(self):
        return None if self.t_div is None else ("CHAOS!", self.t_div)

    def quality(self):
        # the payoff is the split: it must happen, but not instantly
        return self.t_div is not None and 3 <= self.t_div <= 17

    def facts(self):
        return {"split_at_s": None if self.t_div is None else round(self.t_div, 1), "balls": self.P["n"], "eps": self.P["eps"], "shape": self.P["shape"], "final_spread": round(self.spread, 1)}

    def draw(self, c, t):
        P = self.P
        if P["shape"] in ("circle", "peg"):
            c.ring(CX, CY, self.R + 3, 6, (.92, .94, 1), glow=.3)
            if P["shape"] == "peg":
                c.circle(CX, CY, 90, (.92, .94, 1))
        else:
            c.ring(CX, CY - 220, 303, 6, (.92, .94, 1), gaps=[(math.pi / 2, math.pi / 2)])
            c.ring(CX, CY + 220, 303, 6, (.92, .94, 1), gaps=[(-math.pi / 2, math.pi / 2)])
            c.line(CX - 303, CY - 220, CX - 303, CY + 220, 6, (.92, .94, 1))
            c.line(CX + 303, CY - 220, CX + 303, CY + 220, 6, (.92, .94, 1))
        x, y = self.p[:, 0] + CX, self.p[:, 1] + CY
        if self.use_trails:
            c.splat(x, y, self.col * .5, target="trail")
        for i in range(len(x)):
            c.circle(x[i], y[i], self.r, self.col[i])
        eps = P["eps"]
        exp = int(math.floor(math.log10(eps)))
        hud.title(c, f"{P['n']} balls", 250, 72)
        c.text(f"each starting {eps / 10 ** exp:.0f}e{exp} px apart" if exp < -3 else f"each starting {eps:.3f} px apart",
               540, 330, 40, color=(.75, .75, .8), bold=False)
