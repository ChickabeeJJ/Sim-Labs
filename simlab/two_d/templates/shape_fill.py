"""Multiplying balls inside a shape: every wall bounce spawns a copy (1 bounce = 2 balls), each
ball paints where it goes, until every reachable pixel of the shape is filled. Payoff: a
mosaic colour wave sweeps the finished shape. 12-20 s, seamless-feeling end.
The shape (heart, star, moon, ...) is a signed-distance field, so collisions follow any
outline exactly, corners included."""
import math

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d import hud
from simlab.two_d.canvas import hsv

NAME = "shape_fill"
W, H = 1080, 1920
CX, CY, S = 540, 1010, 430         # shape centre and half-size (px)
Q = 4                              # coverage grid downscale
HARD_LIMIT = 250000                # memory guard only; fills finish long before this

SHAPES = {   # name: (emoji for titles, label)
    "heart": ("❤️", "heart"), "star": ("⭐", "star"), "moon": ("\U0001F319", "moon"),
    "drop": ("\U0001F4A7", "drop"), "apple": ("\U0001F34E", "apple"), "house": ("\U0001F3E0", "house"),
    "gem": ("\U0001F48E", "gem"), "donut": ("\U0001F369", "donut"), "fish": ("\U0001F41F", "fish"),
    "bolt": ("⚡", "lightning bolt"), "bell": ("\U0001F514", "bell"), "mushroom": ("\U0001F344", "mushroom"),
    "cloud": ("☁️", "cloud"), "tree": ("\U0001F384", "tree"), "cat": ("\U0001F431", "cat"),
    "ghost": ("\U0001F47B", "ghost"), "clover": ("\U0001F340", "clover"), "crown": ("\U0001F451", "crown"),
}


def _pts(arr):
    return np.round(np.asarray(arr, np.float64) * S + (CX, CY)).astype(np.int32)


def shape_mask(name):
    """uint8 mask (255 inside) of a recognisable silhouette, drawn in unit coords [-1, 1]."""
    m = np.zeros((H, W), np.uint8)
    t = np.linspace(0, 2 * math.pi, 400)

    def poly(p):
        cv2.fillPoly(m, [_pts(p)], 255, cv2.LINE_8)

    def circ(x, y, r, val=255):
        cv2.circle(m, tuple(int(v) for v in _pts([[x, y]])[0]), int(r * S), val, -1)

    if name == "heart":
        x = 16 * np.sin(t) ** 3
        y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        poly(np.c_[x, y + 1.5] / 17.0)
    elif name == "star":
        a = np.arange(10) * math.pi / 5 - math.pi / 2
        rr = np.where(np.arange(10) % 2 == 0, 1.0, 0.42)
        poly(np.c_[rr * np.cos(a), rr * np.sin(a) + 0.08])
    elif name == "moon":
        circ(0, 0, 0.95)
        circ(0.42, -0.22, 0.78, 0)
    elif name == "drop":
        circ(0, 0.32, 0.62)
        poly([[-0.6, 0.18], [0, -1.0], [0.6, 0.18]])
    elif name == "apple":
        circ(-0.33, 0.12, 0.62)
        circ(0.33, 0.12, 0.62)
        circ(0, 0.55, 0.45)
        circ(0, -0.52, 0.2, 0)
        poly([[0.05, -0.55], [0.4, -1.0], [0.52, -0.9], [0.17, -0.48]])
    elif name == "house":
        poly([[-0.75, -0.05], [0, -0.85], [0.75, -0.05]])
        poly([[-0.6, -0.1], [0.6, -0.1], [0.6, 0.9], [-0.6, 0.9]])
        poly([[0.3, -0.6], [0.5, -0.6], [0.5, -0.25], [0.3, -0.25]])
    elif name == "gem":
        poly([[-0.95, -0.3], [-0.5, -0.8], [0.5, -0.8], [0.95, -0.3], [0, 0.95]])
    elif name == "donut":
        circ(0, 0, 0.95)
        circ(0, 0, 0.38, 0)
    elif name == "fish":
        cv2.ellipse(m, (CX - int(0.15 * S), CY), (int(0.72 * S), int(0.45 * S)), 0, 0, 360, 255, -1)
        poly([[0.45, 0], [0.98, -0.5], [0.98, 0.5]])
    elif name == "bolt":
        poly([[0.15, -1.0], [-0.6, 0.12], [-0.05, 0.12], [-0.25, 1.0], [0.62, -0.18], [0.08, -0.18], [0.35, -1.0]])
    elif name == "bell":
        circ(0, -0.2, 0.55)
        poly([[-0.55, -0.2], [0.55, -0.2], [0.85, 0.62], [-0.85, 0.62]])
        circ(0, 0.72, 0.17)
        circ(0, -0.85, 0.12)
    elif name == "mushroom":
        cv2.ellipse(m, (CX, CY - int(0.1 * S)), (int(0.95 * S), int(0.7 * S)), 0, 180, 360, 255, -1)
        poly([[-0.95, -0.1], [0.95, -0.1], [0.95, 0.0], [-0.95, 0.0]])
        poly([[-0.28, -0.05], [0.28, -0.05], [0.35, 0.92], [-0.35, 0.92]])
    elif name == "cloud":
        for (x, y, r) in [(-0.55, 0.2, 0.38), (-0.15, -0.12, 0.48), (0.35, -0.02, 0.42), (0.62, 0.3, 0.3),
                          (0.1, 0.32, 0.38), (-0.35, 0.38, 0.3)]:
            circ(x, y, r)
    elif name == "tree":
        poly([[0, -1.0], [-0.45, -0.38], [0.45, -0.38]])
        poly([[0, -0.6], [-0.7, 0.2], [0.7, 0.2]])
        poly([[0, -0.15], [-0.92, 0.72], [0.92, 0.72]])
        poly([[-0.15, 0.7], [0.15, 0.7], [0.15, 0.98], [-0.15, 0.98]])
    elif name == "cat":
        circ(0, 0.18, 0.72)
        poly([[-0.7, -0.05], [-0.62, -0.95], [-0.18, -0.48]])
        poly([[0.7, -0.05], [0.62, -0.95], [0.18, -0.48]])
    elif name == "ghost":
        circ(0, -0.25, 0.72)
        poly([[-0.72, -0.25], [0.72, -0.25], [0.72, 0.8], [-0.72, 0.8]])
        for k in range(4):                       # wavy hem
            circ(-0.54 + k * 0.36, 0.8, 0.18, 0)
        circ(-0.25, -0.3, 0.13, 0)
        circ(0.25, -0.3, 0.13, 0)
    elif name == "clover":
        for a in (0, math.pi / 2, math.pi, 1.5 * math.pi):
            circ(0.38 * math.cos(a), 0.38 * math.sin(a) - 0.1, 0.42)
        poly([[-0.05, 0.2], [0.05, 0.2], [0.3, 1.0], [0.18, 1.0]])
    elif name == "crown":
        poly([[-0.9, 0.6], [-0.9, -0.55], [-0.45, -0.05], [0, -0.8], [0.45, -0.05], [0.9, -0.55], [0.9, 0.6]])
        for x, y in [(-0.9, -0.62), (0, -0.88), (0.9, -0.62)]:
            circ(x, y, 0.11)
    return m


def sample_params(rng):
    return {"shape": str(rng.choice(sorted(SHAPES))), "r": float(rng.uniform(5.5, 6.5)), "speed": float(rng.uniform(165, 195)), "hue0": float(rng.random()), "hue_spread": float(rng.uniform(.25, .6)),
            "scale": str(rng.choice(["pentatonic", "lydian", "major"])), "root": float(rng.choice([220.0, 246.9, 261.6])),
            "bg": str(rng.choice(["#06070b", "#0a0a12", "#04081a"])), "neon": bool(rng.random() < 0.5)}


class Sim:
    fps = 60
    max_seconds = 45
    hold_seconds = 3.0          # the mosaic wave plays during the hold
    voices = 4

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        m = shape_mask(P["shape"])
        self.mask = m > 0
        inside = cv2.distanceTransform(m, cv2.DIST_L2, 5)
        outside = cv2.distanceTransform(255 - m, cv2.DIST_L2, 5)
        self.sdf = np.where(self.mask, -inside, outside).astype(np.float32)
        sm = cv2.GaussianBlur(self.sdf, (0, 0), 2.0)
        gx = cv2.Sobel(sm, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(sm, cv2.CV_32F, 0, 1, ksize=3)
        nn = np.sqrt(gx * gx + gy * gy) + 1e-6
        self.nx, self.ny = gx / nn, gy / nn
        r = P["r"]
        # target = every pixel a ball can actually paint (centres reachable at sdf <= -r, grown by r)
        reach = ((self.sdf <= -r) * 255).astype(np.uint8)
        iy0, ix0 = np.unravel_index(np.argmin(self.sdf), self.sdf.shape)
        nlab, lab = cv2.connectedComponents(reach)
        reach = ((lab == lab[iy0, ix0]) * 255).astype(np.uint8)   # only the part a ball can travel to
        k = 2 * int(r) + 1
        # for every pixel: nearest point a ball centre can reach (used to aim at the last holes)
        rq = cv2.resize(reach, (W // Q, H // Q), interpolation=cv2.INTER_NEAREST)
        _, lab = cv2.distanceTransformWithLabels((rq == 0).astype(np.uint8), cv2.DIST_L2, 5,
                                                 labelType=cv2.DIST_LABEL_PIXEL)
        zy, zx = np.nonzero(rq)
        self.near_x = np.r_[0, zx * Q + Q / 2][lab]
        self.near_y = np.r_[0, zy * Q + Q / 2][lab]
        paintable = cv2.dilate(reach, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))) > 0
        self.target_q = cv2.resize((paintable & self.mask).astype(np.uint8), (W // Q, H // Q),
                                   interpolation=cv2.INTER_AREA) > 0
        # judge only cells that are mostly paintable (edge slivers are covered by the stroke
        # antialiasing anyway and would otherwise leave a needle-hunt at 99.9%)
        full = cv2.resize(((paintable & self.mask) * 255).astype(np.uint8), (W // Q, H // Q),
                          interpolation=cv2.INTER_AREA) >= 128
        self.target_q = full if full.sum() > 0.9 * self.target_q.sum() else self.target_q
        self.n_target = int(self.target_q.sum())
        self.cov_q = np.zeros((H // Q, W // Q), np.uint8)
        self.paint = np.zeros((H, W, 3), np.uint8)
        # start: one ball at the deepest interior point
        iy, ix = np.unravel_index(np.argmin(self.sdf), self.sdf.shape)
        a = rng.uniform(0, 2 * math.pi)
        self.p = np.array([[ix + .5, iy + .5]], np.float64)
        self.v = np.array([[math.cos(a), math.sin(a)]]) * P["speed"]
        self.h = np.array([P["hue0"]])
        self.prev = self.p.copy()
        self.bounces = 0
        self.events, self.end_t, self.done_t = [], None, None
        self.last_note = -1.0
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .045}
        cs, _ = cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        self.contours = cs
        yy, xx = np.mgrid[0:H // Q, 0:W // Q]
        self.dist_q = np.hypot(xx * Q - CX, yy * Q - CY).astype(np.float32)

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def coverage(self):
        return float((self.cov_q > 0)[self.target_q].mean()) if self.n_target else 1.0

    def _aim(self, bi, ang, prob=1.0):
        """Late in the fill, send balls toward a still-empty spot they can see (straight line
        inside the shape), so the last percent doesn't drag on."""
        if self.coverage() < 0.97:
            return ang
        if self.t - getattr(self, "_holes_t", -9) > 0.2:
            self._holes_t = self.t
            ys, xs = np.nonzero(self.target_q & (self.cov_q == 0))
            self._holes = np.c_[self.near_x[ys, xs], self.near_y[ys, xs]] if len(xs) else None
        if self._holes is None:
            return ang
        out = ang.copy()
        for k, i in enumerate(bi[:40]):            # bounded work per substep, however many balls
            if self.rng.random() > prob:
                continue
            for _ in range(10):
                tx, ty = self._holes[self.rng.integers(len(self._holes))]
                xs = np.linspace(self.p[i, 0], tx, 24)
                ys = np.linspace(self.p[i, 1], ty, 24)
                d, _, _ = self._sample(xs, ys)
                if (d < -self.P["r"] * 0.5).all():
                    out[k] = math.atan2(ty - self.p[i, 1], tx - self.p[i, 0])
                    break
        return out

    def _sample(self, x, y):
        xi = np.clip(x.astype(np.int32), 0, W - 1)
        yi = np.clip(y.astype(np.int32), 0, H - 1)
        return self.sdf[yi, xi], self.nx[yi, xi], self.ny[yi, xi]

    def step(self, dt):
        P = self.P
        if self.done_t is not None:
            return
        self.prev = self.p.copy()
        sub = 3
        for _ in range(sub):
            self.p += self.v * (dt / sub)
            d, nx, ny = self._sample(self.p[:, 0], self.p[:, 1])
            hit = d > -P["r"]
            if not hit.any():
                continue
            idx = np.nonzero(hit)[0]
            vn = self.v[idx, 0] * nx[idx] + self.v[idx, 1] * ny[idx]
            out = vn > 0
            # push back inside along the normal
            pen = d[idx] + P["r"]
            self.p[idx, 0] -= nx[idx] * pen
            self.p[idx, 1] -= ny[idx] * pen
            bi = idx[out]
            if len(bi) == 0:
                continue
            vn = vn[out]
            self.v[bi, 0] -= 2 * vn * nx[bi]
            self.v[bi, 1] -= 2 * vn * ny[bi]
            # tiny wall roughness so paths never lock into a loop
            j = self.rng.uniform(-0.06, 0.06, len(bi))
            c, s = np.cos(j), np.sin(j)
            vx, vy = self.v[bi, 0].copy(), self.v[bi, 1].copy()
            self.v[bi, 0], self.v[bi, 1] = c * vx - s * vy, s * vx + c * vy
            self.bounces += len(bi)
            if self.coverage() > 0.97:
                sp = np.hypot(self.v[bi, 0], self.v[bi, 1])
                aim = self._aim(bi, np.arctan2(self.v[bi, 1], self.v[bi, 0]), prob=1.0)
                self.v[bi, 0], self.v[bi, 1] = np.cos(aim) * sp, np.sin(aim) * sp
            room = HARD_LIMIT - len(self.p)                 # never reached in practice (fill ends first)
            if room > 0:                                   # 1 bounce = 2 balls, no cap
                bi2 = bi[:room]
                ang = np.arctan2(-ny[bi2], -nx[bi2]) + self.rng.uniform(-1.0, 1.0, len(bi2))
                ang = self._aim(bi2, ang)
                newv = np.c_[np.cos(ang), np.sin(ang)] * P["speed"]
                self.p = np.vstack([self.p, self.p[bi2]])
                self.prev = np.vstack([self.prev, self.prev[bi2]])
                self.v = np.vstack([self.v, newv])
                self.h = np.concatenate([self.h, self.h[bi2] + P["hue_spread"] / max(8, len(self.h))])
            if self.t - self.last_note > 0.075:
                self.last_note = self.t
                f = self.coverage()
                x = float(self.p[bi[0], 0])
                self.events.append({"t": self.t, "kind": "note", "timbre": "soft", "intensity": .5,
                                    "pitch": scale_freq(int(f * 14) + self.bounces % 3, P["root"], P["scale"]),
                                    "pan": (x - CX) / CX * .6})
        # paint the swept path of every ball (full res for the picture, quarter res for coverage)
        r = P["r"]
        for i in range(len(self.p)):
            col = tuple(int(255 * v) for v in hsv(self.h[i] % 1.0, .78, .95)[::-1])
            a = (int(self.prev[i, 0]), int(self.prev[i, 1]))
            b = (int(self.p[i, 0]), int(self.p[i, 1]))
            cv2.line(self.paint, a, b, col, int(2 * r), cv2.LINE_AA)
            cv2.line(self.cov_q, (a[0] // Q, a[1] // Q), (b[0] // Q, b[1] // Q), 1, max(1, int(round((2 * r + Q) / Q))))
        if len(self.p) > 40000 and self.coverage() < 0.97:     # runaway in a thin spot: reject this layout
            self.end_t, self.aborted = self.t, True
            return
        if self.coverage() >= 0.9999 and self.done_t is None:
            self.done_t = self.t
            self.end_t = self.t + 0.1
            self.events.append({"t": self.t, "kind": "note", "timbre": "bell", "intensity": 1,
                                "pitch": scale_freq(14, P["root"], P["scale"])})
            self.events.append({"t": self.t + .02, "kind": "whoosh", "intensity": .6})
            for k in range(6):                            # rising arpeggio under the mosaic wave
                self.events.append({"t": self.t + .35 + k * .28, "kind": "note", "timbre": "bell", "intensity": .55,
                                    "pitch": scale_freq(7 + k * 2, P["root"], P["scale"])})

    def quality(self):
        return self.done_t is not None and 14 < self.done_t < 40 and len(self.p) <= 40000

    def facts(self):
        return {"shape": self.P["shape"], "emoji": SHAPES[self.P["shape"]][0], "label": SHAPES[self.P["shape"]][1],
                "balls": int(len(self.p)), "bounces": int(self.bounces),
                "fill_seconds": round(self.done_t, 1) if self.done_t else None}

    def draw(self, c, t):
        P = self.P
        if self.done_t is not None and t >= self.done_t:
            # mosaic wave: tiles re-hue outward from the centre, brightness pulse on the wave front
            tt = t - self.done_t
            cell = 9                      # quarter-res cells -> 36 px tiles
            dq = self.dist_q[::cell, ::cell]
            front = tt * 900.0
            hue = (P["hue0"] + dq / 1400.0 - tt * 0.35) % 1.0
            pulse = np.exp(-((dq - front) / 90.0) ** 2)
            hsv_img = np.stack([hue * 179, np.full_like(hue, 200), np.clip(200 + 55 * pulse, 0, 255)], -1).astype(np.uint8)
            tiles = cv2.cvtColor(hsv_img, cv2.COLOR_HSV2RGB)
            tiles = cv2.resize(tiles, (tiles.shape[1] * cell * Q, tiles.shape[0] * cell * Q),
                               interpolation=cv2.INTER_NEAREST)[:H, :W]
            reveal = (self.dist_q < front)
            reveal = cv2.resize(reveal.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
            pic = cv2.cvtColor(self.paint, cv2.COLOR_BGR2RGB)
            pic = np.where((reveal & self.mask)[..., None], tiles, pic)
            # thin grout lines between tiles
            g = np.zeros((H, W), bool)
            g[::cell * Q, :] = True
            g[:, ::cell * Q] = True
            pic[g & reveal & self.mask] = (pic[g & reveal & self.mask] * 0.55).astype(np.uint8)
        else:
            pic = cv2.cvtColor(self.paint, cv2.COLOR_BGR2RGB)
        m = self.mask
        c.img[m] = c.img[m] * 0.25 + pic[m].astype(np.float32) / 255.0 * (pic[m].any(axis=1, keepdims=True))
        # outline (neon or white)
        col = hsv(P["hue0"], .5, 1.0) if P["neon"] else (0.95, 0.96, 1.0)
        cv2.polylines(c.img, self.contours, True, tuple(float(v) for v in col), 7, cv2.LINE_AA)
        if P["neon"]:
            gl = c.glow
            cv2.polylines(gl, [(cc // 2).astype(np.int32) for cc in self.contours], True,
                          tuple(float(v) * 0.9 for v in col), 6, cv2.LINE_AA)
        if self.done_t is None:
            hh = self.h % 1.0
            cols = np.array([hsv(v, .8) for v in np.round(hh, 3)], np.float32) if len(hh) < 400 else \
                cv2.cvtColor(np.stack([hh * 179, np.full_like(hh, 204), np.full_like(hh, 255)], -1)
                             .astype(np.uint8)[None], cv2.COLOR_HSV2RGB)[0].astype(np.float32) / 255
            if len(self.p) < 1500:
                c.discs(self.p[:, 0], self.p[:, 1], P["r"], cols, rim=(1, 1, 1), rim_w=2.0)
            else:                                   # tens of thousands: C-speed drawing on uint8
                lay = (np.clip(c.img, 0, 1) * 255).astype(np.uint8)
                ci = (cols * 255).astype(np.int32)
                xy = np.round(self.p * 4).astype(np.int32)          # 2 fractional bits = sub-pixel AA
                r4, r4o = int(P["r"] * 4), int((P["r"] + 2) * 4)
                for k in range(len(xy)):
                    cv2.circle(lay, (int(xy[k, 0]), int(xy[k, 1])), r4o, (255, 255, 255), -1, cv2.LINE_AA, 2)
                for k in range(len(xy)):
                    cv2.circle(lay, (int(xy[k, 0]), int(xy[k, 1])), r4, tuple(int(v) for v in ci[k]), -1, cv2.LINE_AA, 2)
                c.img[:] = lay.astype(np.float32) / 255
        label = SHAPES[P["shape"]][1]
        hud.title(c, "1 bounce = 2 balls", 250, 62)
        c.text(f"Can they fill the whole {label}?", 540, 350, 40, color=(.78, .78, .84), bold=False)
        pct = 100.0 if self.done_t is not None else min(99.9, self.coverage() * 100)
        c.text(f"{pct:.0f}%" if pct >= 100 else f"{pct:.1f}%", 540, 1590, 96)
        c.text(f"{hud.big(len(self.p))} ball{'s' if len(self.p) > 1 else ''}", 540, 1680, 44, color=(.72, .72, .78), bold=False)
