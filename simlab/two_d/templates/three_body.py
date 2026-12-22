"""The three-body problem, many times over: 60-150 copies of Burrau's "Pythagorean" problem
(masses 3, 4 and 5 released from rest at the corners of a 3-4-5 triangle). Each copy starts
a millionth of a unit away from the last. They move as one for a while, then chaos takes them
apart. Same hook as the channel's best 2D video (200 double pendulums, 3,641 views).
Added 2026-12-19. Leapfrog integration with light softening (close passes stay finite)."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hsv

NAME = "three_body"
CX, CY = 540, 1000
SOFT = 0.03
H = 0.0005                       # integration step (physics time units)


def sample_params(rng):
    return {"n": int(rng.choice([60, 100, 150])), "eps": float(10 ** rng.uniform(-7, -5)),
            "mass_jitter": [float(x) for x in rng.uniform(0.94, 1.06, 3)], "rot": float(rng.uniform(0, 2 * math.pi)),
            "flip": bool(rng.random() < 0.5), "hue0": float(rng.random()), "speed": float(rng.uniform(1.25, 1.6)),
            "scale": str(rng.choice(["minor_pent", "pentatonic", "lydian"])), "root": float(rng.choice([110.0, 130.8, 146.8])),
            "bg": str(rng.choice(["#05060a", "#07080c", "#050a18"]))}


def _acc(x, m):
    d = x[:, None, :, :] - x[:, :, None, :]          # (N, i, j, 2): vector from i to j
    r2 = (d * d).sum(-1) + SOFT * SOFT
    inv = r2 ** -1.5
    idx = np.arange(3)
    inv[:, idx, idx] = 0.0
    return (d * inv[..., None] * m[None, None, :, None]).sum(2)


class Sim:
    fps = 60
    max_seconds = 27
    hold_seconds = 0
    trail_keep = .93
    voices = 3
    use_trails = True

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        n = P["n"]
        self.m = np.array([3.0, 4.0, 5.0]) * np.array(P["mass_jitter"])
        base = np.array([[1.0, 3.0], [-2.0, -1.0], [1.0, -1.0]])
        base -= (self.m[:, None] * base).sum(0) / self.m.sum()        # centre of mass at the origin
        if P["flip"]:
            base[:, 0] *= -1
        c, s = math.cos(P["rot"]), math.sin(P["rot"])
        base = base @ np.array([[c, -s], [s, c]]).T
        self.x = np.tile(base, (n, 1, 1))
        self.x[:, 0, 0] += np.arange(n) * P["eps"]
        self.v = np.zeros_like(self.x)
        self.col = np.array([hsv(P["hue0"] + .85 * i / n, .85) for i in range(n)], np.float32)
        self.px = 125.0                                   # pixels per unit
        self.tp = 0.0                                     # physics time
        self.events, self.done = [], False
        self.watch = [0, n // 3, 2 * n // 3, n - 1]
        self.close = np.zeros(len(self.watch), bool)
        self.split_t = None
        self.bed = {"root": P["root"], "scale": P["scale"], "level": .06}

    def step(self, dt):
        target = self.tp + dt * self.P["speed"]
        a = _acc(self.x, self.m)
        while self.tp < target:
            self.v += 0.5 * H * a
            self.x += H * self.v
            a = _acc(self.x, self.m)
            self.v += 0.5 * H * a
            self.tp += H
        # chime on close passes in a few watched copies
        for k, i in enumerate(self.watch):
            d = np.linalg.norm(self.x[i, :, None, :] - self.x[i, None, :, :], axis=-1)
            near = d[np.triu_indices(3, 1)].min() < 0.25
            if near and not self.close[k]:
                self.events.append({"t": self.t, "kind": "note", "timbre": "glass", "intensity": .45,
                                    "pitch": scale_freq(5 + 2 * k, self.P["root"], self.P["scale"]),
                                    "pan": float(np.clip(self.x[i, :, 0].mean() / 4, -.7, .7))})
            self.close[k] = near
        if self.split_t is None and self.spread() > 0.25:
            self.split_t = self.t
            self.events.append({"t": self.t, "kind": "whoosh", "intensity": .6})

    def spread(self):
        return float(self.x.std(0).max())

    def quality(self):
        return self.split_t is not None and 6 < self.split_t < 19

    def facts(self):
        return {"copies": self.P["n"], "eps": self.P["eps"], "split_s": round(self.split_t, 1) if self.split_t else None}

    def draw(self, c, t):
        n = self.P["n"]
        sx = CX + self.x[..., 0] * self.px
        sy = CY - self.x[..., 1] * self.px
        cols = np.repeat(self.col, 3, 0)
        c.splat(sx.ravel(), sy.ravel(), cols * .5, target="trail")
        k = 3.0 / max(1.0, n ** 0.5)
        for b in range(3):
            r = 6 + 2.2 * self.m[b]
            for i in range(0, n, max(1, n // 120)):
                c.circle(sx[i, b], sy[i, b], r, self.col[i] * min(1.0, k * 3), additive=True)
        eps = self.P["eps"]
        e = int(math.floor(math.log10(eps)))
        c.text(f"{n} three-body problems", 540, 250, 64)
        c.text(f"each one starts {eps / 10 ** e:.0f}e{e} apart", 540, 330, 40, color=(.75, .75, .8), bold=False)
        if self.split_t is not None and t - self.split_t < 2.5:
            c.text("chaos", 540, 1720, 72, color=(1.0, .85, .3), alpha=float(min(1.0, 2.5 - (t - self.split_t))))
