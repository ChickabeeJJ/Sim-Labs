"""Rainbow particles fired from one focus of an ellipse all reflect into the
other focus at the same instant (path length F1->wall->F2 = 2a). Exact
event-driven reflections, so the convergence is mathematically perfect."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "ellipse_foci"
CX, CY = 540, 1010


def sample_params(rng):
    return {"mode": str(rng.choice(["focus", "focus", "both", "center", "offset"])),
            "ax": float(rng.uniform(400, 470)), "ay": float(rng.uniform(560, 720)),
            "n": int(rng.choice([2000, 3000, 4000])), "speed": float(rng.uniform(380, 520)),
            "hue0": float(rng.random()), "hue_span": float(rng.choice([1.0, 1.0, .5])),
            "trail_keep": float(rng.uniform(.86, .93)), "pulses": int(rng.choice([3, 4, 5])),
            "scale": str(rng.choice(["lydian", "pentatonic", "major"])), "root": float(rng.choice([130.8, 146.8, 174.6])),
            "bg": str(rng.choice(["#05060a", "#07080c", "#050a18"]))}


class Sim:
    fps = 60
    max_seconds = 44
    hold_seconds = 0.0
    use_trails = True
    glow_gain = 1.1

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.trail_keep = P["trail_keep"]
        self.ax, self.ay = P["ax"], P["ay"]
        self.c = math.sqrt(self.ay ** 2 - self.ax ** 2)
        self.f1 = np.array([0.0, -self.c])
        self.f2 = np.array([0.0, self.c])
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.col = np.zeros((0, 3), np.float32)
        self.events = []
        gap = (self.max_seconds - 6) / P["pulses"]
        self.emit_times = [0.6 + k * gap for k in range(P["pulses"])]
        self.life = np.zeros(0)
        self.emitted = 0
        self.conv = []
        self.bed = {"root": P["root"], "scale": P["scale"], "level": .07}
        self.hits_acc = 0.0
        self.done = False

    def emit(self, src, hue_shift=0.0):
        P, n = self.P, self.P["n"]
        a = np.linspace(0, 2 * np.pi, n, endpoint=False) + self.rng.uniform(0, .01)
        self.p = np.vstack([self.p, np.repeat([src], n, 0)])
        self.v = np.vstack([self.v, np.stack([np.cos(a), np.sin(a)], 1) * P["speed"]])
        hues = P["hue0"] + hue_shift + P["hue_span"] * a / (2 * np.pi)
        cols = np.array([hsv(h, .78, 1) for h in hues], np.float32)
        self.col = np.vstack([self.col, cols])
        self.life = np.concatenate([self.life, np.zeros(n)])
        self.events.append({"t": self.t, "kind": "whoosh", "intensity": .5})
        self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": .8,
                            "pitch": scale_freq(7 + self.emitted * 2, P["root"], P["scale"])})
        if P["mode"] in ("focus", "both"):
            # analytic convergence times at the opposite focus, then back
            T = 2 * self.ay / P["speed"]
            life = (self.max_seconds - 6) / P["pulses"] * 1.6
            self.conv += [self.t + T * k for k in range(1, int(life / T) + 1)]

    def step(self, dt):
        P = self.P
        while self.emitted < len(self.emit_times) and self.t >= self.emit_times[self.emitted]:
            m = P["mode"]
            if m == "focus":
                self.emit(self.f1 if self.emitted % 2 == 0 else self.f2, 0.17 * self.emitted)
            elif m == "both":
                self.emit(self.f1)
                self.emit(self.f2, .5)
            elif m == "center":
                self.emit(np.array([0.0, 0.0]))
            else:
                self.emit(np.array([self.ax * .35, -self.c * .4]))
            self.emitted += 1
        for tc in [x for x in self.conv if self.t <= x < self.t + dt]:
            self.events.append({"t": tc, "kind": "note", "timbre": "bell", "intensity": 1,
                                "pitch": scale_freq(12 + int(tc) % 3, P["root"], P["scale"])})
            self.events.append({"t": tc, "kind": "glass", "intensity": .6, "pitch": scale_freq(19, P["root"], P["scale"])})
        if not len(self.p):
            return
        # each pulse lives ~1.6 pulse-gaps then fades out, so new pulses read clearly
        self.life += dt
        keep = self.life < (self.max_seconds - 6) / P["pulses"] * 1.6
        self.p, self.v, self.col, self.life = self.p[keep], self.v[keep], self.col[keep], self.life[keep]
        if not len(self.p):
            return
        # exact reflection inside x^2/ax^2 + y^2/ay^2 = 1
        rem = np.full(len(self.p), dt)
        hits = 0
        for _ in range(3):
            A = (self.v[:, 0] / self.ax) ** 2 + (self.v[:, 1] / self.ay) ** 2
            B = 2 * (self.p[:, 0] * self.v[:, 0] / self.ax ** 2 + self.p[:, 1] * self.v[:, 1] / self.ay ** 2)
            C = (self.p[:, 0] / self.ax) ** 2 + (self.p[:, 1] / self.ay) ** 2 - 1
            disc = np.maximum(B * B - 4 * A * C, 0)
            th = (-B + np.sqrt(disc)) / (2 * A + 1e-12)
            m = (th < rem) & (rem > 0)
            adv = np.where(m, np.maximum(th, 0), rem)
            self.p += self.v * adv[:, None]
            rem -= adv
            if not m.any():
                break
            hits += int(m.sum())
            nx, ny = self.p[m, 0] / self.ax ** 2, self.p[m, 1] / self.ay ** 2
            nn = np.hypot(nx, ny)
            nx, ny = nx / nn, ny / nn
            vn = self.v[m, 0] * nx + self.v[m, 1] * ny
            self.v[m, 0] -= 2 * vn * nx
            self.v[m, 1] -= 2 * vn * ny
            # nudge inside to avoid re-hitting the same point
            self.p[m] -= np.stack([nx, ny], 1) * 1e-6
        self.hits_acc += hits / max(1, len(self.p))
        if self.hits_acc > .04:
            self.events.append({"t": self.t, "kind": "glass", "intensity": min(1, .2 + self.hits_acc),
                                "pitch": float(self.rng.choice([scale_freq(s, P["root"] * 4, P["scale"]) for s in range(5)]))})
            self.hits_acc = 0

    def facts(self):
        return {"mode": self.P["mode"], "particles": self.P["n"] * (2 if self.P["mode"] == "both" else 1) * self.P["pulses"]}

    def draw(self, c, t):
        P = self.P
        c.ellipse_outline(CX, CY, self.ax, self.ay, 4, (.92, .94, 1), glow=.6)
        for f in (self.f1, self.f2):
            c.circle(CX + f[0], CY + f[1], 6, (1, 1, 1), alpha=.8)
        if len(self.p):
            x, y = self.p[:, 0] + CX, self.p[:, 1] + CY
            fade = np.clip(((self.max_seconds - 6) / self.P["pulses"] * 1.6 - self.life) / 1.5, 0, 1)[:, None]
            c.splat(x, y, self.col * .55 * fade, target="trail")
            c.splat(x, y, self.col * fade, glow=.08)
        hud.title(c, {"focus": "Every particle meets at the same point",
                      "both": "Two foci, one ellipse",
                      "center": "Light from the centre of an ellipse",
                      "offset": "What if it's not the focus?"}[P["mode"]], 170, 52)
