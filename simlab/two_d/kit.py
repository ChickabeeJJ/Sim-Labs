"""Shared look-and-feel pieces for the escalation-format 2D templates:
procedural noise, RGBA sprite stamping, glass containers, spark bursts, UI chips/bars."""
from __future__ import annotations

import math

import cv2
import numpy as np

from simlab.two_d.canvas import hex2rgb, hsv

W, H = 1080, 1920


def noise(h, w, cell, rng, octaves=3):
    """Smooth value noise in [0,1], (h,w) float32."""
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        c = max(2, int(cell / (2 ** o)))
        g = rng.random((h // c + 3, w // c + 3)).astype(np.float32)
        up = cv2.resize(g, ((w // c + 3) * c, (h // c + 3) * c), interpolation=cv2.INTER_CUBIC)[:h, :w]
        out += amp * up
        tot += amp
        amp *= 0.5
    out /= tot
    lo, hi = np.percentile(out, 1), np.percentile(out, 99)
    return np.clip((out - lo) / (hi - lo + 1e-6), 0, 1)


def sphere_sprite(r, albedo, spec=0.45, light=(-0.45, -0.55, 0.70), ambient=0.35, emissive=False):
    """albedo: (2R+1,2R+1,3) float texture (already sized) or rgb. Returns (rgb, alpha) sprite
    of a lit sphere of radius r (sub-pixel anti-aliased edge)."""
    R = int(math.ceil(r)) + 1
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.sqrt(xx * xx + yy * yy)
    a = np.clip(r - d + 0.5, 0, 1)
    nx, ny = xx / r, yy / r
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    alb = np.asarray(albedo, np.float32)
    if alb.ndim == 1:
        alb = np.broadcast_to(alb, (2 * R + 1, 2 * R + 1, 3))
    if emissive:
        limb = (0.75 + 0.35 * nz)[..., None]
        rgb = alb * limb
    else:
        lam = np.clip(nx * light[0] + ny * light[1] + nz * light[2], 0, 1)
        hx, hy = nx + 0.36, ny + 0.42
        sp = spec * np.exp(-(hx * hx + hy * hy) / 0.03)
        fres = 0.22 * (1 - nz) ** 3
        rgb = alb * (ambient + (1 - ambient) * lam)[..., None] + (sp + fres)[..., None]
    return rgb.astype(np.float32), a[..., None].astype(np.float32)


def stamp(img, sprite, x, y, alpha=1.0, additive=False):
    """Blend an (rgb, a) sprite centred at (x, y) (integer placement)."""
    rgb, a = sprite
    R = rgb.shape[0] // 2
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = x - R, y - R, x + R + 1, y + R + 1
    h, w = img.shape[:2]
    if x1 <= 0 or y1 <= 0 or x0 >= w or y0 >= h:
        return
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = rgb.shape[1] - max(0, x1 - w), rgb.shape[0] - max(0, y1 - h)
    reg = img[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]
    aa = a[sy0:sy1, sx0:sx1] * alpha
    if additive:
        reg += aa * rgb[sy0:sy1, sx0:sx1]
    else:
        reg -= aa * (reg - rgb[sy0:sy1, sx0:sx1])


def rotate_sprite(sprite, ang_deg):
    rgb, a = sprite
    n = rgb.shape[0]
    M = cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), ang_deg, 1.0)
    return (cv2.warpAffine(rgb, M, (n, n), flags=cv2.INTER_LINEAR),
            cv2.warpAffine(a, M, (n, n), flags=cv2.INTER_LINEAR)[..., None])


def glass_walls(c, pts, width=14, tint=(0.75, 0.85, 1.0), closed=False, glow=0.25):
    """A glassy wall: soft dark body, bright thin highlight, faint glow."""
    pts = [tuple(map(float, p)) for p in pts]
    if closed:
        pts = pts + [pts[0]]
    tint = np.asarray(tint, np.float32)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        c.line(x0, y0, x1, y1, width, tint * 0.35, alpha=0.55)
        c.line(x0, y0, x1, y1, max(2.0, width * 0.22), tint, alpha=0.95)
        if glow > 0:
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 40))
            for k in range(n + 1):
                c.glow_dot(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, width * 1.6, tint, glow * 0.35)


class Sparks:
    """Cheap particle bursts (additive dots with gravity and fade)."""

    def __init__(self, rng, gravity=1400.0):
        self.rng, self.g = rng, gravity
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.c = np.zeros((0, 3), np.float32)
        self.t0 = np.zeros(0)
        self.life = np.zeros(0)

    def burst(self, x, y, color, n=40, speed=520.0, life=0.7, t=0.0, spread=2 * math.pi, dir_ang=0.0):
        ang = dir_ang + self.rng.uniform(-spread / 2, spread / 2, n)
        sp = speed * self.rng.uniform(0.35, 1.0, n)
        self.p = np.vstack([self.p, np.c_[np.full(n, x), np.full(n, y)]])
        self.v = np.vstack([self.v, np.c_[np.cos(ang) * sp, np.sin(ang) * sp]])
        col = np.asarray(color, np.float32).reshape(-1, 3)
        self.c = np.vstack([self.c, np.repeat(col, n, 0) if len(col) == 1 else col[:n]])
        self.t0 = np.r_[self.t0, np.full(n, t)]
        self.life = np.r_[self.life, life * self.rng.uniform(0.6, 1.0, n)]

    def step(self, dt, t):
        if not len(self.p):
            return
        keep = (t - self.t0) < self.life
        self.p, self.v, self.c, self.t0, self.life = self.p[keep], self.v[keep], self.c[keep], self.t0[keep], self.life[keep]
        self.v[:, 1] += self.g * dt
        self.v *= (1 - 1.5 * dt)
        self.p += self.v * dt

    def draw(self, c, t, size=1.0):
        if not len(self.p):
            return
        f = np.clip(1 - (t - self.t0) / self.life, 0, 1)[:, None]
        cols = self.c * f
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            c.splat(self.p[:, 0] + dx * size, self.p[:, 1] + dy * size, cols * 0.9, glow=0.5)


def pill(c, x, y, text, size=40, fg=(1, 1, 1), bg=(1, 1, 1), bg_alpha=0.12, pad=22, bold=True):
    """Rounded label chip."""
    from simlab.two_d.canvas import _text_mask
    m = _text_mask(str(text), int(size), bold)
    hw, hh = m.shape[1] / 2 + pad, m.shape[0] / 2 + pad * 0.55
    c.rect(x, y, hw, hh, bg, alpha=bg_alpha, radius=hh)
    c.text(text, x, y, size, color=fg, bold=bold)
    return hw


def bar(c, x, y, w, h, frac, color, bg=(1, 1, 1), bg_alpha=0.12):
    c.rect(x + w / 2, y, w / 2, h / 2, bg, alpha=bg_alpha, radius=h / 2)
    if frac > 0.002:
        fw = max(h, w * min(1.0, frac))
        c.rect(x + fw / 2, y, fw / 2, h / 2, color, radius=h / 2)


def shake(t, t_hit, amp=14.0, dur=0.35, seed=0):
    """Camera-shake offset (dx, dy) after a hit at t_hit."""
    k = t - t_hit
    if k < 0 or k > dur:
        return 0.0, 0.0
    e = (1 - k / dur) ** 2
    return amp * e * math.sin(k * 90 + seed), amp * e * math.cos(k * 77 + seed * 1.7)


def col(hexs):
    return hex2rgb(hexs)


__all__ = ["noise", "sphere_sprite", "stamp", "rotate_sprite", "glass_walls", "Sparks", "pill", "bar",
           "shake", "col", "hsv", "W", "H"]
