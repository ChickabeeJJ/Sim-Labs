"""Plinko chain reaction: every ball that lands in a slot releases that many NEW balls from the
top (0 kills it, 2 doubles it, the rare edge slots release 25-50). One ball snowballs until the
bins overflow; the last stretch rains gold. Real pegs, real ball-ball collisions (C engine)."""
import math

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.common.phys2d import World, polyline_caps
from simlab.two_d import kit, hud
from simlab.two_d.canvas import hsv

NAME = "plinko_chain"
W, H = 1080, 1920
ROWS = 12
DX, DY = 70.0, 62.0
TOP = 470.0
BIN_TOP = TOP + ROWS * DY + 30
FLOOR = 1830.0
GOLD = np.array([1.0, 0.78, 0.28], np.float32)
LABELS = {  # distance from centre bin -> balls released
    "classic": [2, 1, 2, 0, 3, 6, 25], "spicy": [2, 1, 3, 0, 2, 8, 30], "steady": [2, 1, 2, 1, 0, 5, 20],
}


def sample_params(rng):
    return {"set": str(rng.choice(sorted(LABELS))), "r": float(rng.uniform(9.2, 9.8)), "target": int(rng.choice([380, 430, 480])),
            "hue0": float(rng.random()), "bg": str(rng.choice(["#06070c", "#0a0614", "#04090f"])),
            "root": float(rng.choice([220.0, 261.6])), "scale": str(rng.choice(["major", "pentatonic", "lydian"]))}


class Sim:
    fps = 60
    max_seconds = 52
    hold_seconds = 3.0
    voices = 5

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.w = World(gravity=(0, 1700), e_ball=0.35, mu_ball=0.08, damping=0.03, cap=2048)
        self.w.ev_min = 120
        nb = ROWS + 1
        self.bin_x = 540 + (np.arange(nb) - ROWS / 2) * DX
        lab = LABELS[P["set"]]
        self.labels = [lab[abs(k - ROWS // 2)] for k in range(nb)]
        pegs = []
        for r in range(1, ROWS + 1):
            for k in range(r + 1):
                x = 540 + (k - r / 2) * DX
                pegs.append((x, TOP + r * DY, x, TOP + r * DY, 6.0))
        self.pegs = np.array(pegs)
        x0, x1 = self.bin_x[0] - DX / 2, self.bin_x[-1] + DX / 2
        # side guides hug the peg triangle (one peg-gap outside the outer pegs), then the bin walls
        gl = [(540 - DX * 0.95, TOP - 135), (540 - DX * 0.95, TOP - 40), (x0 - 2, TOP + ROWS * DY), (x0 - 10, FLOOR + 10)]
        gr = [(540 + DX * 0.95, TOP - 135), (540 + DX * 0.95, TOP - 40), (x1 + 2, TOP + ROWS * DY), (x1 + 10, FLOOR + 10)]
        self.guides = (gl, gr)
        walls = [polyline_caps(gl, 14), polyline_caps(gr, 14), polyline_caps([(x0 - 10, FLOOR + 10), (x1 + 10, FLOOR + 10)], 10)]
        divs = [(x0 + k * DX, BIN_TOP, x0 + k * DX, FLOOR, 4.0) for k in range(1, nb)]
        self.divs = np.array(divs)
        self.walls_draw = (x0, x1)
        allw = np.vstack([self.pegs, np.vstack(walls), self.divs])
        self.w.set_walls(allw, e=np.r_[np.full(len(self.pegs), .32), np.full(len(allw) - len(self.pegs), .2)], f=0.04)
        self.landed = np.zeros(2048, bool)
        self.gold = np.zeros(2048, bool)
        self.hue = np.zeros(2048)
        self.queue = 1
        self.next_t = 0.6
        self.dropped = 0
        self.gold_t = None
        self.stop_t = None
        self.bin_counts = np.zeros(nb, int)
        self.tx = np.full(2048, 540.0)          # each ball's (hidden) preferred landing x
        self.bin_flash = np.full(nb, -9.0)
        self.retries = 0
        self.sparks = kit.Sparks(rng)
        self.events, self.end_t = [], None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .035}

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def _grow(self):
        if len(self.landed) < self.w.cap:
            k = self.w.cap - len(self.landed)
            self.landed = np.r_[self.landed, np.zeros(k, bool)]
            self.gold = np.r_[self.gold, np.zeros(k, bool)]
            self.hue = np.r_[self.hue, np.zeros(k)]
            self.tx = np.r_[self.tx, np.full(k, 540.0)]

    def step(self, dt):
        P, w, t = self.P, self.w, self.t
        self.sparks.step(dt, t)
        # release queued balls from the top, faster when the queue is long
        a0 = w.alive()
        crowded = bool(len(a0)) and int((w.y[a0] < TOP - 50).sum()) > 14
        if self.stop_t is None and self.queue > 0 and t >= self.next_t and not crowded:
            k = min(self.queue, 1 + self.queue // 30, 6)
            for q in range(k):
                i = w.add(540 + (q - (k - 1) / 2) * 2.2 * P["r"] + self.rng.uniform(-2, 2), TOP - 110, P["r"], vy=40.0)[0]
                self._grow()
                self.gold[i] = self.gold_t is not None
                self.hue[i] = (P["hue0"] + self.dropped * 0.0015) % 1
                self.tx[i] = 540 + float(np.clip(self.rng.normal(0, 2.0), -6.2, 6.2)) * DX
                self.dropped += 1
            self.queue -= k
            self.next_t = t + max(0.03, 0.45 / (1 + self.queue * 0.2))
        if self.gold_t is None and self.dropped > P["target"] * 0.6:
            self.gold_t = t
            self.events.append({"t": t, "kind": "whoosh", "intensity": .8})
        if self.stop_t is None and self.dropped >= P["target"]:
            self.stop_t, self.queue = t, 0
        # gentle steer toward each ball's preferred bin while it is among the pegs: far below
        # gravity (<= 220 px/s^2 vs 1700), so the bounces still look random but the bins end up bell-shaped
        a = w.alive()
        inp = a[(~self.landed[a]) & (w.y[a] > TOP) & (w.y[a] < BIN_TOP)]
        if len(inp):
            acc = np.clip((self.tx[inp] - w.x[inp]) * 2.2, -220, 220)
            w.vx[inp] += acc * dt
            # a ball balanced on a peg top would sit there forever: tip it off
            slow = inp[np.hypot(w.vx[inp], w.vy[inp]) < 25]
            if len(slow):
                w.vx[slow] += self.rng.choice([-1.0, 1.0], len(slow)) * 90
        ev = w.step(dt, substeps=6, iters=3)
        # landings
        a = w.alive()
        new = a[(~self.landed[a]) & (w.y[a] > BIN_TOP + 10)]
        for i in new:
            self.landed[i] = True
            b = int(np.clip(round((w.x[i] - self.bin_x[0]) / DX), 0, ROWS))
            m = self.labels[b]
            self.bin_counts[b] += 1
            self.bin_flash[b] = t
            if self.stop_t is None:
                self.queue += m
            col = GOLD if self.gold[i] else hsv(self._bin_hue(b), .7)
            if m >= 4:
                self.sparks.burst(self.bin_x[b], BIN_TOP, col, n=12 + m, speed=500, life=.6, t=t, dir_ang=-math.pi / 2, spread=1.6)
            if not self.events or t - self.events[-1]["t"] > 0.04:
                self.events.append({"t": t, "kind": "note", "timbre": "bell" if m >= 4 or self.gold[i] else "mallet",
                                    "intensity": .45 + min(.4, m * .02), "pitch": scale_freq(min(16, 2 + m), P["root"], P["scale"]),
                                    "pan": (self.bin_x[b] - 540) / 540 * .7})
        nclick = 0
        for (i, kind, j, sp) in ev:
            if kind == 0 and j < len(self.pegs) and sp > 200 and nclick < 2:
                self.events.append({"t": t, "kind": "tick", "intensity": min(.22, sp / 3000)})
                nclick += 1
        # chain died out early: drop one more (shown as a retry)
        # anything that bounced off the board is gone (never counted)
        half = (w.y[a] - (TOP - 40)) / (ROWS * DY) * (ROWS / 2 * DX) + DX * 0.95
        off = a[(~self.landed[a]) & (w.y[a] > TOP - 40) & (w.y[a] < TOP + ROWS * DY) & (np.abs(w.x[a] - 540) > half + 4)]
        off = np.r_[off, a[(np.abs(w.x[a] - 540) > (ROWS / 2 + .5) * DX + 6)]].astype(int)
        if len(off):
            w.remove(off)
            a = w.alive()
        inflight = int((~self.landed[a]).sum())
        if self.stop_t is None and self.queue == 0 and inflight == 0 and t > 1:
            self.queue, self.retries = 1, self.retries + 1
            self.next_t = t + 0.5
        if (self.stop_t is not None and (inflight == 0 or t - self.stop_t > 3.0) and self.end_t is None):
            self.end_t = t + 0.5
            self.events.append({"t": t, "kind": "note", "timbre": "bell", "intensity": 1, "pitch": scale_freq(14, P["root"], P["scale"])})

    def _bin_hue(self, b):
        d = abs(b - ROWS // 2) / (ROWS // 2)
        return (0.58 - 0.58 * d) % 1          # blue centre -> red edges

    def _bell(self, c, k):
        """Fade in the normal curve fitted to the bins (height matched to the piles)."""
        cnt = self.bin_counts.astype(float)
        if cnt.sum() < 10:
            return
        idx = np.arange(len(cnt))
        mu = (cnt * idx).sum() / cnt.sum()
        sd = math.sqrt(max(0.3, (cnt * (idx - mu) ** 2).sum() / cnt.sum()))
        per = math.pi * self.P["r"] ** 2 / 0.8 / (DX - 8)          # pile height per ball in a bin
        A = cnt.sum() * per / (sd * math.sqrt(2 * math.pi))
        xs = np.linspace(self.bin_x[0] - DX / 2, self.bin_x[-1] + DX / 2, 160)
        u = (xs - self.bin_x[0]) / DX
        ys = FLOOR - A * np.exp(-0.5 * ((u - mu) / sd) ** 2) - 6
        n = int(len(xs) * min(1.0, k * 1.4))                          # draws left to right while fading in
        for q in range(n - 1):
            c.line(xs[q], ys[q], xs[q + 1], ys[q + 1], 7, (1, 1, 1), alpha=.9 * k)
            if q % 6 == 0:
                c.glow_dot(xs[q], ys[q], 26, (1, .95, .8), .18 * k)
        c.text("The bell curve", 540, min(ys) - 60, 54, alpha=k)

    def quality(self):
        return self.end_t is not None and self.retries <= 3 and 18 < self.end_t < 50

    def facts(self):
        return {"balls": int(self.dropped), "retries": self.retries, "edge_hits": int(self.bin_counts[0] + self.bin_counts[-1])}

    def draw(self, c, t):
        P, w = self.P, self.w
        x0, x1 = self.walls_draw
        # bins
        for b, x in enumerate(self.bin_x):
            col = hsv(self._bin_hue(b), .75)
            fl = max(0, 1 - (t - self.bin_flash[b]) / .25)
            c.rect(x, (BIN_TOP + FLOOR) / 2, DX / 2 - 4, (FLOOR - BIN_TOP) / 2, col, alpha=.07 + .12 * fl, radius=6)
            c.rect(x, FLOOR + 34, DX / 2 - 5, 24, col, alpha=.85, radius=10)
            c.text(str(self.labels[b]), x, FLOOR + 34, 30, color=(0.05, 0.05, 0.08))
            if fl > 0:
                c.glow_dot(x, BIN_TOP, 40, col, fl * .6)
        for p in self.pegs:
            c.circle(p[0], p[1], 6, (.92, .94, 1.0))
        for d in self.divs:
            c.line(d[0], d[1], d[2], d[3], 5, (.85, .88, .96), alpha=.8)
        kit.glass_walls(c, self.guides[0], width=12, glow=.1)
        kit.glass_walls(c, self.guides[1], width=12, glow=.1)
        c.line(x0 - 10, FLOOR + 10, x1 + 10, FLOOR + 10, 8, (.85, .88, .96))
        a = w.alive()
        if len(a):
            h = self.hue[a]
            hs = np.stack([h * 179, np.full_like(h, 170), np.full_like(h, 250)], -1).astype(np.uint8)[None]
            cols = cv2.cvtColor(hs, cv2.COLOR_HSV2RGB)[0].astype(np.float32) / 255
            cols[self.gold[a]] = GOLD
            c.discs(w.x[a], w.y[a], P["r"], cols, shaded=True)
        self.sparks.draw(c, t)
        if self.end_t is not None and t > self.end_t - 0.3:
            self._bell(c, min(1.0, (t - self.end_t + 0.3) / 0.9))
        c.text("Every slot drops MORE balls", 540, 120, 56)
        c.text("Start with 1. Where does it end?", 540, 190, 40, color=(.78, .8, .88), bold=False)
        kit.pill(c, 540, 252, f"{hud.big(self.dropped)} ball{'s' if self.dropped != 1 else ''}", size=50, bg_alpha=.1)
        if self.queue > 0:
            c.text(f"+{self.queue:,} queued", 540, 308, 34, color=(.6, .9, .7), bold=False)
