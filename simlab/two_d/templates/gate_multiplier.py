"""Gate multiplier: balls fall through moving x2 / x3 / +10 gates (and the odd /2 trap) into a
glass cup. It starts with ONE ball; the stream speeds up; then a GOLD x10 gate slides in and
the cup floods with gold. Real ball physics for the falling and the pile (C engine)."""
import math

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.common.phys2d import World, polyline_caps
from simlab.two_d import kit, hud
from simlab.two_d.canvas import hsv

NAME = "gate_multiplier"
W, H = 1080, 1920
ROWS = [600, 860, 1120]
CUP = (60, 1270, 1020, 1840)          # x0, y0, x1, y1
GATE_W = 330

GOLD = np.array([1.0, 0.74, 0.08], np.float32)
NOZZLE = (540.0, 432.0)               # exit hole of the dispenser: every ball comes out of here
KIND_COL = {"x": (0.36, 0.95), "+": (0.57, 0.95), "/": (0.99, 0.9)}       # hue, saturation (vivid)


def sample_params(rng):
    kinds = ["x2", "x3", "+5", "+10", "x2", "x3"]
    rows = []
    for r in range(3):
        a, b = rng.choice(kinds, 2, replace=False)
        rows.append([str(a), str(b)])
    if rng.random() < 0.6:                      # one trap gate somewhere
        rows[int(rng.integers(0, 3))][int(rng.integers(0, 2))] = "/2"
    return {"rows": rows, "speeds": [float(v) for v in rng.uniform(0.35, 0.65, 3)],
            "phase": [float(v) for v in rng.uniform(0, 6.28, 3)], "r": float(rng.uniform(5.0, 5.6)),
            "target": int(rng.choice([2800, 3200, 3600])), "gold_row": int(rng.integers(1, 3)),
            "hue0": float(rng.random()), "bg": str(rng.choice(["#06070c", "#080611", "#04080f"])),
            "root": float(rng.choice([220.0, 246.9, 261.6])), "scale": str(rng.choice(["major", "pentatonic"]))}


def _apply(kind, n_in):
    """How many balls come OUT for one ball going in."""
    if kind.startswith("x"):
        return int(kind[1:])
    if kind.startswith("+"):
        return 1 + int(kind[1:])
    return 0 if n_in % 2 else 1                 # /2: every other ball is removed


class Sim:
    fps = 60
    max_seconds = 45
    hold_seconds = 3.0
    voices = 5

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.w = World(gravity=(0, 1500), e_ball=0.3, mu_ball=0.1, damping=0.05, cap=6000)
        self.w.ev_min = 140
        x0, y0, x1, y1 = CUP
        side = [(40, 330), (40, 1860), (1040, 1860), (1040, 330)]
        cup = [(x0, y0 - 1100), (x0, y1), (x1, y1), (x1, y0 - 1100)]
        self.cup = cup
        caps = polyline_caps(side, 20)
        self.w.set_walls(caps, e=0.25, f=0.08)
        self.gen = np.zeros(6000, np.int32)       # bitmask of rows already crossed
        self.gold = np.zeros(6000, bool)
        self.hue = np.zeros(6000)
        self.py = np.zeros(6000)
        self.spawned = 0
        self.next_spawn = 0.4
        self.gold_on = None
        self.stop_t = None
        self.passes = 0
        self.flash = {}                           # (row, gate) -> t of last pass
        self.sparks = kit.Sparks(rng)
        self.events, self.end_t = [], None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .035}
        self.trap_n = 0
        self.last_chime = {}

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def count(self):
        return int(self.w.active[: self.w.n].sum())

    def gates(self, t):
        """[(row, idx, cx, kind)] - two gates per row, joined in the middle (they share one post),
        sliding back and forth together."""
        out = []
        for r, gy in enumerate(ROWS):
            s = math.sin(t * self.P["speeds"][r] * 2 * math.pi * 0.5 + self.P["phase"][r])
            for g in range(2):
                cx = 540 + (g * 2 - 1) * (GATE_W / 2 + 4) + s * 75
                kind = self.P["rows"][r][g]
                if self.gold_on is not None and r == self.P["gold_row"] and g == 0:
                    kind = "x10"
                out.append((r, g, cx, kind))
        return out

    def _grow(self):
        n = self.w.cap
        if len(self.gen) < n:
            k = n - len(self.gen)
            self.gen = np.r_[self.gen, np.zeros(k, np.int32)]
            self.gold = np.r_[self.gold, np.zeros(k, bool)]
            self.hue = np.r_[self.hue, np.zeros(k)]
            self.py = np.r_[self.py, np.zeros(k)]

    def _spawn(self, x, y, k, gen, gold, hue, vx0=0.0, vy0=0.0):
        r = self.P["r"]
        if k <= 0:
            return
        ang = np.linspace(-1, 1, k) if k > 1 else np.zeros(1)
        xs = x + ang * r * 2.2 * min(k, 6) / 2 + self.rng.uniform(-1, 1, k)
        ys = y + np.abs(ang) * r * 1.2
        ids = self.w.add(xs, ys, r, vx=vx0 + ang * 180 + self.rng.uniform(-30, 30, k), vy=vy0 * 0.6)
        self._grow()
        self.gen[ids], self.gold[ids], self.hue[ids] = gen, gold, hue
        self.py[ids] = ys
        self.spawned += k

    def step(self, dt):
        P, w = self.P, self.w
        t = self.t
        self.sparks.step(dt, t)
        if self.end_t is None and self.stop_t is None and t >= self.next_spawn:
            # escalation: one ball, a pause, then a quickening stream
            k = 1 if t < 4 else (2 if t < 8 else (3 if t < 13 else 4))
            for j in range(k):          # a short column straight out of the nozzle hole
                self._spawn(NOZZLE[0] + self.rng.uniform(-1.2, 1.2), NOZZLE[1] + P["r"] + 1 + j * (2 * P["r"] + 1.5), 1, 0, False,
                            (P["hue0"] + t * 0.02) % 1, vy0=420.0)
            self.next_spawn = t + (1.6 if t < 4 else max(0.16, 0.7 - t * 0.03))
        if self.gold_on is None and self.count() > P["target"] * 0.35:
            self.gold_on = t
            self.events.append({"t": t, "kind": "whoosh", "intensity": .8})
            self.events.append({"t": t + .05, "kind": "note", "timbre": "bell", "intensity": .9,
                                "pitch": scale_freq(12, P["root"], P["scale"])})
        if self.stop_t is None and self.count() > P["target"]:
            self.stop_t = t
        prev_y = w.y[: w.n].copy()
        ev = w.step(dt, substeps=6, iters=3)
        # gate crossings (sensors): downward through the gate line inside its width
        if self.stop_t is None or t - self.stop_t < 0.1:
            a = w.alive()
            for (r, g, cx, kind) in self.gates(t):
                gy = ROWS[r]
                bit = 1 << r
                hit = a[(prev_y[a] < gy) & (w.y[a] >= gy) & (np.abs(w.x[a] - cx) <= GATE_W / 2 + 4) & ((self.gen[a] & bit) == 0)]
                if not len(hit):
                    continue
                self.flash[(r, g)] = t
                self.gen[hit] |= bit
                gold_gate = kind == "x10"
                for i in hit:
                    self.passes += 1
                    if kind == "/2":
                        self.trap_n += 1
                        if _apply(kind, self.trap_n) == 0:
                            w.remove(i)
                            self.sparks.burst(w.x[i], w.y[i], (1, .3, .3), n=8, speed=260, life=.35, t=t)
                        continue
                    n_out = _apply(kind, 0) - 1
                    if self.count() + n_out > P["target"] * 1.25:
                        n_out = max(0, int(P["target"] * 1.25) - self.count())
                    if gold_gate:
                        self.gold[i] = True
                    self._spawn(w.x[i], w.y[i] + 4, n_out, self.gen[i], self.gold[i] or gold_gate, self.hue[i] + 0.03,
                                vx0=w.vx[i], vy0=w.vy[i])
                col = GOLD if gold_gate else (hsv(.38, .7) if kind != "/2" else np.array([1, .3, .3]))
                self.sparks.burst(cx, gy, col, n=min(30, 4 * len(hit)), speed=300, life=.4, t=t, dir_ang=math.pi / 2, spread=2.2)
                if t - self.last_chime.get((r, g), -9) > 0.07:
                    # soft glass chimes, each row a step higher; gold sparkles with a bell + octave
                    self.last_chime[(r, g)] = t
                    step = {"x2": 0, "x3": 1, "+5": 0, "+10": 1, "/2": -3, "x10": 4}[kind] + r * 2 + min(6, len(hit) // 6)
                    pan = (cx - 540) / 540 * .6
                    if gold_gate:
                        self.events.append({"t": t, "kind": "note", "timbre": "bell", "intensity": .5,
                                            "pitch": scale_freq(step + 7, P["root"], P["scale"]), "pan": pan})
                        self.events.append({"t": t + .03, "kind": "note", "timbre": "glass", "intensity": .3,
                                            "pitch": scale_freq(step + 14, P["root"], P["scale"]), "pan": pan})
                    elif kind == "/2":
                        self.events.append({"t": t, "kind": "pop", "intensity": .3, "pan": pan})
                    else:
                        self.events.append({"t": t, "kind": "note", "timbre": "glass", "intensity": .38,
                                            "pitch": scale_freq(step + 5, P["root"], P["scale"]), "pan": pan})
        nclick = 0
        for (i, kind, j, sp) in ev:
            if nclick >= 2:
                break
            if sp > 450:
                self.events.append({"t": t, "kind": "tick", "intensity": min(.12, sp / 6000)})
                nclick += 1
        if self.stop_t is not None and self.end_t is None:
            a = w.alive()
            sp = np.hypot(w.vx[a], w.vy[a])
            if (t - self.stop_t > 2.0 and np.percentile(sp, 95) < 120) or t - self.stop_t > 7:
                self.end_t = t + 0.2
                self.events.append({"t": t, "kind": "note", "timbre": "bell", "intensity": 1,
                                    "pitch": scale_freq(14, P["root"], P["scale"])})

    def quality(self):
        return self.end_t is not None and self.count() > self.P["target"] * 0.8 and 18 < self.end_t < 44

    def facts(self):
        return {"balls": self.count(), "gold": int(self.gold[: self.w.n][self.w.active[: self.w.n] > 0].sum()),
                "passes": self.passes}

    def draw(self, c, t):
        P, w = self.P, self.w
        # cup back glass + fill glow
        x0, y0, x1, y1 = CUP
        c.rect((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, (.6, .75, 1), alpha=.05, radius=10)
        self._dispenser(c, t)
        # gates: crisp glass-and-steel panels with end posts, vivid colour, white label
        for (r, g, cx, kind) in self.gates(t):
            gy = ROWS[r]
            gold = kind == "x10"
            if gold:
                base = GOLD
            else:
                h_, s_ = KIND_COL[kind[0]]
                base = hsv(h_, s_, 1.0)
            fl = max(0.0, 1 - (t - self.flash.get((r, g), -9)) / 0.25)
            appear = 1.0 if not gold else min(1, (t - self.gold_on) / 0.5)
            hw, hh = GATE_W / 2, 22
            c.rect(cx, gy + 7, hw + 2, hh, (0, 0, 0), alpha=.4 * appear, radius=3)                  # shadow
            c.rect(cx, gy, hw, hh, base * 0.55, alpha=.95 * appear, radius=3)                       # body
            c.rect(cx, gy - hh / 2, hw - 2, hh / 2, base * 0.85, alpha=.9 * appear, radius=2)       # lit upper half
            c.rect(cx, gy, hw, hh, np.clip(base * 1.4 + .25, 0, 1), alpha=(.12 + .6 * fl) * appear, radius=3)
            c.rect(cx, gy - hh + 2, hw - 4, 1.5, (1, 1, 1), alpha=.55 * appear)                     # top edge highlight
            c.rect(cx, gy + hh - 1.5, hw - 2, 1.5, (0, 0, 0), alpha=.45 * appear)                   # bottom edge
            c.rect(cx, gy, hw, hh, np.clip(base + .25, 0, 1), alpha=.9 * appear, radius=3, outline=2)
            for sx in (-1, 1):                                                                      # steel end posts
                px = cx + sx * (hw + 5)
                c.rect(px, gy, 5, hh + 8, (.55, .58, .64), alpha=appear, radius=1.5)
                c.rect(px - 1.5, gy, 1.5, hh + 6, (.95, .96, 1), alpha=.6 * appear)
            if fl > 0 or gold:
                c.glow_dot(cx, gy, hw * .5, base, (.22 * fl + (.18 if gold else 0)) * appear)
            lab = kind.replace("x", "×").replace("/", "÷")
            c.text(lab, cx + 1.5, gy + 2.5, 40, color=(0, 0, 0), alpha=.45 * appear)
            c.text(lab, cx, gy, 40, color=(1, 1, 1), alpha=appear)
        # balls
        a = w.alive()
        if len(a):
            cols = np.empty((len(a), 3), np.float32)
            g = self.gold[a]
            h = self.hue[a] % 1
            hsvimg = np.stack([h * 179, np.full_like(h, 225), np.full_like(h, 255)], -1).astype(np.uint8)[None]
            cols[:] = cv2.cvtColor(hsvimg, cv2.COLOR_HSV2RGB)[0] / 255.0
            cols[g] = GOLD
            c.discs(w.x[a], w.y[a], P["r"], cols, shaded=True)
        kit.glass_walls(c, self.cup, width=14)
        self.sparks.draw(c, t)
        # HUD
        c.text("Start with 1 ball", 540, 120, 62)
        c.text("How many reach the cup?", 540, 188, 40, color=(.78, .8, .88), bold=False)
        n = self.count()
        kit.pill(c, 540, 252, f"{hud.big(n)} ball{'s' if n != 1 else ''}", size=46, bg_alpha=.1)
        if self.gold_on is not None and t - self.gold_on < 2.0:
            a_ = min(1, (t - self.gold_on) * 4) * min(1, (2.0 - (t - self.gold_on)) * 3)
            yb = ROWS[P["gold_row"]] - 92
            c.rect(540, yb, 250, 34, (0.03, 0.025, 0.01), alpha=.8 * a_, radius=3)
            c.rect(540, yb, 250, 34, tuple(GOLD), alpha=a_, radius=3, outline=2)
            c.rect(540, yb - 30, 250, 1.2, (1, .9, .6), alpha=.7 * a_)
            c.text("GOLD GATE  ×10", 540, yb, 40, color=tuple(np.clip(GOLD + .15, 0, 1)), alpha=a_)

    def _dispenser(self, c, t):
        """Steel hopper with a window full of balls and a nozzle; the hole is where balls appear."""
        cx, ny = NOZZLE
        r = self.P["r"]
        c.rect(cx, 345 + 8, 122, 42, (0, 0, 0), alpha=.45, radius=8)                # shadow
        c.rect(cx, 345, 120, 40, (.22, .24, .29), radius=8)                          # body
        c.rect(cx, 345 - 20, 118, 20, (.32, .34, .40), radius=7)                     # lit top
        c.rect(cx, 345 - 37, 110, 1.5, (1, 1, 1), alpha=.35)                         # top highlight
        c.rect(cx, 345, 120, 40, (.62, .66, .74), radius=8, outline=2)               # rim
        # window with stock balls
        c.rect(cx, 345, 92, 16, (.03, .035, .05), radius=4)
        k = 15
        xs = cx - 84 + np.arange(k) * 12.0
        ys = np.full(k, 345.0) + np.sin(np.arange(k) * 1.7) * 2.5
        hues = (self.P["hue0"] + np.arange(k) * 0.07) % 1
        cols = np.stack([hsv(h, .9, 1.0) for h in hues])
        c.discs(xs, ys, 5.2, cols, shaded=True)
        c.rect(cx, 345, 92, 16, (.8, .85, 1), alpha=.6, radius=4, outline=1.5)
        # status light blinks with each release
        on = (t - (self.next_spawn - 0.7)) % 0.7 < 0.12 if self.stop_t is None else False
        c.circle(cx + 104, 345, 4.5, (0.2, 1, 0.45) if on else (.1, .35, .18))
        # nozzle: tapered neck down to the exit hole
        for j in range(8):
            yy = 385 + j * 5.6
            hwj = 30 - j * (30 - (r + 4)) / 7
            c.rect(cx, yy, hwj, 3.2, (.30 + .03 * (j % 2), .32, .38))
        c.rect(cx, ny - 3, r + 6, 4, (.70, .74, .82), radius=1.5)                   # collar at the hole
        c.rect(cx, ny - 1, r + 1.5, 2.5, (0, 0, 0), alpha=.9)                       # the dark hole
