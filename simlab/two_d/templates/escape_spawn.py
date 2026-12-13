"""Every escape = 2 new balls. Balls bounce inside a spinning ring with one gap; each ball that
slips out falls away and two new balls are born in the centre, so the crowd grows
exponentially until it reaches the target count (the payoff)."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d import hud
from simlab.two_d.canvas import hsv

NAME = "escape_spawn"
CX, CY = 540, 1000
VIS_CAP = 1200


def sample_params(rng):
    return {
        "target": int(rng.choice([100, 200, 300, 500, 1000])),
        "R": float(rng.uniform(400, 470)),
        "gap_half": float(rng.uniform(0.22, 0.34)),
        "omega": float(rng.uniform(0.6, 1.3)) * float(rng.choice([-1, 1])),
        "speed": float(rng.uniform(520, 720)),
        "ball_r": float(rng.uniform(7, 10)),
        "target_s": float(rng.uniform(20, 26)),
        "hue0": float(rng.random()),
        "timbre": str(rng.choice(["mallet", "bell", "glass"])),
        "scale": str(rng.choice(["pentatonic", "lydian", "major"])),
        "root": float(rng.choice([196.0, 220.0, 246.9])),
        "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18", "#0d0710"])),
    }


class Sim:
    fps = 60
    max_seconds = 40
    hold_seconds = 1.0
    voices = 4

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.col = np.zeros((0, 3), np.float32)
        self.out_p = np.zeros((0, 2))          # escaped balls, falling away
        self.out_v = np.zeros((0, 2))
        self.out_c = np.zeros((0, 3), np.float32)
        self.gap_half = P["gap_half"]
        self.escapes = 0
        self.born = 0
        self.events, self.end_t, self.payoff_at = [], None, None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .045}
        self._spawn(1)

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    @property
    def count(self):
        return len(self.p)

    def gap_angle(self, t):
        return self.P["omega"] * t

    def _spawn(self, k):
        k = min(k, VIS_CAP - len(self.p))
        if k <= 0:
            return
        a = self.rng.uniform(0, 2 * math.pi, k)
        v = np.stack([np.cos(a), np.sin(a)], 1) * self.P["speed"]
        p = np.stack([CX + self.rng.normal(0, 3, k), CY + self.rng.normal(0, 3, k)], 1)
        c = np.array([hsv(self.P["hue0"] + 0.07 * ((self.born + j) % 12), .75) for j in range(k)], np.float32)
        self.p, self.v, self.col = np.vstack([self.p, p]), np.vstack([self.v, v]), np.vstack([self.col, c])
        self.born += k

    def step(self, dt):
        P = self.P
        r, R = P["ball_r"], P["R"]
        subs = 6
        h = dt / subs
        for s in range(subs):
            ts = self.t + s * h
            if not len(self.p):
                break
            self.p += self.v * h
            rel = self.p - (CX, CY)
            dist = np.hypot(rel[:, 0], rel[:, 1]) + 1e-9
            hit = np.nonzero(dist > R - 4 - r)[0]
            if not len(hit):
                continue
            ang = np.arctan2(rel[hit, 1], rel[hit, 0])
            diff = np.abs((ang - self.gap_angle(ts) + np.pi) % (2 * np.pi) - np.pi)
            open_ = (diff < self.gap_half - r / R) & (self.end_t is None)     # sealed after the payoff
            esc, bounce = hit[open_], hit[~open_]
            if len(bounce):
                n = rel[bounce] / dist[bounce, None]
                vn = (self.v[bounce] * n).sum(1)
                out = vn > 0
                self.v[bounce] -= (2 * np.where(out, vn, 0))[:, None] * n
                self.p[bounce] = (CX, CY) + n * (R - 4 - r - 0.01)
                if out.any() and self.end_t is None:
                    # a few ticks only: with hundreds of balls every bounce would be noise
                    for i in bounce[out][: max(1, 3 if self.count < 30 else 1)]:
                        if self.rng.random() < min(1.0, 8.0 / self.count):
                            self.events.append({"t": ts, "kind": "tick", "intensity": .35,
                                                "pitch": scale_freq(int(self.rng.integers(6, 12)), P["root"], P["scale"]),
                                                "pan": float((self.p[i, 0] - CX) / 600)})
            if len(esc):
                keep = np.ones(len(self.p), bool)
                keep[esc] = False
                self.out_p = np.vstack([self.out_p, self.p[esc]])
                self.out_v = np.vstack([self.out_v, self.v[esc]])
                self.out_c = np.vstack([self.out_c, self.col[esc]])
                self.p, self.v, self.col = self.p[keep], self.v[keep], self.col[keep]
                for i in range(len(esc)):
                    self.escapes += 1
                    if self.escapes <= 40 or self.rng.random() < 40 / self.escapes:
                        self.events.append({"t": ts, "kind": "note", "timbre": P["timbre"], "intensity": .65,
                                            "pitch": scale_freq(5 + int(math.log2(self.escapes + 1) * 2), P["root"], P["scale"])})
                self._spawn(min(2 * len(esc), P["target"] - self.count))    # land exactly on the goal
                if self.count >= P["target"]:
                    self.payoff_at = ts
                    self.end_t = ts + 1.1
                    self.events.append({"t": ts, "kind": "shatter", "intensity": .6})
        # pacing: steer the gap so the crowd grows on an exponential curve that reaches the
        # target at ~target_s seconds (the rule decides nothing: every escape still makes two)
        if self.end_t is None and self.t > 1.0:
            want = math.exp(math.log(P["target"]) * min(1.0, self.t / P["target_s"]))
            f = 1 + 0.5 * dt * (1 if self.count < want else -1)
            self.gap_half = float(np.clip(self.gap_half * f, 0.12, 1.1))
        if self.end_t is not None:                     # the gap closes: the goal count stays on screen
            self.gap_half *= max(0.0, 1 - 6 * dt)
        if len(self.out_p):
            self.out_v[:, 1] += 1500 * dt
            self.out_p += self.out_v * dt
            on = (self.out_p[:, 1] < 2000) & (np.abs(self.out_p[:, 0] - CX) < 700)
            self.out_p, self.out_v, self.out_c = self.out_p[on], self.out_v[on], self.out_c[on]

    def quality(self):
        return self.payoff_at is not None and 10 <= self.payoff_at <= 34

    def payoff(self):
        return None if self.payoff_at is None else (f"{hud.big(self.P['target'])} BALLS!", self.payoff_at)

    def facts(self):
        return {"target": self.P["target"], "escapes": self.escapes, "balls": self.count}

    def draw(self, c, t):
        P = self.P
        c.ring(CX, CY, P["R"], 8, hsv(P["hue0"] + .5, .55), gaps=[(self.gap_angle(t), self.gap_half)], glow=.4)
        r = P["ball_r"] * (1.0 if self.count < 200 else 0.8 if self.count < 600 else 0.65)
        for k in range(len(self.out_p)):
            c.circle(self.out_p[k, 0], self.out_p[k, 1], r, self.out_c[k], alpha=.55)
        glow = .35 if self.count < 80 else 0.0
        for k in range(len(self.p)):
            c.circle(self.p[k, 0], self.p[k, 1], r, self.col[k], glow=glow)
        hud.title(c, "Every escape = 2 new balls", 300, 62)
        c.text(hud.big(self.count), 540, 1640, 120)
        c.text(f"balls  -  goal {hud.big(P['target'])}", 540, 1730, 40, color=(.7, .7, .75), bold=False)
