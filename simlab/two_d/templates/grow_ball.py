"""Every bounce the ball grows (or the border shrinks) until the space is full."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.arena import Arena, Fragments, Ring
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "grow_ball"
CX, CY, R = 540, 1000, 440


def sample_params(rng):
    return {"mode": str(rng.choice(["grow", "grow", "shrink"])),
            "gravity": float(rng.choice([0, 1200, 1500])),
            "step_px": float(rng.uniform(2.2, 4.5)), "speed": float(rng.uniform(700, 950)),
            "r0": float(rng.uniform(14, 22)), "hue0": float(rng.random()),
            "rainbow_ball": bool(rng.random() < .6), "timbre": str(rng.choice(["mallet", "bell", "soft"])),
            "scale": str(rng.choice(["pentatonic", "major", "lydian"])), "root": float(rng.choice([130.8, 146.8, 164.8])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18", "#0d0710"]))}


class Sim:
    fps = 60
    max_seconds = 44
    hold_seconds = 0.9

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.ring = Ring(R, 0.0, 0.0, 0.0, hsv(P["hue0"] + .5, .25, 1), 7.0)
        self.arena = Arena(CX, CY, [self.ring], gravity=P["gravity"], speed=None if P["gravity"] else P["speed"])
        a = rng.uniform(0, 2 * math.pi)
        self.arena.add_balls([CX, CY - 150], np.array([math.cos(a), math.sin(a)]) * P["speed"] * (.5 if P["gravity"] else 1),
                             P["r0"], hsv(P["hue0"], .8))
        self.bounces, self.events, self.end_t = 0, [], None
        self.frags = Fragments()
        self.hist = []
        self.bed = {"root": P["root"], "scale": P["scale"], "level": .045}
        # calibrate step so the fill completes in ~40 s
        self.fill = 0.0
        self.pace = 0.8
        self.last_hit = -1.0

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def ratio(self):
        if self.P["mode"] == "shrink":
            lo = self.arena.r[0] + self.ring.width
            return float(np.clip((R - self.ring.r) / (R - lo), 0, 1))
        return min(1.0, (self.arena.r[0] / (self.ring.r - self.ring.width / 2)) ** 2)

    def step(self, dt):
        P, A = self.P, self.arena
        if self.end_t is not None:
            self.frags.step(dt)
            return
        # adaptive pacing: steer the growth per bounce so the fill lands at ~29 s
        target = np.clip((self.t - 1.5) / 27.0, 0, 1)
        for kind, *info in A.step(dt, self.t):
            if kind != "bounce":
                continue
            i, sp, ang = info
            if self.t - self.last_hit < 0.12:      # a resting / rattling ball must not grow in bursts
                continue
            self.last_hit = self.t
            self.bounces += 1
            self.pace = float(np.clip(self.pace * (1.05 if self.ratio() < target else 0.95), 0.3, 4.0))
            pace = self.pace
            if P["mode"] == "grow":
                A.r[0] = min(A.r[0] + min(P["step_px"] * pace, 16.0), self.ring.r - self.ring.width / 2 - 1)
            else:
                self.ring.r = max(A.r[0] + self.ring.width, self.ring.r - min(P["step_px"] * pace * 0.6, 12.0))
            if P["rainbow_ball"]:
                A.col[0] = hsv(P["hue0"] + self.bounces * .02, .8)
            f = self.ratio()
            self.events.append({"t": self.t, "kind": "note", "timbre": P["timbre"], "intensity": .5 + .5 * f,
                                "pitch": scale_freq(int(f * 14) + [0, 2, 4][self.bounces % 3], P["root"] * 2, P["scale"]),
                                "pan": math.cos(ang) * .6})
            if f > 0.985:
                self.end_t = self.t + 1.2
                self.payoff_at = self.t
                self.frags.burst_point(CX, CY, A.col[0], self.rng, n=900, speed=1100)
                self.events.append({"t": self.t, "kind": "shatter", "intensity": 1})
                self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": 1,
                                    "pitch": scale_freq(14, P["root"], P["scale"])})
                break
        self.hist.append((A.p[0].copy(), A.r[0], A.col[0].copy()))
        del self.hist[:-8]

    def quality(self):
        return getattr(self, "payoff_at", None) is not None

    def payoff(self):
        if getattr(self, "payoff_at", None) is None:
            return None
        return ("FILLED!" if self.P["mode"] == "grow" else "NO ROOM LEFT!"), self.payoff_at

    def facts(self):
        return {"mode": self.P["mode"], "bounces": self.bounces, "filled": round(self.ratio() * 100, 1),
                "gravity": bool(self.P["gravity"])}

    def draw(self, c, t):
        A, P = self.arena, self.P
        c.ring(CX, CY, self.ring.r, self.ring.width, self.ring.color, glow=.4)
        if self.end_t is None:
            for j, (q, r, col) in enumerate(self.hist[:-1]):
                c.circle(q[0], q[1], r, col, alpha=.08 * (j + 1))
            c.circle(A.p[0, 0], A.p[0, 1], A.r[0], A.col[0], glow=.35)
        self.frags.draw(c, 5.0)
        hud.title(c, "Every bounce the ball gets bigger" if P["mode"] == "grow" else "Every bounce the circle shrinks", 300, 58)
        c.text(f"{self.bounces}", 540, 1640, 110)
        c.text("bounces", 540, 1725, 40, color=(.7, .7, .75), bold=False)
