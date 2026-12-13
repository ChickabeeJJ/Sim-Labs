"""Colour war: 2-4 balls bounce around a circle (and off each other), painting the floor in
their own colour and over each other's paint. When the clock runs out, the colour that owns
the most area wins. Nothing is scripted: the winner comes out of the physics."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d import hud
from simlab.two_d.arena import Arena, Ring

NAME = "colour_war"
CX, CY = 540, 980
R = 440
CELL = 4                                   # paint grid resolution (px)
COLOURS = [("Red", (1.0, .25, .28)), ("Blue", (.25, .55, 1.0)), ("Green", (.3, .9, .4)),
           ("Yellow", (1.0, .85, .2)), ("Purple", (.72, .38, 1.0)), ("Orange", (1.0, .55, .15))]


def sample_params(rng):
    n = int(rng.choice([2, 3, 3, 4]))
    idx = sorted(int(i) for i in rng.choice(len(COLOURS), n, replace=False))
    return {"n": n, "colours": idx, "duration": float(rng.uniform(22, 27)),
            "speed": float(rng.uniform(650, 850)), "ball_r": float(rng.uniform(26, 36)),
            "brush": float(rng.uniform(1.0, 1.35)),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([196.0, 220.0, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


class Sim:
    fps = 60
    max_seconds = 34
    hold_seconds = 1.6
    voices = 4

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.names = [COLOURS[i][0] for i in P["colours"]]
        self.cols = np.array([COLOURS[i][1] for i in P["colours"]], np.float32)
        ring = Ring(R, 0.0, 0.0, 0.0, (.9, .9, .95), width=8)
        self.arena = Arena(CX, CY, [ring], speed=P["speed"], collide_balls=True)
        n = P["n"]
        for k in range(n):                         # start evenly around the centre, aimed outwards
            a = 2 * math.pi * k / n + rng.uniform(-.3, .3)
            p = (CX + math.cos(a) * 140, CY + math.sin(a) * 140)
            b = a + rng.uniform(-1.2, 1.2)
            self.arena.add_balls(p, np.array([math.cos(b), math.sin(b)]) * P["speed"], P["ball_r"], self.cols[k])
        g = 2 * R // CELL + 2
        self.g0x, self.g0y = CX - R - CELL, CY - R - CELL
        yy, xx = np.mgrid[0:g, 0:g]
        cx, cy = (xx + .5) * CELL + self.g0x, (yy + .5) * CELL + self.g0y
        self.inside = (cx - CX) ** 2 + (cy - CY) ** 2 < (R - 4) ** 2
        self.owner = np.full((g, g), -1, np.int16)
        self.cx, self.cy = cx, cy
        self.events, self.end_t, self.payoff_at, self.win = [], None, None, None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .05}
        self.shares = np.zeros(n)

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def _paint(self):
        A, rr = self.arena, self.P["ball_r"] * self.P["brush"]
        for k in range(len(A.p)):
            x, y = A.p[k]
            i0, i1 = max(0, int((y - rr - self.g0y) // CELL)), min(self.owner.shape[0], int((y + rr - self.g0y) // CELL) + 2)
            j0, j1 = max(0, int((x - rr - self.g0x) // CELL)), min(self.owner.shape[1], int((x + rr - self.g0x) // CELL) + 2)
            m = ((self.cx[i0:i1, j0:j1] - x) ** 2 + (self.cy[i0:i1, j0:j1] - y) ** 2 < rr * rr) & self.inside[i0:i1, j0:j1]
            self.owner[i0:i1, j0:j1][m] = k

    def step(self, dt):
        P, A = self.P, self.arena
        if self.end_t is None:
            for kind, i, sp, _ in A.step(dt, self.t, substeps=6):
                if kind == "bounce":
                    self.events.append({"t": self.t, "kind": "note", "timbre": "mallet", "intensity": .55,
                                        "pitch": scale_freq(3 + 2 * i + int(self.t / 6), P["root"], P["scale"]),
                                        "pan": float((A.p[i, 0] - CX) / 600)})
                elif kind == "ballhit":
                    self.events.append({"t": self.t, "kind": "pop", "intensity": .5})
            self._paint()
        tot = int(self.inside.sum())
        self.shares = np.array([np.count_nonzero(self.owner == k) / tot for k in range(P["n"])])
        if self.end_t is None and self.t >= P["duration"]:
            order = np.argsort(-self.shares)
            self.win = None if self.shares[order[0]] - self.shares[order[1]] < 0.001 else int(order[0])
            self.payoff_at = self.t
            self.end_t = self.t + 0.6
            self.events.append({"t": self.t, "kind": "whoosh", "intensity": .6})
        # last 5 seconds: a tick every second (the countdown)
        left = P["duration"] - self.t
        if 0 < left <= 5 and int(left + dt) != int(left):
            self.events.append({"t": self.t, "kind": "tick", "intensity": .8, "pitch": 1600.0})

    def quality(self):
        # a real contest: every colour holds ground, and the race is not a wipe-out
        s = sorted(self.shares, reverse=True)
        return self.payoff_at is not None and s[-1] > 0.05 and s[0] < 0.75

    def payoff(self):
        if self.payoff_at is None:
            return None
        return (f"{self.names[self.win].upper()} WINS!" if self.win is not None else "IT'S A TIE!"), self.payoff_at

    def facts(self):
        return {"colours": self.names, "n": self.P["n"], "seconds": round(self.P["duration"]),
                "winner": self.names[self.win] if self.win is not None else None,
                "winner_share": round(float(self.shares.max()) * 100, 1)}

    def draw(self, c, t):
        A, P = self.arena, self.P
        # paint layer: palette lookup on the grid, upscaled into the canvas
        g = self.owner
        pal = np.vstack([self.cols * 0.62, np.zeros((1, 3), np.float32)])
        img = pal[np.where(g >= 0, g, len(self.cols))]
        img = np.repeat(np.repeat(img, CELL, 0), CELL, 1)
        y0, x0 = int(self.g0y), int(self.g0x)
        h, w = img.shape[:2]
        reg = c.img[y0:y0 + h, x0:x0 + w]
        m = np.repeat(np.repeat(g >= 0, CELL, 0), CELL, 1)[: reg.shape[0], : reg.shape[1]]
        reg[m] = img[: reg.shape[0], : reg.shape[1]][m]
        c.ring(CX, CY, R, 8, (.92, .92, .96), glow=.25)
        for k in range(len(A.p)):
            c.circle(A.p[k, 0], A.p[k, 1], A.r[k] + 3, (1, 1, 1))
            c.circle(A.p[k, 0], A.p[k, 1], A.r[k], self.cols[k], glow=.5)
        hud.title(c, "Which colour wins?", 300, 72)
        left = max(0.0, P["duration"] - t)
        c.text(f"0:{int(math.ceil(left)):02d}", 540, 1530, 64, color=(1, .4, .35) if left <= 5 else (1, 1, 1))
        n = P["n"]
        for k in range(n):
            x = 540 + (k - (n - 1) / 2) * 250
            c.circle(x - 62, 1640, 16, self.cols[k])
            c.text(f"{self.shares[k] * 100:.1f}%", x - 36, 1640, 46, anchor="lm")
