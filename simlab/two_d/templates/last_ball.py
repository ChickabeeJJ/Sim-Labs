"""Last ball standing: 8-12 coloured balls bounce inside a spinning ring with one gap.
A ball that flies out through the gap is eliminated; the last ball inside wins.
Pick-your-colour elimination races are trending (Dec 2026), and it reuses what works on this
channel (ball escape: 1,391 / 1,133 views). Added 2026-12-19."""
import math

import numpy as np

from simlab.common.audio import scale_freq
from simlab.two_d.canvas import hex2rgb

NAME = "last_ball"
CX, CY = 540, 1010
R0 = 420.0

TEAMS = [("Red", "#ff2d3c"), ("Orange", "#ff8a00"), ("Yellow", "#ffe100"), ("Lime", "#8cff00"),
         ("Green", "#00d35a"), ("Cyan", "#00e5ff"), ("Blue", "#2a6bff"), ("Purple", "#9b3cff"),
         ("Pink", "#ff4fd8"), ("White", "#f4f4f8"), ("Teal", "#00b3a0"), ("Gold", "#ffc531")]


def sample_params(rng):
    n = int(rng.choice([8, 10, 12]))
    idx = sorted(rng.choice(len(TEAMS), n, replace=False).tolist())
    return {"n": n, "teams": idx, "gap_half": float(rng.uniform(0.16, 0.24)), "omega": float(rng.uniform(0.6, 1.2)) * float(rng.choice([-1, 1])),
            "speed": float(rng.uniform(620, 820)), "ball_r": float(rng.uniform(26, 34)), "seed": int(rng.integers(1 << 30)),
            "timbre": str(rng.choice(["mallet", "bell", "glass"])), "scale": str(rng.choice(["pentatonic", "major", "lydian"])),
            "root": float(rng.choice([196.0, 220.0, 261.6])), "bg": str(rng.choice(["#07080c", "#050a18", "#0d0710"]))}


class Sparks:
    """Small additive particle bursts (kept here: two_d.kit needs OpenCV)."""

    def __init__(self, rng, gravity=900.0):
        self.rng, self.g = rng, gravity
        self.p, self.v = np.zeros((0, 2)), np.zeros((0, 2))
        self.c = np.zeros((0, 3), np.float32)
        self.t0, self.life = np.zeros(0), np.zeros(0)

    def burst(self, x, y, color, n=40, speed=520.0, life=0.7, t=0.0):
        ang = self.rng.uniform(0, 2 * math.pi, n)
        sp = speed * self.rng.uniform(0.35, 1.0, n)
        self.p = np.vstack([self.p, np.c_[np.full(n, x), np.full(n, y)]])
        self.v = np.vstack([self.v, np.c_[np.cos(ang) * sp, np.sin(ang) * sp]])
        self.c = np.vstack([self.c, np.repeat(np.asarray(color, np.float32).reshape(1, 3), n, 0)])
        self.t0 = np.r_[self.t0, np.full(n, t)]
        self.life = np.r_[self.life, life * self.rng.uniform(0.6, 1.0, n)]

    def step(self, dt, t):
        if not len(self.p):
            return
        k = (t - self.t0) < self.life
        self.p, self.v, self.c, self.t0, self.life = self.p[k], self.v[k], self.c[k], self.t0[k], self.life[k]
        self.v[:, 1] += self.g * dt
        self.v *= (1 - 1.5 * dt)
        self.p += self.v * dt

    def draw(self, c, t, size=1.0):
        if not len(self.p):
            return
        f = np.clip(1 - (t - self.t0) / self.life, 0, 1)[:, None]
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            c.splat(self.p[:, 0] + dx * size, self.p[:, 1] + dy * size, self.c * f * 0.9, glow=0.5)


class Sim:
    fps = 60
    max_seconds = 55
    hold_seconds = 2.6
    voices = 4

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        n = P["n"]
        self.names = [TEAMS[i][0] for i in P["teams"]]
        self.col = [hex2rgb(TEAMS[i][1]) for i in P["teams"]]
        r = P["ball_r"]
        # start packed near the centre, random directions, equal speed
        a0 = rng.uniform(0, 2 * math.pi, n)
        rad = np.sqrt(rng.uniform(0, 1, n)) * (R0 * 0.45)
        self.p = np.c_[CX + rad * np.cos(a0), CY + rad * np.sin(a0)]
        self._unoverlap(r)
        a = rng.uniform(0, 2 * math.pi, n)
        self.v = np.c_[np.cos(a), np.sin(a)] * P["speed"]
        self.r = r
        self.alive = np.ones(n, bool)       # still inside
        self.out = []                       # (name index, time) in elimination order
        self.falling = {}                   # escaped balls flying off: i -> [pos, vel]
        self.gap_half = P["gap_half"]
        self.sparks = Sparks(rng, gravity=900)
        self.events, self.note_i = [], 0
        self.win_t = None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": 0.05}
        self.hist = [[] for _ in range(n)]

    def _unoverlap(self, r):
        for _ in range(200):
            moved = False
            for i in range(len(self.p)):
                for j in range(i + 1, len(self.p)):
                    d = self.p[j] - self.p[i]
                    L = math.hypot(*d)
                    if L < 2 * r + 2:
                        u = d / (L or 1)
                        self.p[i] -= u * (2 * r + 2 - L) / 2
                        self.p[j] += u * (2 * r + 2 - L) / 2
                        moved = True
            if not moved:
                break

    @property
    def done(self):
        return self.win_t is not None and self.t > self.win_t + 0.6

    def gap_angle(self, t):
        return (self.P["omega"] * t) % (2 * math.pi)

    def _bounce_note(self, i, sp):
        step = [0, 2, 4, 1, 3, 5, 2, 4][self.note_i % 8] + len(self.out) % 3
        self.note_i += 1
        self.events.append({"t": self.t, "kind": "note", "timbre": self.P["timbre"],
                            "pitch": scale_freq(step + 5, self.P["root"], self.P["scale"]),
                            "intensity": min(1, .45 + sp / 3000), "pan": (self.p[i, 0] - CX) / 600})

    def step(self, dt):
        P, r = self.P, self.r
        sub = 4
        h = dt / sub
        for _ in range(sub):
            idx = np.nonzero(self.alive)[0]
            self.p[idx] += self.v[idx] * h
            # ball-ball (elastic, equal mass)
            for a_ in range(len(idx)):
                i = idx[a_]
                for j in idx[a_ + 1:]:
                    d = self.p[j] - self.p[i]
                    L = math.hypot(*d)
                    if L < 2 * r and L > 1e-6:
                        u = d / L
                        rel = np.dot(self.v[i] - self.v[j], u)
                        if rel > 0:
                            self.v[i] -= rel * u
                            self.v[j] += rel * u
                            if self.rng.random() < .5:
                                self._bounce_note(i, rel)
                        over = 2 * r - L
                        self.p[i] -= u * over / 2
                        self.p[j] += u * over / 2
            # wall with a gap
            ga = self.gap_angle(self.t)
            for i in idx:
                d = self.p[i] - (CX, CY)
                L = math.hypot(*d)
                if L + r < R0:
                    continue
                ang = math.atan2(d[1], d[0])
                diff = abs((ang - ga + math.pi) % (2 * math.pi) - math.pi)
                # the gap must be wide enough for the whole ball to pass
                if self.win_t is None and diff < self.gap_half - r / R0 * 0.8:     # the gap closes once there is a winner
                    if L > R0 + r:          # fully through: eliminated
                        self._eliminate(i)
                    continue
                if L + r >= R0:
                    u = d / L
                    vn = np.dot(self.v[i], u)
                    if vn > 0:
                        self.v[i] -= 2 * vn * u
                        # tiny random deflection so no ball gets stuck in a periodic orbit
                        a = self.rng.normal(0, 0.06)
                        c_, s_ = math.cos(a), math.sin(a)
                        self.v[i] = np.array([c_ * self.v[i][0] - s_ * self.v[i][1], s_ * self.v[i][0] + c_ * self.v[i][1]])
                        self._bounce_note(i, abs(vn))
                    self.p[i] = (CX, CY) + u * (R0 - r)
            # constant speed (no energy drift)
            sp = np.linalg.norm(self.v[idx], axis=1, keepdims=True)
            self.v[idx] *= P["speed"] / np.maximum(sp, 1e-6)
            self.t += h
        self.t -= dt                      # base driver owns the clock
        # eliminated balls fall off screen
        for i, (pp, vv) in list(self.falling.items()):
            vv[1] += 1600 * dt
            pp += vv * dt
            if pp[1] > 2100:
                del self.falling[i]
        # pacing: widen the gap so the last ball is found by ~45 s
        left = int(self.alive.sum())
        if left > 1 and self.t > 3:
            need = (left - 1) / max(1.0, 45 - self.t)
            have = len(self.out) / self.t
            if have < need:
                self.gap_half = min(1.2, self.gap_half + 0.08 * dt)
        self.sparks.step(dt, self.t)
        for k in range(len(self.p)):
            self.hist[k].append(self.p[k].copy())
            del self.hist[k][:-8]

    def _eliminate(self, i):
        self.alive[i] = False
        self.out.append((i, self.t))
        self.falling[i] = [self.p[i].copy(), self.v[i].copy() * 0.6]
        self.sparks.burst(self.p[i, 0], self.p[i, 1], self.col[i], n=70, speed=600, life=0.8, t=self.t)
        self.events.append({"t": self.t, "kind": "pop", "intensity": .7})
        left = int(self.alive.sum())
        self.events.append({"t": self.t + .03, "kind": "note", "timbre": "bell", "intensity": .6,
                            "pitch": scale_freq(12 - min(left, 8), self.P["root"], self.P["scale"])})
        if left == 1 and self.win_t is None:
            self.win_t = self.t
            w = int(np.nonzero(self.alive)[0][0])
            for q in range(5):
                self.events.append({"t": self.t + .2 + q * .14, "kind": "note", "timbre": "bell", "intensity": .7,
                                    "pitch": scale_freq(7 + q * 2, self.P["root"], self.P["scale"])})
            self.sparks.burst(self.p[w, 0], self.p[w, 1], self.col[w], n=160, speed=900, life=1.4, t=self.t)

    def quality(self):
        return self.win_t is not None and 15 < self.win_t < 50

    def winner(self):
        w = np.nonzero(self.alive)[0]
        return self.names[int(w[0])] if len(w) == 1 else None

    def facts(self):
        return {"balls": self.P["n"], "winner": self.winner(), "first_out": self.names[self.out[0][0]] if self.out else None,
                "colors": self.names, "seconds": round(self.win_t or self.t, 1)}

    def draw(self, c, t):
        ga = self.gap_angle(t)
        gaps = [(ga, self.gap_half)] if self.win_t is None else []
        c.ring(CX, CY, R0 + 7, 14, (0.92, 0.94, 1.0), gaps=gaps, glow=.35)
        self.sparks.draw(c, t, size=1.6)
        for i in range(len(self.p)):
            if self.alive[i]:
                for j, q in enumerate(self.hist[i][:-1]):
                    a = (j + 1) / len(self.hist[i]) * .25
                    c.circle(q[0], q[1], self.r * (0.6 + 0.4 * (j + 1) / len(self.hist[i])), self.col[i], alpha=a)
                c.circle(self.p[i, 0], self.p[i, 1], self.r, self.col[i], glow=.5)
            elif i in self.falling:
                pp = self.falling[i][0]
                c.circle(pp[0], pp[1], self.r, self.col[i] * 0.55)
        # HUD
        win = self.winner()
        if win and self.win_t is not None:
            w = int(np.nonzero(self.alive)[0][0])
            c.text(f"{win.upper()} WINS!", 540, 280, 96, color=tuple(self.col[w]))
        else:
            c.text("Last ball inside wins", 540, 250, 66)
            c.text("Comment your color before it ends", 540, 335, 38, color=(.75, .75, .8), bold=False)
        # roster: colours still in, crossed when out
        n = len(self.p)
        cols_ = 4
        out_set = {i for i, _ in self.out}
        for k in range(n):
            row, cc = divmod(k, cols_)
            x = 540 + (cc - (cols_ - 1) / 2) * (1000 / cols_)
            y = 1560 + row * 92
            col = self.col[k] if k not in out_set else self.col[k] * 0.3
            c.circle(x - 70, y, 16, col)
            c.text(self.names[k], x + 6, y, 36, color=tuple(col if k not in out_set else (0.4, 0.4, 0.45)), anchor="mm", bold=True)
            if k in out_set:
                c.line(x - 95, y, x + 70, y, 4, (0.85, 0.2, 0.25))
        left = int(self.alive.sum())
        c.text(f"{left} left", 540, 1840, 44, color=(.85, .85, .9))
