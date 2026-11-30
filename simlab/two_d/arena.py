"""Ring arena physics: balls inside concentric rotating rings with gaps.

Vectorised over balls. Only the innermost alive ring collides (all balls are
always inside it), which is exactly how the 'can the ball escape' videos
behave. Ball-ball collisions are optional (O(n^2) only for small n).
"""
from __future__ import annotations

import math

import numpy as np

from simlab.two_d.canvas import hsv


class Ring:
    __slots__ = ("r", "gap_phase", "gap_half", "omega", "color", "alive", "width")

    def __init__(self, r, gap_phase, gap_half, omega, color, width=6.0):
        self.r, self.gap_phase, self.gap_half, self.omega = r, gap_phase, gap_half, omega
        self.color, self.alive, self.width = np.asarray(color, np.float32), True, width

    def gap_angle(self, t):
        return self.gap_phase + self.omega * t


class Arena:
    def __init__(self, cx, cy, rings, gravity=0.0, speed=None, restitution=1.0,
                 grow=0.0, speed_gain=0.0, max_radius=None, collide_balls=False):
        self.cx, self.cy = cx, cy
        self.rings = rings
        self.g = gravity
        self.speed = speed          # if set, speed renormalised (energy-conserving look)
        self.e = restitution
        self.grow = grow
        self.speed_gain = speed_gain
        self.max_radius = max_radius
        self.collide_balls = collide_balls
        self.p = np.zeros((0, 2), np.float64)
        self.v = np.zeros((0, 2), np.float64)
        self.r = np.zeros(0, np.float64)
        self.col = np.zeros((0, 3), np.float32)
        self.trail = []  # optional history for drawing

    # ------------------------------------------------------------------ balls
    def add_balls(self, p, v, r, col):
        self.p = np.vstack([self.p, np.atleast_2d(p)])
        self.v = np.vstack([self.v, np.atleast_2d(v)])
        self.r = np.concatenate([self.r, np.atleast_1d(r).astype(np.float64)])
        self.col = np.vstack([self.col, np.atleast_2d(col).astype(np.float32)])

    def keep(self, mask):
        self.p, self.v, self.r, self.col = self.p[mask], self.v[mask], self.r[mask], self.col[mask]

    def inner(self):
        for i, ring in enumerate(self.rings):
            if ring.alive:
                return i, ring
        return None, None

    # ------------------------------------------------------------------ step
    def step(self, dt, t, substeps=8):
        """Returns list of (kind, info) collisions: ("bounce", idx, speed, angle),
        ("escape", ring_index, ball_index)."""
        out = []
        h = dt / substeps
        for s in range(substeps):
            ts = t + s * h
            if self.g:
                self.v[:, 1] += self.g * h
            self.p += self.v * h
            if self.collide_balls and len(self.p) > 1:
                self._ball_ball(out)
            ri, ring = self.inner()
            if ring is None or len(self.p) == 0:
                continue
            rel = self.p - (self.cx, self.cy)
            dist = np.hypot(rel[:, 0], rel[:, 1])
            lim = ring.r - ring.width / 2 - self.r
            hit = np.nonzero(dist > lim)[0]
            if len(hit) == 0:
                continue
            gap = ring.gap_angle(ts)
            ang = np.arctan2(rel[hit, 1], rel[hit, 0])
            diff = np.abs((ang - gap + np.pi) % (2 * np.pi) - np.pi)
            fits = diff < (ring.gap_half - self.r[hit] / ring.r * 0.9)
            if fits.any() and ring.gap_half > 0:
                ring.alive = False
                out.append(("escape", ri, int(hit[np.argmax(fits)])))
                continue
            for k, i in enumerate(hit):
                n = rel[i] / (dist[i] + 1e-9)
                vn = self.v[i] @ n
                if vn > 0:
                    # moving wall: tangential velocity of ring adds a little spin-kick
                    self.v[i] -= (1 + self.e) * vn * n
                    if self.speed:
                        sp = np.hypot(*self.v[i]) + 1e-9
                        self.v[i] *= self.speed / sp
                    if self.speed_gain:
                        self.v[i] *= 1 + self.speed_gain
                        if self.speed:
                            self.speed *= 1 + self.speed_gain / max(1, len(self.p))
                    if self.grow:
                        cap = self.max_radius or ring.r
                        self.r[i] = min(self.r[i] + self.grow, cap)
                    out.append(("bounce", int(i), float(abs(vn)), float(ang[k])))
                # project back inside
                lim_i = ring.r - ring.width / 2 - self.r[i]
                if dist[i] > lim_i:
                    self.p[i] = (self.cx, self.cy) + n * max(lim_i - 0.01, 0)
        return out

    def _ball_ball(self, out):
        n = len(self.p)
        d = self.p[:, None, :] - self.p[None, :, :]
        dist = np.hypot(d[..., 0], d[..., 1]) + np.eye(n) * 1e9
        rr = self.r[:, None] + self.r[None, :]
        ii, jj = np.nonzero(np.triu(dist < rr, 1))
        for i, j in zip(ii, jj):
            nrm = (self.p[i] - self.p[j]) / dist[i, j]
            rv = (self.v[i] - self.v[j]) @ nrm
            overlap = rr[i, j] - dist[i, j]
            self.p[i] += nrm * overlap / 2
            self.p[j] -= nrm * overlap / 2
            if rv < 0:
                mi, mj = self.r[i] ** 2, self.r[j] ** 2
                imp = -(1 + self.e) * rv / (1 / mi + 1 / mj)
                self.v[i] += imp / mi * nrm
                self.v[j] -= imp / mj * nrm
                out.append(("ballhit", int(i), float(abs(rv)), 0.0))


def rainbow_rings(n, r_in, r_out, gap_half, omega, rng, hue0=None, width=6.0, alt=True, sat=0.75):
    hue0 = rng.random() if hue0 is None else hue0
    rings = []
    for k in range(n):
        f = k / max(1, n - 1)
        r = r_in + (r_out - r_in) * f
        w = omega * (1 if (k % 2 == 0 or not alt) else -1) * (1 + 0.15 * math.sin(k))
        rings.append(Ring(r, rng.uniform(0, 2 * math.pi), gap_half, w, hsv(hue0 + 0.8 * f, sat, 1.0), width))
    return rings


class Fragments:
    """Ring shards / sparks: simple ballistic particles that fade out."""

    def __init__(self):
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.c = np.zeros((0, 3), np.float32)
        self.life = np.zeros(0)
        self.max_life = np.zeros(0)

    def burst_ring(self, cx, cy, r, color, gap, gap_half, rng, n=180, speed=420):
        a = rng.uniform(0, 2 * np.pi, n)
        diff = np.abs((a - gap + np.pi) % (2 * np.pi) - np.pi)
        a = a[diff > gap_half]
        p = np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)
        out = np.stack([np.cos(a), np.sin(a)], 1)
        v = out * rng.uniform(.3, 1, (len(a), 1)) * speed + rng.normal(0, 40, (len(a), 2))
        self._add(p, v, np.repeat(np.atleast_2d(color), len(a), 0), rng.uniform(.6, 1.4, len(a)))

    def burst_point(self, x, y, color, rng, n=40, speed=300):
        a = rng.uniform(0, 2 * np.pi, n)
        p = np.repeat([[x, y]], n, 0).astype(float)
        v = np.stack([np.cos(a), np.sin(a)], 1) * rng.uniform(.2, 1, (n, 1)) * speed
        self._add(p, v, np.repeat(np.atleast_2d(color), n, 0), rng.uniform(.3, .8, n))

    def _add(self, p, v, c, life):
        self.p, self.v = np.vstack([self.p, p]), np.vstack([self.v, v])
        self.c = np.vstack([self.c, c]).astype(np.float32)
        self.life, self.max_life = np.concatenate([self.life, life]), np.concatenate([self.max_life, life])

    def step(self, dt, g=600):
        if not len(self.p):
            return
        self.v[:, 1] += g * dt
        self.v *= 0.995
        self.p += self.v * dt
        self.life -= dt
        m = self.life > 0
        self.p, self.v, self.c, self.life, self.max_life = self.p[m], self.v[m], self.c[m], self.life[m], self.max_life[m]

    def draw(self, canvas, size=2.2):
        if not len(self.p):
            return
        a = (self.life / self.max_life)[:, None]
        for dx in (-0.6, 0.6):
            for dy in (-0.6, 0.6):
                canvas.splat(self.p[:, 0] + dx * size, self.p[:, 1] + dy * size, self.c * a * 0.9, glow=0.25)
