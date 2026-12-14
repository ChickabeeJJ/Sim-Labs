"""Tiny anti-aliased numpy rasteriser tuned for clean 'satisfying sim' looks.

All drawing works in float32 RGB (0..1+) on a 1080x1920 canvas; shapes are
drawn with signed-distance coverage inside their bounding box, so a frame
with hundreds of shapes stays fast. Glow is a blurred additive layer.
"""
from __future__ import annotations

import colorsys
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

try:  # optional fast path (installed on CI)
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

W, H = 1080, 1920
FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"


def hex2rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i: i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


def hsv(h, s=0.85, v=1.0):
    return np.array(colorsys.hsv_to_rgb(h % 1.0, s, v), dtype=np.float32)


PALETTES = {
    # background, foreground/ring, accent list (cycled)
    "midnight": ("#07080c", "#e8ecf4", None),
    "ink": ("#0b0b10", "#f2f2f2", None),
    "deep_blue": ("#050a18", "#dbe7ff", None),
    "charcoal": ("#111114", "#fafafa", None),
    "plum": ("#0d0710", "#f6e9ff", None),
}


@lru_cache(maxsize=64)
def _font(size, bold=True):
    name = "Inter-Bold.otf" if bold else "Inter-SemiBold.otf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


@lru_cache(maxsize=512)
def _text_mask(text, size, bold=True):
    f = _font(size, bold)
    l, t, r, b = f.getbbox(text)
    img = Image.new("L", (r - l + 4, b - t + 4), 0)
    ImageDraw.Draw(img).text((2 - l, 2 - t), text, font=f, fill=255)
    return np.asarray(img, dtype=np.float32) / 255.0


class Canvas:
    def __init__(self, bg="#07080c", w=W, h=H, vignette=True):
        self.w, self.h = w, h
        bgc = hex2rgb(bg) if isinstance(bg, str) else np.asarray(bg, np.float32)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        base = np.ones((h, w, 3), np.float32) * bgc
        if vignette:
            d = np.sqrt(((xx - w / 2) / w) ** 2 + ((yy - h / 2) / h) ** 2)
            base *= (1.08 - 0.45 * d ** 1.6)[..., None]
            base += np.float32(0.012) * np.exp(-(d / 0.35) ** 2)[..., None]
        self.bg = base
        self.img = base.copy()
        self.glow = np.zeros((h // 2, w // 2, 3), np.float32)
        self.trail = None
        self._ring_cache = {}
        self._out = np.empty((h, w, 3), np.float32)

    # ------------------------------------------------------------------ frame
    def clear(self):
        self.img[:] = self.bg
        self.glow[:] = 0

    def enable_trails(self):
        self.trail = np.zeros_like(self.img)

    def fade_trails(self, keep=0.92):
        if self.trail is not None:
            self.trail *= keep

    def finish(self, glow_sigma=10, glow_gain=1.0, exposure=1.0):
        out = self._out
        np.copyto(out, self.img)
        if self.trail is not None:
            out += self.trail
        if glow_gain > 0 and self.glow.max() > 0.002:
            if cv2 is not None:
                g = cv2.GaussianBlur(self.glow, (0, 0), glow_sigma / 2)
                out += cv2.resize(g, (self.w, self.h), interpolation=cv2.INTER_LINEAR) * glow_gain
            else:
                g = ndimage.gaussian_filter(self.glow, sigma=(glow_sigma / 2, glow_sigma / 2, 0), truncate=2.5)
                out += np.repeat(np.repeat(g * glow_gain, 2, axis=0), 2, axis=1)[: self.h, : self.w]
        if exposure != 1.0:
            out *= exposure
        # gentle shoulder so additive glow never clips harshly
        hi = out > 0.8
        if hi.any():
            out[hi] = 0.8 + (out[hi] - 0.8) / (1 + (out[hi] - 0.8) * 0.9)
        np.clip(out, 0, 1, out=out)
        out *= 255
        out += 0.5
        return out.astype(np.uint8)

    # ------------------------------------------------------------------ helpers
    def _box(self, x0, y0, x1, y1):
        x0, y0 = max(0, int(math.floor(x0))), max(0, int(math.floor(y0)))
        x1, y1 = min(self.w, int(math.ceil(x1)) + 1), min(self.h, int(math.ceil(y1)) + 1)
        if x1 <= x0 or y1 <= y0:
            return None
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        return x0, y0, x1, y1, xx + 0.5, yy + 0.5

    def _blend(self, target, box, cov, color, alpha, additive=False):
        x0, y0, x1, y1 = box[:4]
        a = (cov * alpha)[..., None]
        col = np.asarray(color, np.float32)
        if additive:
            target[y0:y1, x0:x1] += a * col
        else:
            region = target[y0:y1, x0:x1]
            region *= (1 - a)
            region += a * col

    # ------------------------------------------------------------------ shapes
    def circle(self, x, y, r, color, alpha=1.0, glow=0.0, layer=None, additive=False):
        b = self._box(x - r - 1, y - r - 1, x + r + 1, y + r + 1)
        if b is None:
            return
        d = np.sqrt((b[4] - x) ** 2 + (b[5] - y) ** 2)
        cov = np.clip(r - d + 0.5, 0, 1)
        self._blend(self.img if layer is None else layer, b, cov, color, alpha, additive)
        if glow > 0:
            self.glow_dot(x, y, r * 1.6, color, glow)

    def _ring_geom(self, x, y, r, width, scale=1):
        key = (round(x, 1), round(y, 1), round(r, 1), round(width, 2), scale)
        g = self._ring_cache.get(key)
        if g is None:
            xs, ys, rs, ws = x / scale, y / scale, r / scale, max(width / scale, 1.0)
            H, Wd = (self.h, self.w) if scale == 1 else self.glow.shape[:2]
            pad = ws + 2
            x0, x1 = max(0, int(xs - rs - pad)), min(Wd, int(xs + rs + pad) + 1)
            y0, y1 = max(0, int(ys - rs - pad)), min(H, int(ys + rs + pad) + 1)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            dx, dy = xx + 0.5 - xs, yy + 0.5 - ys
            d = np.sqrt(dx * dx + dy * dy)
            cov = np.clip(ws / 2 - np.abs(d - rs) + 0.5, 0, 1) if scale == 1 else np.clip(ws - np.abs(d - rs), 0, 1)
            m = cov > 0
            g = (yy[m].astype(np.int32), xx[m].astype(np.int32), cov[m].astype(np.float32),
                 np.arctan2(dy[m], dx[m]).astype(np.float32), rs)
            if len(self._ring_cache) > 400:
                self._ring_cache.clear()
            self._ring_cache[key] = g
        return g

    def ring(self, x, y, r, width, color, alpha=1.0, gaps=(), glow=0.0, rotation=0.0):
        """gaps: list of (center_angle, half_width_angle) in radians (world frame)."""
        col = np.asarray(color, np.float32)
        for scale, target, gain in ((1, self.img, alpha), (2, self.glow, glow)):
            if gain <= 0:
                continue
            yy, xx, cov, ang, rs = self._ring_geom(x, y, r, width, scale)
            if gaps:
                cov = cov.copy()
                for (ca, hw) in gaps:
                    diff = np.abs((ang - ca + np.pi) % (2 * np.pi) - np.pi)
                    cov *= np.clip((diff - hw) * rs + 0.5, 0, 1)
            a = (cov * gain)[:, None]
            if scale == 1:
                target[yy, xx] = target[yy, xx] * (1 - a) + a * col
            else:
                target[yy, xx] += a * col

    def ellipse_outline(self, cx, cy, ax, ay, width, color, alpha=1.0, glow=0.0):
        """Thin ellipse outline (cached geometry). ax, ay = semi-axes in px."""
        key = ("ell", cx, cy, ax, ay, width)
        g = self._ring_cache.get(key)
        if g is None:
            pad = width + 3
            x0, x1 = max(0, int(cx - ax - pad)), min(self.w, int(cx + ax + pad) + 1)
            y0, y1 = max(0, int(cy - ay - pad)), min(self.h, int(cy + ay + pad) + 1)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            px, py = xx + 0.5 - cx, yy + 0.5 - cy
            k0 = np.sqrt((px / ax) ** 2 + (py / ay) ** 2)
            k1 = np.sqrt((px / ax ** 2) ** 2 + (py / ay ** 2) ** 2) + 1e-9
            d = k0 * (k0 - 1) / k1
            cov = np.clip(width / 2 - np.abs(d) + 0.5, 0, 1)
            m = cov > 0
            g = (yy[m].astype(np.int32), xx[m].astype(np.int32), cov[m])
            self._ring_cache[key] = g
        yy, xx, cov = g
        a = (cov * alpha)[:, None]
        col = np.asarray(color, np.float32)
        self.img[yy, xx] = self.img[yy, xx] * (1 - a) + a * col
        if glow > 0:
            np.add.at(self.glow, (np.minimum(yy // 2, self.glow.shape[0] - 1), np.minimum(xx // 2, self.glow.shape[1] - 1)), a * col * glow * 0.5)

    def line(self, x0, y0, x1, y1, width, color, alpha=1.0, layer=None, additive=False):
        L = math.hypot(x1 - x0, y1 - y0)
        if L > 48 and abs(x1 - x0) > 24 and abs(y1 - y0) > 24:
            # long diagonal: draw as short chunks so each bounding box stays small
            k = int(L // 32) + 1
            for i in range(k):
                a, b = i / k, (i + 1) / k
                self._line(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a, x0 + (x1 - x0) * b, y0 + (y1 - y0) * b,
                           width, color, alpha, layer, additive, cap=False)
            return
        self._line(x0, y0, x1, y1, width, color, alpha, layer, additive)

    def _line(self, x0, y0, x1, y1, width, color, alpha=1.0, layer=None, additive=False, cap=True):
        r = width / 2
        b = self._box(min(x0, x1) - r - 1, min(y0, y1) - r - 1, max(x0, x1) + r + 1, max(y0, y1) + r + 1)
        if b is None:
            return
        px, py = b[4] - x0, b[5] - y0
        vx, vy = x1 - x0, y1 - y0
        L2 = vx * vx + vy * vy + 1e-9
        traw = (px * vx + py * vy) / L2
        t = np.clip(traw, 0, 1)
        d = np.sqrt((px - t * vx) ** 2 + (py - t * vy) ** 2)
        cov = np.clip(r - d + 0.5, 0, 1)
        if not cap:
            cov = np.where((traw >= 0) & (traw < 1), np.clip(r - np.abs(px * vy - py * vx) / math.sqrt(L2) + 0.5, 0, 1), 0)
        self._blend(self.img if layer is None else layer, b, cov, color, alpha, additive)

    def rect(self, cx, cy, hw, hh, color, angle=0.0, alpha=1.0, radius=0.0, outline=0.0, glow=0.0):
        ext = math.hypot(hw, hh) + 2
        b = self._box(cx - ext, cy - ext, cx + ext, cy + ext)
        if b is None:
            return
        c, s = math.cos(angle), math.sin(angle)
        px, py = b[4] - cx, b[5] - cy
        lx, ly = c * px + s * py, -s * px + c * py
        qx, qy = np.abs(lx) - (hw - radius), np.abs(ly) - (hh - radius)
        d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - radius
        cov = np.clip(-d + 0.5, 0, 1) if outline <= 0 else np.clip(outline / 2 - np.abs(d) + 0.5, 0, 1)
        self._blend(self.img, b, cov, color, alpha)
        if glow > 0:
            self.glow_dot(cx, cy, max(hw, hh) * 1.4, color, glow)

    def polyline(self, pts, width, color, alpha=1.0, layer=None, additive=False):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, color, alpha, layer, additive)

    _disc_cache = {}

    def _disc(self, r):
        key = round(r * 4) / 4
        m = Canvas._disc_cache.get(key)
        if m is None:
            R = int(math.ceil(key)) + 1
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
            m = (R, np.clip(key - np.sqrt(xx * xx + yy * yy) + 0.5, 0, 1)[..., None])
            Canvas._disc_cache[key] = m
        return m

    _shade_cache = {}

    def _shade(self, r):
        key = round(r * 4) / 4
        m = Canvas._shade_cache.get(key)
        if m is None:
            R = int(math.ceil(key)) + 1
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32) / max(key, 1)
            z = np.sqrt(np.clip(1 - xx * xx - yy * yy, 0, 1))
            lx, ly, lz = -0.45, -0.55, 0.70                        # key light from upper left
            lam = np.clip(xx * lx + yy * ly + z * lz, 0, 1)
            shade = (0.42 + 0.68 * lam)[..., None]
            hx, hy = xx + 0.38, yy + 0.42
            spec = (0.55 * np.exp(-(hx * hx + hy * hy) / 0.035))[..., None]
            rimlight = (0.18 * np.clip(xx * 0.5 + yy * 0.8, 0, 1) ** 3)[..., None]
            m = (shade.astype(np.float32), (spec + rimlight).astype(np.float32))
            Canvas._shade_cache[key] = m
        return m

    def discs(self, xs, ys, r, colors, rim=None, rim_w=2.0, layer=None, shaded=False):
        """Many same-size anti-aliased discs fast (stamped sprite; thousands per frame).
        colors: (n,3) or (3,); rim: optional outline colour drawn as a slightly larger disc."""
        tgt = self.img if layer is None else layer
        colors = np.asarray(colors, np.float32).reshape(-1, 3)
        if colors.shape[0] == 1:
            colors = np.repeat(colors, len(xs), axis=0)
        passes = [(r + rim_w, None)] if rim is not None else []
        passes.append((r, colors))
        rimc = None if rim is None else np.asarray(rim, np.float32)
        Hh, Ww = tgt.shape[:2]
        xi = np.round(np.asarray(xs)).astype(np.int64)
        yi = np.round(np.asarray(ys)).astype(np.int64)
        for rr, cols in passes:
            R, a = self._disc(rr)
            sh = self._shade(rr) if (shaded and cols is not None) else None
            for k in range(len(xi)):
                x, y = xi[k], yi[k]
                x0, y0, x1, y1 = x - R, y - R, x + R + 1, y + R + 1
                if x0 < 0 or y0 < 0 or x1 > Ww or y1 > Hh:
                    if x1 <= 0 or y1 <= 0 or x0 >= Ww or y0 >= Hh:
                        continue
                    sx0, sy0 = max(0, -x0), max(0, -y0)
                    sl = (slice(sy0, a.shape[0] - max(0, y1 - Hh)), slice(sx0, a.shape[1] - max(0, x1 - Ww)))
                    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(Ww, x1), min(Hh, y1)
                else:
                    sl = (slice(None), slice(None))
                aa = a[sl]
                reg = tgt[y0:y1, x0:x1]
                c = rimc if cols is None else cols[k]
                if sh is not None:
                    c = c * sh[0][sl] + sh[1][sl]
                reg -= aa * (reg - c)

    # ------------------------------------------------------------------ glow / particles
    def glow_dot(self, x, y, r, color, strength=1.0):
        gx, gy, gr = x / 2, y / 2, max(r / 2, 1)
        x0, y0 = max(0, int(gx - gr * 2)), max(0, int(gy - gr * 2))
        x1, y1 = min(self.glow.shape[1], int(gx + gr * 2) + 1), min(self.glow.shape[0], int(gy + gr * 2) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        f = np.exp(-((xx - gx) ** 2 + (yy - gy) ** 2) / (gr * gr))
        self.glow[y0:y1, x0:x1] += f[..., None] * np.asarray(color) * strength

    def splat(self, xs, ys, colors, intensity=1.0, target="img", glow=0.0):
        """Additive bilinear point splats (fast, for thousands of particles)."""
        xs = np.asarray(xs, np.float32)
        ys = np.asarray(ys, np.float32)
        colors = np.asarray(colors, np.float32).reshape(-1, 3)
        if colors.shape[0] == 1:
            colors = np.repeat(colors, len(xs), axis=0)
        buf = {"img": self.img, "trail": self.trail}[target]
        m = (xs >= 0) & (xs < self.w - 1) & (ys >= 0) & (ys < self.h - 1)
        xs, ys, colors = xs[m], ys[m], colors[m]
        x0, y0 = np.floor(xs).astype(int), np.floor(ys).astype(int)
        fx, fy = (xs - x0)[:, None], (ys - y0)[:, None]
        for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            np.add.at(buf, (y0 + dy, x0 + dx), colors * wgt * intensity)
        if glow > 0:
            gx, gy = (xs / 2).astype(int), (ys / 2).astype(int)
            np.add.at(self.glow, (np.clip(gy, 0, self.glow.shape[0] - 1), np.clip(gx, 0, self.glow.shape[1] - 1)), colors * glow)

    # ------------------------------------------------------------------ text
    def text(self, s, x, y, size=64, color=(1, 1, 1), anchor="mm", alpha=1.0, bold=True):
        m = _text_mask(str(s), int(size), bold)
        h, w = m.shape
        ox = {"l": 0, "m": w / 2, "r": w}[anchor[0]]
        oy = {"t": 0, "m": h / 2, "b": h}[anchor[1]]
        x0, y0 = int(round(x - ox)), int(round(y - oy))
        sx0, sy0 = max(0, -x0), max(0, -y0)
        x0c, y0c = max(0, x0), max(0, y0)
        x1c, y1c = min(self.w, x0 + w), min(self.h, y0 + h)
        if x1c <= x0c or y1c <= y0c:
            return
        cov = m[sy0: sy0 + (y1c - y0c), sx0: sx0 + (x1c - x0c)]
        self._blend(self.img, (x0c, y0c, x1c, y1c), cov, color, alpha)
