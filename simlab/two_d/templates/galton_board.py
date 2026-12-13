"""Galton board: balls bounce left/right through peg rows and pile up into a
bell curve. Motion between pegs follows true ballistic arcs under gravity."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hsv
from simlab.two_d import hud

NAME = "galton_board"
GRAV = 2600.0


def sample_params(rng):
    return {"rows": int(rng.choice([10, 11, 12])), "balls": int(rng.choice([400, 600, 800, 1000])),
            "rate": float(rng.uniform(24, 34)), "bias": float(rng.choice([.5, .5, .5, .6])),
            "hue0": float(rng.random()), "color_by": str(rng.choice(["bin", "time", "white"])),
            "scale": str(rng.choice(["pentatonic", "major"])), "root": float(rng.choice([220.0, 261.6])),
            "bg": str(rng.choice(["#07080c", "#0b0b10", "#050a18"]))}


class Sim:
    fps = 60
    max_seconds = 58
    hold_seconds = 1.4
    voices = 3

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.rows = P["rows"]
        self.dx = 62.0
        self.dy = 54.0
        self.top = 470.0
        self.peg_r = 5.0
        self.ball_r = 6.0
        nb = self.rows + 1
        self.bin_w = self.dx
        self.bins_x = 540 + (np.arange(nb) - self.rows / 2) * self.dx
        self.bin_floor = 1690.0
        self.bin_top = self.top + self.rows * self.dy + 40
        self.counts = np.zeros(nb, int)
        self.balls = []      # dicts: path (list of x per row), spawn t, bin, landed y
        self.landed = []     # (x, y, color)
        self.spawned = 0
        self.events, self.end_t = [], None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .04}
        self.hop_t = math.sqrt(2 * self.dy / GRAV) * 1.25  # time to fall one row with a small hop
        per_col = int((self.bin_floor - self.bin_top) / (self.ball_r * 1.75))
        self.per_col = max(per_col, 5)
        self.stack_cols = max(1, int((self.bin_w - 6) // (self.ball_r * 2)))
        cap = self.per_col * self.stack_cols
        n, p = self.rows, P["bias"]
        peak = max(math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1))
        self.cap = cap
        self.max_balls = int(min(P["balls"], 0.8 * cap / peak))

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def peg_x(self, row, k):
        return 540 + (k - row / 2) * self.dx

    def spawn(self):
        k = 0
        xs = [540.0]
        for row in range(self.rows):
            k += 1 if self.rng.random() < self.P["bias"] else 0
            xs.append(540 + (k - (row + 1) / 2) * self.dx)
        col = {"bin": hsv(self.P["hue0"] + .7 * k / self.rows, .75), "time": hsv(self.P["hue0"] + self.spawned * .0015, .75),
               "white": np.array([.95, .95, 1], np.float32)}[self.P["color_by"]]
        self.balls.append({"xs": xs, "t0": self.t, "bin": k, "col": col, "row": -1})
        self.spawned += 1

    def ball_pos(self, b, t):
        u = (t - b["t0"]) / self.hop_t
        row = int(u)
        f = u - row
        if row < self.rows:
            x0, x1 = b["xs"][row], b["xs"][row + 1]
            y0 = self.top + row * self.dy - self.peg_r - self.ball_r
            # ballistic arc: small upward bounce then fall one row (exact parabola in time)
            tt = f * self.hop_t
            vy0 = -(self.dy * 0.0 + 0.5 * GRAV * self.hop_t ** 2 - self.dy) / self.hop_t
            y = y0 + vy0 * tt + 0.5 * GRAV * tt * tt
            x = x0 + (x1 - x0) * f
            return x, y, row
        # free fall into bin
        tt = (u - self.rows) * self.hop_t
        x = b["xs"][-1]
        y = self.top + self.rows * self.dy - self.peg_r - self.ball_r + 300 * tt + 0.5 * GRAV * tt * tt
        return x, y, self.rows

    def slot_y(self, k):
        n = min(self.counts[k], self.cap - 1)
        layer = n // self.stack_cols
        return self.bin_floor - self.ball_r - layer * self.ball_r * 1.73, n % self.stack_cols, layer

    def step(self, dt):
        P = self.P
        if self.spawned < self.max_balls:
            want = int(min(self.max_balls, (self.t + dt) * P["rate"]))
            while self.spawned < want:
                self.spawn()
        alive = []
        for b in self.balls:
            x, y, row = self.ball_pos(b, self.t)
            if row != b["row"] and row < self.rows:
                b["row"] = row
                if self.rng.random() < .5:
                    self.events.append({"t": self.t, "kind": "wood", "intensity": .25,
                                        "pitch": 900 + 60 * row, "pan": (x - 540) / 600})
            if row >= self.rows:
                k = b["bin"]
                ty, cidx, layer = self.slot_y(k)
                if y >= ty:
                    off = (cidx - (self.stack_cols - 1) / 2) * self.ball_r * 2 + (self.ball_r * .5 if layer % 2 else -self.ball_r * .5) * (self.stack_cols > 1)
                    self.landed.append((self.bins_x[k] + off, ty, b["col"]))
                    self.counts[k] += 1
                    self.events.append({"t": self.t, "kind": "note", "timbre": "soft", "intensity": .35,
                                        "pitch": scale_freq(k, P["root"], P["scale"]), "pan": (self.bins_x[k] - 540) / 600})
                    continue
            alive.append(b)
        self.balls = alive
        if self.end_t is None and self.spawned >= self.max_balls and not self.balls:
            self.end_t = self.t + 1.0
            self.payoff_at = self.t
            self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": 1, "pitch": scale_freq(12, P["root"], P["scale"])})

    def payoff(self):
        if getattr(self, "payoff_at", None) is None:
            return None
        if self.P["bias"] == .5:
            return "PERFECT BELL CURVE!", self.payoff_at
        return ("IT LEANS RIGHT!" if self.P["bias"] > .5 else "IT LEANS LEFT!"), self.payoff_at

    def facts(self):
        return {"balls": int(self.counts.sum()), "rows": self.rows, "peak_bin": int(np.argmax(self.counts)),
                "bias": self.P["bias"]}

    def draw(self, c, t):
        P = self.P
        for row in range(self.rows):
            for k in range(row + 1):
                c.circle(self.peg_x(row, k), self.top + row * self.dy, self.peg_r, (.85, .87, .95))
        for i in range(len(self.bins_x) + 1):
            x = self.bins_x[0] - self.bin_w / 2 + i * self.bin_w
            c.line(x, self.bin_top, x, self.bin_floor, 3, (.85, .87, .95), alpha=.7)
        c.line(self.bins_x[0] - self.bin_w / 2, self.bin_floor + 2, self.bins_x[-1] + self.bin_w / 2, self.bin_floor + 2, 4, (.85, .87, .95))
        for (x, y, col) in self.landed:
            c.circle(x, y, self.ball_r, col)
        for b in self.balls:
            x, y, _ = self.ball_pos(b, t)
            c.circle(x, y, self.ball_r, b["col"], glow=.3)
        if self.end_t is not None:
            # overlay the normal curve the binomial converges to
            n, p = self.rows, P["bias"]
            mu, sd = n * p, math.sqrt(n * p * (1 - p))
            total = self.counts.sum()
            xs = np.linspace(-0.5, n + 0.5, 200)
            ys = total / (sd * math.sqrt(2 * math.pi)) * np.exp(-(xs - mu) ** 2 / (2 * sd * sd))
            h_per = self.ball_r * 1.73 / self.stack_cols
            pts = [(540 + (x - n / 2) * self.dx, self.bin_floor - y * h_per) for x, y in zip(xs, ys)]
            a = min(1, (t - (self.end_t - 1.0)) * 2)
            c.polyline(pts, 5, (1, .85, .3), alpha=a)
        hud.title(c, "Randomness makes a perfect curve" if P["bias"] == .5 else "Loaded pegs: 60% go right", 260, 58)
        c.text(f"{int(self.counts.sum())}", 540, 1790, 60)
