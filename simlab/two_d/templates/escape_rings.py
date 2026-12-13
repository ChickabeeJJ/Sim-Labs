"""Can the ball escape? Ball(s) inside nested rotating rings with a gap each."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.arena import Arena, Fragments, rainbow_rings
from simlab.two_d.canvas import colour_name, hsv

NAME = "escape_rings"
CX, CY = 540, 1000


def sample_params(rng):
    n_balls = int(rng.choice([1, 1, 1, 2, 3]))
    gravity = float(rng.choice([0, 0, 1100, 1300]))
    return {
        "n_rings": int(rng.integers(12, 24)) + (8 if n_balls > 1 else 0),
        "gap_half": float(rng.uniform(0.26, 0.42)),
        "omega": float(rng.uniform(0.7, 1.5)),
        "gravity": gravity,
        "speed": float(rng.uniform(750, 1000)),
        "ball_r": float(rng.uniform(13, 20)),
        "n_balls": n_balls,
        "ring_w": float(rng.uniform(5, 8)),
        "timbre": str(rng.choice(["mallet", "bell", "glass", "soft"])),
        "scale": str(rng.choice(["pentatonic", "lydian", "major", "minor_pent"])),
        "root": float(rng.choice([196.0, 220.0, 246.9, 261.6])),
        "hue0": float(rng.random()),
        "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18", "#0d0710"])),
    }


class Sim:
    fps = 60
    max_seconds = 46
    hold_seconds = 1.2

    def __init__(self, P, rng):
        self.P, self.rng = P, rng
        self.t = 0.0
        rings = rainbow_rings(P["n_rings"], 80, 500, P["gap_half"], P["omega"], rng, P["hue0"], P["ring_w"])
        self.arena = Arena(CX, CY, rings, gravity=P["gravity"],
                           speed=None if P["gravity"] else P["speed"], restitution=1.0)
        cols = [np.array([1, 1, 1], np.float32), hsv(P["hue0"] + .5, .7), hsv(P["hue0"] + .2, .7)]
        for k in range(P["n_balls"]):
            a = rng.uniform(0, 2 * math.pi)
            v = np.array([math.cos(a), math.sin(a)]) * P["speed"] * (0.4 if P["gravity"] else 1)
            self.arena.add_balls([CX + rng.uniform(-20, 20), CY + rng.uniform(-20, 20)], v, P["ball_r"], cols[k])
        self.ball_names = [colour_name(c) for c in cols[:P["n_balls"]]]
        self.frags = Fragments()
        self.events = []
        self.note_i = 0
        self.flash = []
        self.hist = [[] for _ in range(P["n_balls"])]
        self.escapes = 0
        self.escape_by = [0] * P["n_balls"]
        self.end_t = None
        self.payoff_at = None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": 0.05}

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def step(self, dt):
        P, A = self.P, self.arena
        for kind, *info in A.step(dt, self.t):
            if kind == "bounce":
                i, sp, ang = info
                step = [0, 2, 4, 1, 3, 5, 2, 4][self.note_i % 8] + (self.escapes // 4) % 3
                self.note_i += 1
                self.events.append({"t": self.t, "kind": "note", "timbre": P["timbre"],
                                    "pitch": scale_freq(step + 5, P["root"], P["scale"]),
                                    "intensity": min(1, .55 + sp / 2500), "pan": (A.p[i, 0] - CX) / 600})
                self.flash.append([self.t, ang, i])
            elif kind == "escape":
                ri, bi = info
                ring = A.rings[ri]
                self.escapes += 1
                self.escape_by[bi] += 1
                self.frags.burst_ring(CX, CY, ring.r, ring.color, ring.gap_angle(self.t), ring.gap_half, self.rng,
                                      n=int(60 + ring.r * 0.5))
                self.events.append({"t": self.t, "kind": "shatter", "intensity": .55})
                self.events.append({"t": self.t, "kind": "note", "timbre": "bell",
                                    "pitch": scale_freq(10 + self.escapes % 5, P["root"], P["scale"]), "intensity": .7})
                if all(not r.alive for r in A.rings) and self.end_t is None:
                    self.end_t = self.t + 0.7
                    self.payoff_at = self.t
                    self.events.append({"t": self.t + .05, "kind": "whoosh", "intensity": .8})
        # pacing: if the escape rate is too slow to finish by ~34 s, the inner
        # gap slowly widens (keeps every video a complete story)
        _, inner = A.inner()
        if inner is not None and self.t > 4:
            left = sum(r.alive for r in A.rings)
            need = left / max(1.0, 34 - self.t)
            have = self.escapes / self.t
            if have < need:
                inner.gap_half = min(1.7, inner.gap_half + 0.3 * dt)
        self.frags.step(dt)
        for k in range(len(A.p)):
            self.hist[k].append(A.p[k].copy())
            del self.hist[k][:-10]

    def facts(self):
        A = self.arena
        return {"layers": self.P["n_rings"], "escaped_layers": self.escapes,
                "escaped": all(not r.alive for r in A.rings), "balls": self.P["n_balls"],
                "winner": self.winner(),
                "gravity": bool(self.P["gravity"])}

    def quality(self):
        # every published video has its payoff: all rings broken before the time limit
        return self.payoff_at is not None

    def winner(self):
        """Name of the ball that broke the most rings (None for a single ball or a tie)."""
        if self.P["n_balls"] < 2:
            return None
        best = max(self.escape_by)
        if self.escape_by.count(best) > 1:
            return None
        return self.ball_names[self.escape_by.index(best)]

    def payoff(self):
        if self.payoff_at is None:
            return None
        if self.P["n_balls"] == 1:
            return "ESCAPED!", self.payoff_at
        w = self.winner()
        return (f"{w.upper()} WINS!" if w else "IT'S A TIE!"), self.payoff_at

    def draw(self, c, t):
        A, P = self.arena, self.P
        for ring in A.rings:
            if ring.alive:
                c.ring(CX, CY, ring.r, ring.width, ring.color, gaps=[(ring.gap_angle(t), ring.gap_half)], glow=.35)
        self.flash = [f for f in self.flash if t - f[0] < .25]
        self.frags.draw(c)
        for k in range(len(A.p)):
            h = self.hist[k]
            for j, q in enumerate(h[:-1]):
                a = (j + 1) / len(h) * .35
                c.circle(q[0], q[1], A.r[k] * (0.5 + 0.5 * (j + 1) / len(h)), A.col[k], alpha=a)
            c.circle(A.p[k, 0], A.p[k, 1], A.r[k], A.col[k], glow=.6)
        # HUD
        c.text("Can the ball escape?" if P["n_balls"] == 1 else "Which ball escapes most?", 540, 300, 64)
        left = sum(r.alive for r in A.rings)
        c.text(f"{left}", 540, 1640, 120)
        c.text("layers left", 540, 1730, 40, color=(.7, .7, .75), bold=False)
        if P["n_balls"] > 1:
            x0 = 540 - (P["n_balls"] - 1) * 140
            for k in range(P["n_balls"]):
                c.circle(x0 + k * 280 - 50, 1830, 14, A.col[k])
                c.text(str(self.escape_by[k]), x0 + k * 280, 1830, 44, anchor="lm")
