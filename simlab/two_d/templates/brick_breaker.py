"""Brick breaker: one ball versus a wall of numbered blocks. Every hit takes 1 HP, every block
that breaks adds +1 ball to the next volley, so the stream keeps growing until it tears through
the giant GOLD block at the top. Exact circle-vs-box bounces (no ball-ball contact)."""
import math

import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d import kit, hud
from simlab.two_d.canvas import hsv

NAME = "brick_breaker"
W, H = 1080, 1920
X0, X1, Y0, FLOOR = 60, 1020, 430, 1700
COLS = 8
CELL = (X1 - X0) / COLS
GOLD = np.array([1.0, 0.78, 0.25], np.float32)


def sample_params(rng):
    return {"rows": int(rng.choice([6, 7])), "fill": float(rng.uniform(.55, .72)), "hp_scale": float(rng.uniform(1.2, 1.7)),
            "boss_hp": int(rng.choice([100, 128, 150])), "speed": float(rng.uniform(1900, 2100)), "r": 11.0,
            "hue0": float(rng.random()), "seed": int(rng.integers(1 << 30)), "bg": str(rng.choice(["#07080c", "#0a0812"])),
            "root": float(rng.choice([220.0, 261.6])), "scale": str(rng.choice(["major", "pentatonic"]))}


class Sim:
    fps = 60
    max_seconds = 55
    hold_seconds = 3.0
    voices = 5

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        brng = np.random.default_rng(P["seed"])
        blocks = []                                   # x0 y0 x1 y1 hp maxhp boss
        top = Y0 + 2.2 * CELL                         # boss occupies the first two rows (middle 4 columns)
        bx0 = X0 + CELL * 2
        blocks.append([bx0 + 6, Y0 + 6, bx0 + 4 * CELL - 6, Y0 + 2 * CELL - 6, P["boss_hp"], P["boss_hp"], 1])
        for r in range(P["rows"]):
            for cidx in range(COLS):
                if brng.random() > P["fill"]:
                    continue
                y = top + r * CELL
                hp = max(1, int(round((P["rows"] - r) * P["hp_scale"] * brng.uniform(.6, 1.4))))
                blocks.append([X0 + cidx * CELL + 5, y + 5, X0 + (cidx + 1) * CELL - 5, y + CELL - 5, hp, hp, 0])
        self.blocks = np.array(blocks, np.float64)
        self.total_hp = int(self.blocks[:, 5].sum())
        self.flash = np.full(len(blocks), -9.0)
        self.balls = 1
        self.launch_x = 540.0
        self.next_x = None
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.queue = 0
        self.fire_t = 0.8
        self.volley = 0
        self.aim = -math.pi / 2
        self.broken = 0
        self.hits = 0
        self.sparks = kit.Sparks(rng)
        self.events, self.end_t, self.win_t = [], None, None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .03}
        self.last_note = -1
        self.plus = []                                # (t, x, y) "+1" popups

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def _alive(self):
        return self.blocks[:, 4] > 0

    def _choose_aim(self):
        a = np.nonzero(self._alive())[0]
        # aim at a random live block, favouring low HP ones (gets more balls sooner)
        hp = self.blocks[a, 4]
        w = 1 / (hp + 1)
        i = a[self.rng.choice(len(a), p=w / w.sum())]
        tx = (self.blocks[i, 0] + self.blocks[i, 2]) / 2 + self.rng.uniform(-20, 20)
        ty = (self.blocks[i, 1] + self.blocks[i, 3]) / 2
        ang = math.atan2(ty - FLOOR, tx - self.launch_x)
        return float(np.clip(ang, -math.pi + 0.22, -0.22))

    def step(self, dt):
        P, t = self.P, self.t
        self.sparks.step(dt, t)
        if self.end_t is not None:
            return
        # start a volley when every ball is home
        if len(self.p) == 0 and self.queue == 0 and t >= self.fire_t:
            self.volley += 1
            self.queue = self.balls
            self.aim = self._choose_aim()
            self.next_x = None
            self.fire_t = t
        if self.queue > 0 and t >= self.fire_t:
            sp = P["speed"]
            self.p = np.vstack([self.p, [[self.launch_x, FLOOR - P["r"] - 1]]])
            self.v = np.vstack([self.v, [[math.cos(self.aim) * sp, math.sin(self.aim) * sp]]])
            self.queue -= 1
            self.fire_t = t + 0.055
            if self.queue % 3 == 0:
                self.events.append({"t": t, "kind": "tick", "intensity": .1})
        if not len(self.p):
            return
        r = P["r"]
        sub = 10
        h = dt / sub
        home = np.zeros(len(self.p), bool)
        for _ in range(sub):
            self.p += self.v * h
            # side + top walls
            m = self.p[:, 0] < X0 + r
            self.p[m, 0] = 2 * (X0 + r) - self.p[m, 0]
            self.v[m, 0] = np.abs(self.v[m, 0])
            m = self.p[:, 0] > X1 - r
            self.p[m, 0] = 2 * (X1 - r) - self.p[m, 0]
            self.v[m, 0] = -np.abs(self.v[m, 0])
            m = self.p[:, 1] < Y0 + r
            self.p[m, 1] = 2 * (Y0 + r) - self.p[m, 1]
            self.v[m, 1] = np.abs(self.v[m, 1])
            # blocks: circle vs box, deepest contact per ball
            al = np.nonzero(self._alive())[0]
            if len(al):
                B = self.blocks[al]
                cx = np.clip(self.p[:, None, 0], B[None, :, 0], B[None, :, 2])
                cy = np.clip(self.p[:, None, 1], B[None, :, 1], B[None, :, 3])
                dx, dy = self.p[:, None, 0] - cx, self.p[:, None, 1] - cy
                d2 = dx * dx + dy * dy
                hit = d2 < r * r
                if hit.any():
                    d2m = np.where(hit, d2, np.inf)
                    j = np.argmin(d2m, axis=1)
                    bi = np.nonzero(hit.any(axis=1))[0]
                    for i in bi:
                        k = al[j[i]]
                        ddx, ddy = dx[i, j[i]], dy[i, j[i]]
                        d = math.hypot(ddx, ddy)
                        if d < 1e-6:     # centre inside: push out along the smaller overlap
                            b = self.blocks[k]
                            pen = [self.p[i, 0] - b[0], b[2] - self.p[i, 0], self.p[i, 1] - b[1], b[3] - self.p[i, 1]]
                            q = int(np.argmin(pen))
                            nx, ny = [(-1, 0), (1, 0), (0, -1), (0, 1)][q]
                            d = -pen[q]
                        else:
                            nx, ny = ddx / d, ddy / d
                        vn = self.v[i, 0] * nx + self.v[i, 1] * ny
                        if vn < 0:
                            self.v[i, 0] -= 2 * vn * nx
                            self.v[i, 1] -= 2 * vn * ny
                            self._hit(k, i)
                        self.p[i, 0] += nx * (r - d)
                        self.p[i, 1] += ny * (r - d)
            # floor: ball is home
            m = (self.p[:, 1] > FLOOR - r) & (self.v[:, 1] > 0)
            if m.any():
                if self.next_x is None:
                    self.next_x = float(np.clip(self.p[np.nonzero(m)[0][0], 0], X0 + 40, X1 - 40))
                home |= m
                self.v[m] = 0
                self.p[m, 1] = FLOOR - r
        keep = ~home
        self.p, self.v = self.p[keep], self.v[keep]
        # guard against a ball skimming forever along a flat path
        flat = np.abs(self.v[:, 1]) < 60
        self.v[flat, 1] += 120
        if len(self.p) == 0 and self.queue == 0:
            if self.next_x is not None:
                self.launch_x = self.next_x
            self.fire_t = t + 0.25
        if not self._alive().any() and self.end_t is None:
            self.win_t = t
            self.end_t = t + 0.6
            self.p, self.v, self.queue = self.p[:0], self.v[:0], 0
            for q in range(6):
                self.events.append({"t": t + q * .15, "kind": "note", "timbre": "bell", "intensity": .8,
                                    "pitch": scale_freq(8 + q * 2, P["root"], P["scale"])})

    def _hit(self, k, i):
        P, t = self.P, self.t
        b = self.blocks[k]
        b[4] -= 1
        self.hits += 1
        self.flash[k] = t
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if b[4] <= 0:
            self.broken += 1
            boss = b[6] > 0
            if not boss:
                self.balls += 1
                self.plus.append((t, cx, cy))
            col = GOLD if boss else self._col(k)
            self.sparks.burst(cx, cy, col, n=220 if boss else 34, speed=1100 if boss else 520, life=1.0 if boss else .55, t=t)
            self.events.append({"t": t, "kind": "pop", "intensity": 1 if boss else .6})
            self.events.append({"t": t + .005, "kind": "note", "timbre": "bell", "intensity": .65,
                                "pitch": scale_freq(min(18, 4 + self.broken // 2), P["root"], P["scale"])})
            if boss:
                self.events.append({"t": t, "kind": "thud", "intensity": 1})
                self.events.append({"t": t + .01, "kind": "whoosh", "intensity": .9})
        elif t - self.last_note > 0.035:
            self.last_note = t
            self.events.append({"t": t, "kind": "note", "timbre": "mallet" if b[6] == 0 else "glass", "intensity": .32,
                                "pitch": scale_freq(int(b[4]) % 12, P["root"], P["scale"]), "pan": (cx - 540) / 540 * .6})

    def _col(self, k):
        f = min(1.0, self.blocks[k, 5] / (self.P["hp_scale"] * self.P["rows"] * 1.2))
        return hsv(self.P["hue0"] + 0.55 * f, .62, 1.0)

    def quality(self):
        return self.win_t is not None and 22 < self.win_t < 52

    def facts(self):
        return {"total_hp": self.total_hp, "boss_hp": int(self.P["boss_hp"]), "balls": self.balls, "volleys": self.volley,
                "seconds": round(self.win_t, 1) if self.win_t else None}

    def draw(self, c, t):
        P = self.P
        sx, sy = kit.shake(t, self.win_t, 18, .5) if self.win_t else (0, 0)
        c.rect(540 + sx, (Y0 + FLOOR) / 2 + sy, (X1 - X0) / 2, (FLOOR - Y0) / 2, (1, 1, 1), alpha=.03, radius=14)
        c.rect(540 + sx, (Y0 + FLOOR) / 2 + sy, (X1 - X0) / 2 + 4, (FLOOR - Y0) / 2 + 4, (.8, .84, .95), alpha=.6, radius=16, outline=3)
        for k, b in enumerate(self.blocks):
            if b[4] <= 0:
                continue
            boss = b[6] > 0
            col = GOLD if boss else self._col(k)
            fl = max(0.0, 1 - (t - self.flash[k]) / 0.12)
            cx, cy = (b[0] + b[2]) / 2 + sx, (b[1] + b[3]) / 2 + sy
            hw, hh = (b[2] - b[0]) / 2 * (1 - 0.05 * fl), (b[3] - b[1]) / 2 * (1 - 0.05 * fl)
            c.rect(cx, cy, hw, hh, col * (0.82 + 0.18 * fl) + 0.15 * fl, radius=12 if not boss else 22)
            c.rect(cx, cy - hh * 0.55, hw - 6, hh * 0.3, (1, 1, 1), alpha=.12, radius=8)       # top sheen
            if boss:
                c.glow_dot(cx, cy, hw, GOLD, .25 + .5 * fl)
            c.text(str(int(b[4])), cx, cy + 2, 88 if boss else 40, color=(0.06, 0.06, 0.09))
        for (pt, x, y) in self.plus:
            k = t - pt
            if 0 <= k < 0.7:
                c.text("+1", x + sx, y - 60 * k + sy, 40, color=(.6, 1, .7), alpha=1 - k / .7)
        if len(self.p):
            c.discs(self.p[:, 0] + sx, self.p[:, 1] + sy, P["r"], (1, 1, 1), shaded=True)
            for q in range(0, len(self.p), max(1, len(self.p) // 40)):
                c.glow_dot(self.p[q, 0], self.p[q, 1], 26, (.8, .9, 1), .25)
        self.sparks.draw(c, t)
        # launcher + aim guide
        if self.end_t is None:
            c.circle(self.launch_x, FLOOR - P["r"] - 1, P["r"] + 3, (.9, .95, 1), glow=.4)
            if not len(self.p) and self.queue == 0:
                ang = self.aim
                for q in range(1, 9):
                    c.circle(self.launch_x + math.cos(ang) * q * 38, FLOOR - 12 + math.sin(ang) * q * 38, 4, (1, 1, 1), alpha=.5)
            c.text(f"x{self.balls}", self.launch_x, FLOOR + 56, 52, color=(.85, .9, 1))
        c.text("Every block broken = +1 ball", 540, 150, 58)
        c.text(f"1 ball vs {hud.big(self.total_hp)} HP", 540, 232, 44, color=(.8, .82, .9), bold=False)
        left = int(self.blocks[:, 4].clip(0).sum())
        kit.bar(c, 240, 320, 600, 14, 1 - left / self.total_hp, GOLD)
        if self.win_t is not None and t > self.win_t:
            a = min(1, (t - self.win_t) * 3)
            c.text("CLEARED!", 540, 1000, 120, color=tuple(GOLD), alpha=a)
