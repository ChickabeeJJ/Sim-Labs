"""One ball paints the circle as it bounces until 100% is covered.
Each post uses one twist, applied on every hit in clearly visible steps:
grow (ball gets bigger), split (ball duplicates), speed (ball gets faster).
Light gravity keeps the paths from repeating."""
import math

import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d.arena import Arena, Ring
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "paint_ball"
CX, CY, R = 540, 1000, 430
G = 8  # coverage grid cell (px)


def sample_params(rng):
    return {"mode": str(rng.choice(["grow", "split", "speed"])), "r0": float(rng.uniform(15, 19)),
            "gravity_frac": float(rng.uniform(0.6, 0.85)), "speed": float(rng.uniform(650, 800)),
            "hue0": float(rng.random()), "hue_step": float(rng.uniform(.02, .03)),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([196.0, 220.0, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


class Sim:
    fps = 60
    max_seconds = 90
    hold_seconds = 1.5

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.mode = P["mode"]
        self.ring = Ring(R, 0, 0, 0, (.92, .94, 1), 6.0)   # collision edge at R-3
        # light gravity, scaled so the ball always has the energy to reach the top of the circle
        g = P.get("gravity_frac", 0.4) * (P["speed"] * (0.6 if self.mode == "split" else 1.0)) ** 2 / (4 * R)
        self.arena = Arena(CX, CY, [self.ring], gravity=g, speed=None)
        a = rng.uniform(-2.6, -0.5)
        r0 = {"grow": P["r0"], "split": P["r0"] * 0.3, "speed": P["r0"] * 3.0}[self.mode]
        v0 = P["speed"] * (0.6 if self.mode == "split" else 1.0)
        self.arena.add_balls([CX + rng.uniform(-80, 80), CY - 120], np.array([math.cos(a), math.sin(a)]) * v0,
                             r0, hsv(P["hue0"], .8))
        self.hue = [P["hue0"]]
        # pixel-exact coverage: every visible pixel inside the ring must be painted
        pyy, pxx = np.mgrid[0:1920, 0:1080]
        d2 = (pxx + .5 - CX) ** 2 + (pyy + .5 - CY) ** 2
        # the drawn ring is 24 px wide (inner edge R-12) and overlaps the last 9 px the ball reaches,
        # so the visible area can genuinely be painted edge to edge
        self.clip = d2 < (R - 15) ** 2
        self.target = self.clip
        self.n_inside = int(self.target.sum())
        self.painted = np.zeros((1920, 1080), bool)
        self.n_left = self.n_inside
        self.paint = None
        self.events, self.end_t = [], None
        self.hits = 0
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .05}
        self.prev = self.arena.p.copy()
        self.stroke = []

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def coverage(self):
        return 1.0 - self.n_left / self.n_inside

    def _on_hit(self, i, ang):
        A, P = self.arena, self.P
        self.hits += 1
        # slightly rough wall (+-3 deg) so paths never lock into a repeating star
        jw = 0.16 if self.mode == "speed" else 0.05
        j = self.rng.uniform(-jw, jw)
        cj, sj = math.cos(j), math.sin(j)
        vx, vy = A.v[i]
        A.v[i] = (cj * vx - sj * vy, sj * vx + cj * vy)
        self.hue[i] += P["hue_step"]
        A.col[i] = hsv(self.hue[i], .8)
        if self.mode == "grow":
            A.r[i] = min(A.r[i] * 1.06 + 2.5, R * 0.62)          # clearly visible growth every hit
        elif self.mode == "speed":
            sp = math.hypot(*A.v[i])
            A.v[i] *= min(1.3, 4200 / max(sp, 1))                 # +30% per hit (capped)
        elif self.mode == "split" and len(A.p) < 128:
            # the copy launches back into the circle in a fresh direction (inward +-55 deg)
            inward = math.atan2(CY - A.p[i, 1], CX - A.p[i, 0]) + self.rng.uniform(-0.95, 0.95)
            sp = math.hypot(*A.v[i])
            A.add_balls(A.p[i], np.array([math.cos(inward), math.sin(inward)]) * sp, A.r[i], hsv(self.hue[i] + .04, .8))
            self.hue.append(self.hue[i] + .04)
            self.prev = np.vstack([self.prev, A.p[i:i + 1]])
        # keep every ball fully inside after it grows
        lim = self.ring.r - self.ring.width / 2 - A.r[i]
        d = math.hypot(A.p[i, 0] - CX, A.p[i, 1] - CY)
        if d > lim:
            A.p[i] = np.array([CX, CY]) + (A.p[i] - (CX, CY)) * (lim - .5) / d
        f = self.coverage()
        self.events.append({"t": self.t, "kind": "note", "timbre": "soft", "intensity": .55,
                            "pitch": scale_freq(int(f * 12) + self.hits % 3, P["root"], P["scale"]),
                            "pan": math.cos(ang) * .6, "gain": .8 if self.mode == "split" else 1.0})
        if self.mode == "split" and len(A.p) > 8 and self.rng.random() > 8 / len(A.p):
            self.events.pop()  # keep the soundtrack musical when there are many balls

    def step(self, dt):
        A = self.arena
        if self.end_t is not None:
            return
        self.prev = A.p.copy()
        for kind, *info in A.step(dt, self.t):
            if kind == "bounce":
                self._on_hit(info[0], info[2])
        # fallback only if a run stalls late (keeps the guarantee of reaching 100%)
        # only the 'grow' twist ever changes ball size
        if self.mode == "grow" and self.t > 28:
            A.r[:] = np.minimum(A.r + 9 * dt, R * 0.8)
        self.stroke = []
        for i in range(len(A.p)):
            for f in np.linspace(0, 1, 5 if len(A.p) < 48 else 2):
                q = self.prev[i] + (A.p[i] - self.prev[i]) * f
                self.stroke.append((q[0], q[1], A.r[i], A.col[i].copy()))
                rr = A.r[i]
                y0, y1 = max(0, int(q[1] - rr)), min(1920, int(q[1] + rr) + 2)
                x0, x1 = max(0, int(q[0] - rr)), min(1080, int(q[0] + rr) + 2)
                yy, xx = np.mgrid[y0:y1, x0:x1]
                m = (xx + .5 - q[0]) ** 2 + (yy + .5 - q[1]) ** 2 < rr * rr
                sub = self.painted[y0:y1, x0:x1]
                new = m & ~sub & self.target[y0:y1, x0:x1]
                self.n_left -= int(new.sum())
                sub |= m
        if self.n_left <= 0 and self.end_t is None:
            self.end_t = self.t + 0.4
            self.payoff_at = self.t
            self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": 1,
                                "pitch": scale_freq(12, self.P["root"], self.P["scale"])})
            self.events.append({"t": self.t + .05, "kind": "shatter", "intensity": .5})

    def payoff(self):
        if getattr(self, "payoff_at", None) is None:
            return None
        return "100% PAINTED!", self.payoff_at

    def quality(self):
        return self.end_t is not None and 12 < self.t < 75

    def facts(self):
        return {"balls": len(self.arena.p), "mode": self.mode, "bounces": self.hits,
                "covered": round(self.coverage() * 100, 1), "final_radius": round(float(self.arena.r.max()), 1)}

    def draw(self, c, t):
        A = self.arena
        if self.paint is None:
            self.paint = np.zeros_like(c.img)
        for (x, y, r, col) in self.stroke:
            c.circle(x, y, r + 0.6, col * 0.62, layer=self.paint)
        self.paint[~self.clip] = 0
        mask = self.paint.any(axis=2)
        c.img[mask] = self.paint[mask]
        c.ring(CX, CY, R, 30, (.92, .94, 1), glow=.25)
        if self.end_t is None:
            for i in range(len(A.p)):
                c.circle(A.p[i, 0], A.p[i, 1], A.r[i] + 2.5, (1, 1, 1))
                c.circle(A.p[i, 0], A.p[i, 1], A.r[i], A.col[i])
        hud.title(c, {"grow": "Every hit, the ball gets bigger", "split": "Every hit, the ball duplicates",
                      "speed": "Every hit, the ball gets faster"}[self.mode], 280, 56)
        c.text("Can it paint the whole circle?", 540, 380, 38, color=(.75, .75, .8), bold=False)
        pct = self.coverage() * 100
        c.text("100%" if self.n_left <= 0 else f"{min(pct, 99.9):.1f}%", 540, 1640, 110)
        c.text("painted", 540, 1725, 40, color=(.7, .7, .75), bold=False)
