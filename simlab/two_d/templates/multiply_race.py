"""Split-screen race: each layer is a closed wall that needs N hits to break (the same N on
both sides). When it breaks, the ball count transforms by that side's rule (e.g. 1 ball
that squares vs 100 balls that double). More balls = more hits per second, so the rule
decides the race - nothing is scripted: the winner is whoever breaks the last wall first
(or, at the time limit, whoever got furthest)."""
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
MATCHUPS = [((2, "sq"), (100, "x2")), ((3, "sq"), (50, "x3")), ((1, "+1"), (1, "x2")), ((1, "x3"), (10, "+10")),
            ((2, "sq"), (1, "x10")), ((1, "x2"), (100, "+100")), ((3, "sq"), (1000, "x2")),
            ((1, "x10"), (2, "sq")), ((10, "+10"), (1, "x2"))]


def expected_time(start, rule, hp, n_rings, speed):
    """Mean time to break every wall: hits/s for n balls in a circle of radius R is n*2v/(pi R)."""
    n, t = start, 0.0
    for k in range(n_rings):
        r = 55 + 190 * k / max(1, n_rings - 1)
        R = max(10.0, r - 3 - 6)
        t += hp[k] / ((float(n) if n < 10 ** 200 else 1e200) * 2 * speed / (math.pi * R))
        n = RULES[rule][0](n) if n < 10 ** 200 else n
    return t


def sample_params(rng):
    starts = [1, 2, 3, 4, 5, 8, 10, 20, 25, 50, 100, 200, 500, 1000]
    for _ in range(400):                            # only matchups that are a real contest
        ra, rb = [str(x) for x in rng.choice(list(RULES), 2, replace=False)]
        sa = int(rng.choice([s for s in starts[:7] if not (ra == "sq" and s == 1)]))
        n_rings, g = int(rng.integers(8, 12)), float(rng.uniform(1.3, 2.4))
        unit = [g ** k for k in range(n_rings)]
        ta = expected_time(sa, ra, unit, n_rings, 600)
        ok = [sb for sb in starts if not (rb == "sq" and sb == 1)
              and max(ta, tb := expected_time(sb, rb, unit, n_rings, 600)) / min(ta, tb) < 1.15]
        if ok:
            a, b = (sa, ra), (int(rng.choice(ok)), rb)
            if rng.random() < .5:
                a, b = b, a
            break
    else:
        a, b, n_rings, g = (2, "sq"), (1, "x10"), 10, 1.6
    return {"left": list(a), "right": list(b), "n_rings": n_rings,
            "target_s": float(rng.uniform(16, 22)), "hp_growth": g,
            "gap_half": float(rng.uniform(.30, .42)), "omega": float(rng.uniform(.8, 1.4)),
            "speed": float(rng.uniform(520, 680)), "layer_time": float(rng.uniform(2.4, 3.2)), "hue0": float(rng.random()),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([220.0, 246.9, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


def label(start, rule):
    return f"{hud.big(start)} ball{'s' if start != 1 else ''}", RULES[rule][1]


class Side:
    def __init__(self, cx, start, rule, P, rings, rng, pan):
        import copy
        self.cx, self.count, self.rule, self.pan, self.start = cx, start, rule, pan, start
        self.rings = copy.deepcopy(rings)                  # identical walls on both sides
        for ring in self.rings:
            ring.gap_half = 0.0
        self.hp = [1] * len(self.rings)                  # set by Sim (same for both sides)
        self.dmg = 0.0
        self.layer = 0
        self.arena = Arena(cx, 1010, self.rings, speed=P["speed"])
        self.rng, self.P = rng, P
        self.frags = Fragments()
        self.finish_t = None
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
    max_seconds = 60
    hold_seconds = 1.0
    voices = 3

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        rings = rainbow_rings(P["n_rings"], 55, 245, 0.0, P["omega"], rng, P["hue0"], 6.0)
        # each side gets its own ball-launch RNG with the same seed: no side is favoured
        seed = int(rng.integers(1 << 30))
        self.sides = [Side(270, P["left"][0], P["left"][1], P, rings, np.random.default_rng(seed), -0.7),
                      Side(810, P["right"][0], P["right"][1], P, rings, np.random.default_rng(seed), 0.7)]
        # Pacing (identical walls for both sides): pick one global strength so that the
        # *faster* side's expected finish is ~target seconds. Same numbers on both sides,
        # so this sets the video length, never the winner.
        unit = [P["hp_growth"] ** k for k in range(len(rings))]
        fast = min(expected_time(*P["left"], unit, len(rings), P["speed"]),
                   expected_time(*P["right"], unit, len(rings), P["speed"]))
        scale = P["target_s"] / max(fast, 1e-9)
        hp = [max(1, int(round(scale * u))) for u in unit]
        for S in self.sides:
            S.hp = list(hp)
        self.events, self.end_t, self.win = [], None, None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .05}

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def step(self, dt):
        P = self.P
        for si, S in enumerate(self.sides):
            if S.finish_t is not None:
                S.arena.step(dt, self.t, substeps=2)
                S.arena.keep(np.hypot(S.arena.p[:, 0] - S.cx, S.arena.p[:, 1] - 1010) < 700)
                S.frags.step(dt)
                continue
            n_vis = max(1, len(S.arena.p))
            weight = (S.count / n_vis) if S.count < 10 ** 300 else 1e300   # each drawn ball = count/n_vis balls
            hits = [info for kind, *info in S.arena.step(dt, self.t, substeps=4) if kind == "bounce"]
            if hits:
                S.dmg += len(hits) * weight
                k = min(len(hits), 3)
                for _ in range(k):
                    self.events.append({"t": self.t, "kind": "tick", "intensity": .3, "pan": S.pan,
                                        "pitch": scale_freq(8 + S.layer % 7, P["root"], P["scale"])})
            if S.dmg >= S.hp[S.layer]:                   # wall breaks (at most one per frame)
                ri, ring = S.arena.inner()
                S.frags.burst_ring(S.cx, 1010, ring.r, ring.color, 0.0, 0.0, self.rng, n=110)
                ring.alive = False
                S.dmg = 0.0
                S.layer += 1
                S.count = RULES[S.rule][0](S.count)
                S.spawn(S.vis_target() - len(S.arena.p))
                S.arena.r[:] = S.ball_r()
                self.events.append({"t": self.t, "kind": "pop", "intensity": .8, "pan": S.pan})
                self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "pan": S.pan, "intensity": .7,
                                    "pitch": scale_freq(5 + S.layer, P["root"], P["scale"])})
                if S.layer >= len(S.rings):
                    S.finish_t = self.t
                    self.events.append({"t": self.t, "kind": "whoosh", "intensity": .7, "pan": S.pan})
                    if self.win is None:            # first to break every wall wins...
                        self.win = si
                        self.end_t = self.t + 4.0       # ...but let the other side finish its run
                        self.payoff_at = self.t
                    else:
                        self.end_t = min(self.end_t, self.t + 2.0)
            S.frags.step(dt)
        if self.end_t is None and self.t >= self.max_seconds - self.hold_seconds - 0.5:
            self.win = self.winner()                     # time limit: furthest progress wins
            self.end_t = self.t

    def payoff(self):
        if getattr(self, "payoff_at", None) is None or self.win is None:
            return None
        S = self.sides[self.win]
        rule = RULES[S.rule][1]
        return f"{rule if rule[0] in 'x+' else rule.upper()} WINS!", self.payoff_at

    def quality(self):
        return self.win is not None and any(S.finish_t is not None for S in self.sides)

    def progress(self, S):
        if S.layer >= len(S.rings):
            return float(len(S.rings)) + 1 - (S.finish_t or 0) / 1e4
        return S.layer + min(1.0, S.dmg / S.hp[S.layer])

    def winner(self):
        if self.win is not None:
            return self.win
        a, b = self.sides
        return 0 if self.progress(a) >= self.progress(b) else 1

    def facts(self):
        a, b = self.sides
        return {"left_start": self.P["left"][0], "left_rule": RULES[self.P["left"][1]][1], "left_final": hud.big(a.count),
                "right_start": self.P["right"][0], "right_rule": RULES[self.P["right"][1]][1], "right_final": hud.big(b.count),
                "layers": self.P["n_rings"], "winner_side": "left" if self.winner() == 0 else "right"}

    def draw(self, c, t):
        c.line(540, 520, 540, 1500, 2, (1, 1, 1), alpha=.12)
        for S in self.sides:
            for k, ring in enumerate(S.rings):
                if ring.alive:
                    frac = 1.0 if k != S.layer else max(0.0, 1 - S.dmg / S.hp[k])
                    c.ring(S.cx, 1010, ring.r, ring.width * (0.3 + 0.7 * frac), ring.color,
                           gaps=[], glow=.3 + (0.5 * (1 - frac) if k == S.layer else 0))
            S.frags.draw(c, size=1.6)
            A = S.arena
            r = A.r[0] if len(A.r) else 4
            for k in range(len(A.p)):
                c.circle(A.p[k, 0], A.p[k, 1], r, (1, 1, 1), glow=.25 if len(A.p) < 60 else 0)
            name, rule = label(S.start, S.rule)
            c.text(name, S.cx, 1380, 44)
            c.text(rule + " every layer", S.cx, 1435, 34, color=(.7, .7, .75), bold=False)
            if S.layer < len(S.rings):
                left = max(0, math.ceil(S.hp[S.layer] - S.dmg))
                c.text(f"wall {S.layer + 1}/{len(S.rings)} - {hud.big(left)} hits", S.cx, 1490, 28,
                       color=(.6, .6, .66), bold=False)
            c.text(hud.big(S.count), S.cx, 1560, 60 if len(hud.big(S.count)) < 10 else 44)
        hud.title(c, "Which one wins?", 330, 70)
        if self.win is not None:
            w = self.win
            c.text("WINNER", self.sides[w].cx, 1660, 40, color=(1, .85, .3))
