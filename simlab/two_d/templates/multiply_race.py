"""Split-screen race: each escaped layer transforms the ball count by a rule
(e.g. 1 ball that squares vs 100 balls that double)."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.arena import Arena, Fragments, rainbow_rings
from simlab.two_d import hud

NAME = "multiply_race"
VIS_CAP = 450

RULES = {
    "x2": (lambda n: n * 2, "x2"),
    "x3": (lambda n: n * 3, "x3"),
    "x10": (lambda n: n * 10, "x10"),
    "sq": (lambda n: n * n, "squared"),
    "+1": (lambda n: n + 1, "+1"),
    "+10": (lambda n: n + 10, "+10"),
    "+100": (lambda n: n + 100, "+100"),
}
MATCHUPS = [((1, "sq"), (100, "x2")), ((2, "sq"), (100, "x2")), ((1, "+1"), (1, "x2")), ((1, "x3"), (10, "+10")),
            ((2, "sq"), (1, "x10")), ((1, "x2"), (100, "+100")), ((3, "sq"), (1000, "x2")),
            ((1, "x10"), (2, "sq")), ((10, "+10"), (1, "x2"))]


def sample_params(rng):
    (a, b) = MATCHUPS[int(rng.integers(len(MATCHUPS)))]
    if rng.random() < .5:
        a, b = b, a
    return {"left": list(a), "right": list(b), "n_rings": int(rng.integers(9, 14)),
            "gap_half": float(rng.uniform(.30, .42)), "omega": float(rng.uniform(.8, 1.4)),
            "speed": float(rng.uniform(520, 680)), "layer_time": float(rng.uniform(2.4, 3.2)), "hue0": float(rng.random()),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([220.0, 246.9, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


def label(start, rule):
    return f"{hud.big(start)} ball{'s' if start != 1 else ''}", RULES[rule][1]


class Side:
    def __init__(self, cx, start, rule, P, rng, pan):
        self.cx, self.count, self.rule, self.pan, self.start = cx, start, rule, pan, start
        self.rings = rainbow_rings(P["n_rings"], 55, 245, P["gap_half"], P["omega"], rng, P["hue0"], 4.0)
        self.arena = Arena(cx, 1010, self.rings, speed=P["speed"])
        self.rng, self.P = rng, P
        self.frags = Fragments()
        self.finish_t = None
        self.target_gap = P["gap_half"]
        for k, ring in enumerate(self.rings):
            ring.gap_half = 0.0  # gaps open one layer at a time (paces the race)
        self.open_at = 1.2
        self.spawn(self.vis_target())

    def ball_r(self):
        return float(np.clip(11 / max(1, len(self.arena.p)) ** 0.22, 3.2, 11))

    def vis_target(self):
        return int(min(self.count, VIS_CAP))

    def spawn(self, k):
        if k <= 0:
            return
        a = self.rng.uniform(0, 2 * math.pi, k)
        v = np.stack([np.cos(a), np.sin(a)], 1) * self.P["speed"]
        p = np.stack([self.cx + self.rng.normal(0, 4, k), 1010 + self.rng.normal(0, 4, k)], 1)
        cols = np.ones((k, 3), np.float32)
        self.arena.add_balls(p, v, np.full(k, 1.0), cols)
        self.arena.r[:] = self.ball_r()


class Sim:
    fps = 60
    max_seconds = 55
    hold_seconds = 2.5
    voices = 3

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.sides = [Side(270, P["left"][0], P["left"][1], P, rng, -0.7),
                      Side(810, P["right"][0], P["right"][1], P, rng, 0.7)]
        self.events, self.end_t = [], None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .05}
        self.layer_note = [0, 0]

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def step(self, dt):
        P = self.P
        for si, S in enumerate(self.sides):
            _, inner = S.arena.inner()
            if inner is not None and self.t >= S.open_at:
                inner.gap_half = min(S.target_gap, inner.gap_half + S.target_gap * dt / 0.6)
            if S.finish_t is not None:
                S.arena.step(dt, self.t, substeps=2)
                S.arena.keep(np.hypot(S.arena.p[:, 0] - S.cx, S.arena.p[:, 1] - 1010) < 700)
                S.frags.step(dt)
                continue
            for kind, *info in S.arena.step(dt, self.t, substeps=4):
                if kind == "bounce":
                    self.events.append({"t": self.t, "kind": "tick", "intensity": .35, "pan": S.pan,
                                        "pitch": scale_freq(8 + self.layer_note[si] % 7, P["root"], P["scale"])})
                elif kind == "escape":
                    ri, _ = info
                    ring = S.rings[ri]
                    S.frags.burst_ring(S.cx, 1010, ring.r, ring.color, ring.gap_angle(self.t), ring.gap_half, self.rng, n=70)
                    S.count = RULES[S.rule][0](S.count)
                    S.open_at = self.t + P["layer_time"]
                    S.spawn(S.vis_target() - len(S.arena.p))
                    S.arena.r[:] = S.ball_r()
                    self.layer_note[si] += 1
                    self.events.append({"t": self.t, "kind": "pop", "intensity": .8, "pan": S.pan})
                    self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "pan": S.pan, "intensity": .7,
                                        "pitch": scale_freq(5 + self.layer_note[si], P["root"], P["scale"])})
                    if all(not r.alive for r in S.rings):
                        S.finish_t = self.t
                        self.events.append({"t": self.t, "kind": "whoosh", "intensity": .7, "pan": S.pan})
            S.frags.step(dt)
        if self.end_t is None and all(S.finish_t is not None for S in self.sides):
            self.end_t = self.t + 1.0

    def winner(self):
        a, b = self.sides
        if a.finish_t is not None and b.finish_t is not None:
            return 0 if a.count >= b.count else 1
        return 0 if a.count >= b.count else 1

    def facts(self):
        a, b = self.sides
        return {"left_start": self.P["left"][0], "left_rule": RULES[self.P["left"][1]][1], "left_final": hud.big(a.count),
                "right_start": self.P["right"][0], "right_rule": RULES[self.P["right"][1]][1], "right_final": hud.big(b.count),
                "layers": self.P["n_rings"], "winner_side": "left" if self.winner() == 0 else "right"}

    def draw(self, c, t):
        c.line(540, 520, 540, 1500, 2, (1, 1, 1), alpha=.12)
        for S in self.sides:
            for ring in S.rings:
                if ring.alive:
                    c.ring(S.cx, 1010, ring.r, ring.width, ring.color, gaps=[(ring.gap_angle(t), ring.gap_half)], glow=.3)
            S.frags.draw(c, size=1.6)
            A = S.arena
            r = A.r[0] if len(A.r) else 4
            for k in range(len(A.p)):
                c.circle(A.p[k, 0], A.p[k, 1], r, (1, 1, 1), glow=.25 if len(A.p) < 60 else 0)
            name, rule = label(S.start, S.rule)
            c.text(name, S.cx, 1380, 44)
            c.text(rule + " every layer", S.cx, 1435, 34, color=(.7, .7, .75), bold=False)
            c.text(hud.big(S.count), S.cx, 1560, 60 if len(hud.big(S.count)) < 10 else 44)
        hud.title(c, "Which one wins?", 330, 70)
        if self.end_t is not None:
            w = self.winner()
            c.text("WINNER", self.sides[w].cx, 1660, 40, color=(1, .85, .3))
