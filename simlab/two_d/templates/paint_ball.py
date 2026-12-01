"""A ball paints the circle as it bounces; every bounce shifts its colour.
How long until the whole circle is covered?"""
import math

import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d.arena import Arena, Ring
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "paint_ball"
CX, CY, R = 540, 1000, 430


def sample_params(rng):
    return {"balls": 1, "mode": str(rng.choice(["grow", "split", "speed"])), "brush": float(rng.uniform(24, 34)), "gravity": float(rng.uniform(500, 900)),
            "speed": float(rng.uniform(1000, 1300)), "hue0": float(rng.random()), "hue_step": float(rng.uniform(.008, .016)),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([196.0, 220.0, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


class Sim:
    fps = 60
    max_seconds = 50
    hold_seconds = 2.0

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.ring = Ring(R, 0, 0, 0, (.92, .94, 1), 6.0)
        self.arena = Arena(CX, CY, [self.ring], gravity=P["gravity"], speed=None if P["gravity"] else P["speed"])
        for b in range(P["balls"]):
            a = rng.uniform(0, 2 * math.pi)
            self.arena.add_balls([CX + rng.uniform(-60, 60), CY - 100], np.array([math.cos(a), math.sin(a)]) * P["speed"] * (.6 if P["gravity"] else 1),
                                 P["brush"] / 2, hsv(P["hue0"] + b / 3, .8))
        self.hue = [P["hue0"] + b / 3 for b in range(P["balls"])]
        self.grow_step = 1.6
        # coverage grid (8 px cells) inside the circle
        g = 8
        yy, xx = np.mgrid[0:1920 // g, 0:1080 // g]
        self.inside = ((xx * g + g / 2 - CX) ** 2 + (yy * g + g / 2 - CY) ** 2) < (R - 16) ** 2
        self.cov = np.zeros_like(self.inside)
        self.g = g
        self.paint = None
        self.events, self.end_t = [], None
        self.bounces = 0
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .05}
        self.prev = self.arena.p.copy()

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def coverage(self):
        return float((self.cov & self.inside).sum() / self.inside.sum())

    def step(self, dt):
        P, A = self.P, self.arena
        if self.end_t is not None:
            return
        self.prev = A.p.copy()
        for kind, *info in A.step(dt, self.t):
            if kind == "bounce":
                i = info[0]
                self.bounces += 1
                # colour walks smoothly around the wheel, one small step per hit
                self.hue[i] += P["hue_step"]
                A.col[i] = hsv(self.hue[i], .8)
                mode = P.get("mode", "grow")
                if mode == "grow":
                    A.r[i] = min(A.r[i] + self.grow_step, 300)
                elif mode == "speed":
                    sp = np.hypot(*A.v[i])
                    A.v[i] *= min(1.04, 3200 / max(sp, 1))
                elif mode == "split" and len(A.p) < min(64, 2 ** int(self.t / 6.5 + 1)):
                    v = A.v[i]
                    rot = np.array([[np.cos(.5), -np.sin(.5)], [np.sin(.5), np.cos(.5)]])
                    A.add_balls(A.p[i], rot @ v, A.r[i], A.col[i])
                    self.hue.append(self.hue[i] + 0.03)
                    self.prev = np.vstack([self.prev, A.p[i:i + 1]])
                self.events.append({"t": self.t, "kind": "note", "timbre": "soft", "intensity": .6,
                                    "pitch": scale_freq(int(self.coverage() * 12) + self.bounces % 3, P["root"], P["scale"]),
                                    "pan": (A.p[i, 0] - CX) / 600})
        # pacing so every run finishes in ~40 s: grow mode steers its per-hit growth,
        # the others get a gentle brush growth only when far behind
        target = min(1, (self.t - 2) / 38)
        if P.get("mode", "grow") == "grow":
            self.grow_step = float(np.clip(self.grow_step * (1.05 if self.coverage() < target else 0.98), 0.4, 25))
        elif self.t > 8 and self.coverage() < target:
            A.r[:] = np.minimum(A.r + 10 * dt, 120)
        g = self.g
        for i in range(len(A.p)):
            rr = A.r[i] / g + .5
            for f in np.linspace(0, 1, 6):
                q = self.prev[i] + (A.p[i] - self.prev[i]) * f
                cx, cy = q[0] / g, q[1] / g
                y0, y1 = int(cy - rr), int(cy + rr) + 1
                x0, x1 = int(cx - rr), int(cx + rr) + 1
                yy, xx = np.mgrid[y0:y1, x0:x1]
                m = (xx + .5 - cx) ** 2 + (yy + .5 - cy) ** 2 < rr * rr
                self.cov[yy[m], xx[m]] = True
        if self.coverage() > 0.99 or (self.t > self.max_seconds - 2.5 and self.end_t is None):
            self.end_t = self.t + 0.6
            self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": 1, "pitch": scale_freq(12, P["root"], P["scale"])})

    def quality(self):
        return self.coverage() >= 0.985 and self.t > 20

    def facts(self):
        return {"balls": len(self.arena.p), "mode": self.P.get("mode", "grow"), "bounces": self.bounces,
                "covered": round(self.coverage() * 100, 1)}

    def draw(self, c, t):
        A = self.arena
        if self.paint is None:
            self.paint = np.zeros_like(c.img)
        # paint persists: stamp the swept path into the paint layer
        for i in range(len(A.p)):
            for f in np.linspace(0, 1, 6):
                q = self.prev[i] + (A.p[i] - self.prev[i]) * f
                c.circle(q[0], q[1], A.r[i], A.col[i] * 0.85, layer=self.paint)
        mask = self.paint.any(axis=2)
        c.img[mask] = self.paint[mask]
        c.ring(CX, CY, R, 6, (.92, .94, 1), glow=.3)
        for i in range(len(A.p)):
            c.circle(A.p[i, 0], A.p[i, 1], A.r[i] * 0.7, (1, 1, 1), glow=.4)
        hud.title(c, {"grow": "Every hit, the ball gets bigger", "split": "Every hit, the ball duplicates",
                      "speed": "Every hit, the ball gets faster"}.get(self.P.get("mode", "grow"), ""), 280, 56)
        c.text("Can it paint the whole circle?", 540, 380, 38, color=(.75, .75, .8), bold=False)
        c.text(f"{self.coverage() * 100:.1f}%", 540, 1640, 110)
        c.text("painted", 540, 1725, 40, color=(.7, .7, .75), bold=False)
