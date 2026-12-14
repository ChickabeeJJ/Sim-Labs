"""Planet merge: planets drop into a glass jar; two of the same kind that touch merge into the
next one up (asteroid -> moon -> ... -> Jupiter -> SUN). Real ball physics (C engine), a
dropper that plays like a decent player, faster drops as it goes. Payoff: the SUN forms and
flares. Hook: "Can they make the SUN?" with the evolution ladder on screen."""
import math

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.common.phys2d import World, polyline_caps
from simlab.two_d import kit
from simlab.two_d.canvas import hex2rgb

NAME = "merge_drop"
W, H = 1080, 1920
JX0, JX1, JY0, JY1 = 130, 950, 700, 1700        # jar interior
WALL = 26

TIERS = [  # name, base colour, accent
    ("Moon", "#d9d9d4", "#9a9a95"), ("Mars", "#d8643a", "#8d3018"), ("Venus", "#f1d39a", "#c9a364"), ("Earth", "#2f7fd8", "#3fae5a"),
    ("Neptune", "#3d5ee0", "#8fb2ff"), ("Saturn", "#e0c48c", "#a88452"), ("Jupiter", "#e0a46c", "#f4e6cf"),
    ("SUN", "#ffd34d", "#ff8a1c"),
]
SUN = len(TIERS) - 1


def radius(k, base):
    return base * 1.33 ** k


def sample_params(rng):
    return {"base": float(rng.uniform(31, 34)), "max_drop": 3,
            "smart": float(rng.uniform(0.65, 0.8)), "t_first": float(rng.uniform(0.6, 0.9)),
            "bg": str(rng.choice(["#05060c", "#070512", "#03070f"])), "scale": str(rng.choice(["major", "lydian", "pentatonic"])),
            "root": float(rng.choice([196.0, 220.0, 246.9])), "stars": int(rng.integers(0, 1 << 30))}


ATMO = {"Earth": ((0.45, 0.7, 1.0), .55), "Neptune": ((0.45, 0.6, 1.0), .5), "Venus": ((1.0, 0.85, 0.55), .35),
        "Mars": ((1.0, 0.55, 0.35), .18), "Jupiter": ((1.0, 0.85, 0.65), .2), "Saturn": ((1.0, 0.9, 0.7), .2)}


def _craters(tex, n, rng, count, dark, rim):
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    for _ in range(count):
        cx, cy = rng.uniform(0.1, 0.9) * n, rng.uniform(0.1, 0.9) * n
        rr = rng.uniform(0.03, 0.14) * n
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / rr
        floor = np.clip(1 - d, 0, 1) ** 0.5
        edge = np.exp(-((d - 1.0) / 0.18) ** 2)
        tex = tex * (1 - 0.35 * floor[..., None]) + dark * 0.0 + rim * 0.18 * edge[..., None]
    return tex


def _texture(name, base, acc, n, rng):
    b, a = hex2rgb(base), hex2rgb(acc)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    nz = kit.noise(n, n, max(4, n // 4), rng, 4)
    fine = kit.noise(n, n, max(2, n // 16), rng, 3)
    if name in ("Venus", "Saturn", "Jupiter", "Neptune"):
        warp = kit.noise(n, n, max(4, n // 5), rng, 3) - 0.5
        freq = {"Venus": 4, "Saturn": 9, "Jupiter": 11, "Neptune": 5}[name]
        bands = 0.5 + 0.5 * np.sin((yy + warp * (0.12 if name != "Venus" else 0.3)) * freq * 2 * math.pi)
        bands = bands * 0.8 + fine * 0.2
        t = bands[..., None]
        tex = b * (1 - t * 0.6) + a * (t * 0.6)
        if name == "Jupiter":
            d = ((xx - 0.63) / 0.14) ** 2 + ((yy - 0.64) / 0.075) ** 2
            spot = np.clip(1.4 - d, 0, 1)[..., None]
            tex = tex * (1 - spot) + hex2rgb("#c9532e") * spot
        if name == "Neptune":
            d = ((xx - 0.4) / 0.1) ** 2 + ((yy - 0.42) / 0.06) ** 2
            spot = np.clip(1.3 - d, 0, 1)[..., None] * 0.7
            tex = tex * (1 - spot) + hex2rgb("#1a2a8a") * spot
    elif name == "Earth":
        lat = np.abs(yy - 0.5) * 2
        ocean = hex2rgb("#1d5fb8") * (0.85 + 0.25 * fine[..., None])
        land_m = np.clip((nz - 0.52) * 8, 0, 1)[..., None]
        land = hex2rgb("#3e9a4a") * (1 - fine[..., None] * 0.5) + hex2rgb("#b08a52") * fine[..., None] * 0.5
        tex = ocean * (1 - land_m) + land * land_m
        ice = np.clip((lat - 0.8) * 8, 0, 1)[..., None]
        tex = tex * (1 - ice) + 0.95 * ice
        cl = np.clip((kit.noise(n, n, max(3, n // 6), rng, 4) - 0.55) * 4, 0, 0.85)[..., None]
        tex = tex * (1 - cl) + 0.97 * cl
    elif name == "SUN":
        g = kit.noise(n, n, max(2, n // 22), rng, 3)[..., None]
        tex = b * (0.7 + 0.35 * g) + a * 0.4 * (1 - g)
    else:   # rocky worlds: mottled + craters (+ Mars ice cap)
        t = np.clip((nz - 0.45) * 2.2, 0, 1)[..., None]
        tex = b * (1 - t * 0.7) + a * (t * 0.7)
        tex = tex * (0.85 + 0.3 * fine[..., None])
        tex = _craters(tex, n, rng, {"Moon": 14, "Mars": 6}.get(name, 8), a, b)
        if name == "Mars":
            cap = np.clip((0.12 - yy) * 20, 0, 1)[..., None]
            tex = tex * (1 - cap) + 0.95 * cap
    return np.clip(tex, 0, 1.2).astype(np.float32)


class Planet:
    """Lit, rotating planet sprite: the surface texture turns with the ball's spin while the
    lighting (key light upper-left, soft terminator, rim + atmosphere) stays fixed."""

    def __init__(self, k, r, rng):
        name, base, acc = TIERS[k]
        self.name, self.r = name, r
        R = int(math.ceil(r)) + 1
        n = 2 * R + 1
        self.n = n
        self.alb = _texture(name, base, acc, n, rng)
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
        d = np.sqrt(xx * xx + yy * yy)
        self.alpha = np.clip(r - d + 0.5, 0, 1)[..., None]
        nx, ny = xx / r, yy / r
        nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
        L = np.array([-0.5, -0.6, 0.62])
        L /= np.linalg.norm(L)
        lam = nx * L[0] + ny * L[1] + nz * L[2]
        wrap = np.clip((lam + 0.25) / 1.25, 0, 1) ** 1.3                # soft terminator
        self.sun = name == "SUN"
        if self.sun:
            self.shade = (0.78 + 0.32 * nz ** 0.5)[..., None]          # limb darkening
            self.add = np.zeros_like(self.shade)
        else:
            self.shade = (0.16 + 0.95 * wrap)[..., None]
            hx, hy = nx + 0.4, ny + 0.48
            spec = 0.28 * np.exp(-(hx * hx + hy * hy) / 0.025)
            col, s = ATMO.get(name, ((0.8, 0.85, 1.0), .12))
            rim = s * np.clip(1 - nz, 0, 1) ** 2.2 * (0.35 + 0.65 * np.clip(lam + 0.3, 0, 1))
            self.add = (spec[..., None] + rim[..., None] * np.array(col, np.float32)).astype(np.float32)
        # outer atmosphere halo (additive, drawn under the planet)
        col, s = ATMO.get(name, ((0.8, 0.85, 1.0), 0.0))
        Rh = int(r * 1.22) + 2
        yy, xx = np.mgrid[-Rh:Rh + 1, -Rh:Rh + 1].astype(np.float32)
        dd = np.sqrt(xx * xx + yy * yy) / r
        halo = np.clip(1 - (dd - 1) / 0.2, 0, 1) * (dd > 0.98) * s * 0.55
        self.halo = (np.ones((2 * Rh + 1, 2 * Rh + 1, 3), np.float32) * np.array(col, np.float32), halo[..., None].astype(np.float32))
        # soft drop shadow
        Rs = int(r * 1.3) + 2
        yy, xx = np.mgrid[-Rs:Rs + 1, -Rs:Rs + 1].astype(np.float32)
        dd = np.sqrt(xx * xx + yy * yy) / r
        sh = np.clip((1.25 - dd) / 0.35, 0, 1) ** 1.5 * 0.55
        self.shadow = (np.zeros((2 * Rs + 1, 2 * Rs + 1, 3), np.float32), sh[..., None].astype(np.float32))

    def sprite(self, angle_rad, t=0.0, scale=1.0):
        n = self.n
        alb = self.alb
        if self.sun:
            angle_rad = angle_rad + t * 0.15
        M = cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), -math.degrees(angle_rad), 1.0)
        alb = cv2.warpAffine(alb, M, (n, n), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        rgb = alb * self.shade + self.add
        al = self.alpha
        if scale != 1.0:
            m = max(3, int(n * scale) | 1)
            rgb, al = cv2.resize(rgb, (m, m)), cv2.resize(al, (m, m))[..., None]
        return rgb.astype(np.float32), al

    def draw(self, img, x, y, angle, t=0.0, scale=1.0, shadow=True):
        if shadow and not self.sun:
            kit.stamp(img, self.shadow, x + self.r * 0.12, y + self.r * 0.16)
        if self.halo[1].max() > 0:
            kit.stamp(img, self.halo, x, y, additive=True)
        kit.stamp(img, self.sprite(angle, t, scale), x, y)


def _planet(k, r, rng):
    return Planet(k, r, rng)


class Sim:
    fps = 60
    max_seconds = 62
    hold_seconds = 3.2
    voices = 5

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.w = World(gravity=(0, 2200), e_ball=0.22, mu_ball=0.35, damping=0.03)
        jar = [(JX0 - WALL, JY0 - 40), (JX0 - WALL, JY1 + WALL), (JX1 + WALL, JY1 + WALL), (JX1 + WALL, JY0 - 40)]
        self.jar = jar
        self.w.set_walls(polyline_caps(jar, WALL), e=0.15, f=0.12)
        self.w.ev_min = 90
        self.radii = [radius(k, P["base"]) for k in range(len(TIERS))]
        srng = np.random.default_rng(P["stars"])
        self.sprites = [_planet(k, self.radii[k], srng) for k in range(len(TIERS))]
        self.icons = [_planet(k, 22 if k < SUN else 26, np.random.default_rng(k)) for k in range(len(TIERS))]
        self.tier = np.zeros(64, int)
        self.born = np.zeros(64)
        self.next_drop = P["t_first"]
        self.hold = None                 # (tier, x) waiting in the dropper
        self.dropper_x = 540.0
        self.best = 0
        self.merges = 0
        self.sparks = kit.Sparks(rng)
        self.events, self.end_t, self.sun_t, self.fail = [], None, None, False
        self.over_t = None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .035}
        self._new_hold()
        srng2 = np.random.default_rng(P["stars"] + 1)
        self.stars = np.c_[srng2.uniform(0, W, 140), srng2.uniform(0, H, 140), srng2.uniform(0.2, 1, 140)]

    # --------------------------------------------------------------------------- helpers
    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def _grow(self, n):
        if n > len(self.tier):
            self.tier = np.r_[self.tier, np.zeros(n, int)]
            self.born = np.r_[self.born, np.zeros(n)]

    def _exposed(self):
        """Balls a dropper could land on: nothing above them in their column."""
        a = self.w.alive()
        out = []
        for i in a:
            x, y, r = self.w.x[i], self.w.y[i], self.w.r[i]
            blocked = False
            for j in a:
                if j != i and self.w.y[j] < y and abs(self.w.x[j] - x) < (self.w.r[j] + r) * 0.8:
                    blocked = True
                    break
            if not blocked:
                out.append(i)
        return out

    def _new_hold(self):
        P, rng = self.P, self.rng
        ex = self._exposed() if self.w.n else []
        small = [i for i in ex if self.tier[i] <= P["max_drop"]]
        if small and rng.random() < P["smart"]:
            i = small[int(rng.integers(len(small)))]
            k = int(self.tier[i])
            x = float(self.w.x[i]) + rng.uniform(-6, 6)
        else:
            k = int(rng.choice(P["max_drop"] + 1, p=np.array([3, 3, 3, 2, 2][: P["max_drop"] + 1]) / sum([3, 3, 3, 2, 2][: P["max_drop"] + 1])))
            x = rng.uniform(JX0 + 60, JX1 - 60)
        r = self.radii[k]
        self.hold = (k, float(np.clip(x, JX0 + r + 2, JX1 - r - 2)))

    def _interval(self):
        return max(0.22, 0.62 - self.t * 0.012)

    # --------------------------------------------------------------------------- step
    def step(self, dt):
        P, w = self.P, self.w
        self.sparks.step(dt, self.t)
        if self.end_t is not None:
            if self.sun_t is not None:
                ev = w.step(dt, substeps=6)
            return
        # dropper glides to its target, then releases
        k, tx = self.hold
        self.dropper_x += (tx - self.dropper_x) * min(1, dt * 9)
        if self.t >= self.next_drop and abs(self.dropper_x - tx) < 6:
            r = self.radii[k]
            i = w.add(self.dropper_x, 560.0, r, vy=120.0)[0]
            self._grow(w.n)
            self.tier[i], self.born[i] = k, self.t
            self.events.append({"t": self.t, "kind": "whoosh", "intensity": .18})
            self.next_drop = self.t + self._interval()
            self._new_hold()
        ev = w.step(dt, substeps=8, iters=4)
        # merges: same tier touching
        used = set()
        for (i, kind, j, sp) in ev:
            if kind != 1 or i in used or j in used:
                continue
            if not (w.active[i] and w.active[j]) or self.tier[i] != self.tier[j]:
                continue
            self._merge(i, j)
            used.update((i, j))
        # resting contacts don't emit events: check touching same-tier pairs directly
        a = w.alive()
        if len(a) > 1:
            xs, ys, rs, ts = w.x[a], w.y[a], w.r[a], self.tier[a]
            for p in range(len(a)):
                if a[p] in used:
                    continue
                same = np.nonzero((ts == ts[p]) & (np.arange(len(a)) > p))[0]
                for q in same:
                    if a[q] in used:
                        continue
                    if math.hypot(xs[q] - xs[p], ys[q] - ys[p]) < rs[p] + rs[q] + 1.5:
                        self._merge(a[p], a[q])
                        used.update((a[p], a[q]))
                        break
        for (i, kind, j, sp) in ev[:6]:
            if sp > 160 and kind == 0:
                self.events.append({"t": self.t, "kind": "thud", "intensity": min(.5, sp / 1600)})
        # overflow: a settled planet above the rim for 1.5 s ends the run (rejected by quality)
        a = w.alive()
        high = [i for i in a if w.y[i] - w.r[i] < JY0 - 30 and self.t - self.born[i] > 1.5]
        if high:
            self.over_t = self.over_t or self.t
            if self.t - self.over_t > 1.5:
                self.fail, self.end_t = True, self.t
        else:
            self.over_t = None

    def _merge(self, i, j):
        w = self.w
        k = int(self.tier[i]) + 1
        mi, mj = 1 / w.im[i], 1 / w.im[j]
        x = (w.x[i] * mi + w.x[j] * mj) / (mi + mj)
        y = (w.y[i] * mi + w.y[j] * mj) / (mi + mj)
        vx = (w.vx[i] * mi + w.vx[j] * mj) / (mi + mj)
        vy = (w.vy[i] * mi + w.vy[j] * mj) / (mi + mj)
        w.remove([i, j])
        r = self.radii[k]
        x = float(np.clip(x, JX0 + r, JX1 - r))
        y = float(min(y, JY1 - r))
        n = w.add(x, y, r, vx=vx, vy=vy - 260)[0]
        self._grow(w.n)
        self.tier[n], self.born[n] = k, self.t
        self.merges += 1
        self.best = max(self.best, k)
        c = hex2rgb(TIERS[k][1])
        self.sparks.burst(x, y, c, n=26 + 8 * k, speed=380 + 50 * k, life=.6, t=self.t)
        self.events.append({"t": self.t, "kind": "pop", "intensity": min(1, .35 + k * .07)})
        self.events.append({"t": self.t + .01, "kind": "note", "timbre": "bell", "intensity": min(1, .4 + k * .06),
                            "pitch": scale_freq(k * 2, self.P["root"], self.P["scale"]), "pan": (x - 540) / 540 * .6})
        if k == SUN:
            self.sun_t = self.t
            self.end_t = self.t + 0.6
            self.events.append({"t": self.t, "kind": "whoosh", "intensity": 1})
            self.events.append({"t": self.t + .02, "kind": "thud", "intensity": 1})
            for q in range(7):
                self.events.append({"t": self.t + .2 + q * .22, "kind": "note", "timbre": "bell", "intensity": .6,
                                    "pitch": scale_freq(10 + q * 2, self.P["root"], self.P["scale"])})
            self.sparks.burst(x, y, (1, .8, .3), n=260, speed=1500, life=1.6, t=self.t)

    def quality(self):
        return (not self.fail) and self.sun_t is not None and 22 < self.sun_t < 58

    def facts(self):
        return {"sun_seconds": round(self.sun_t, 1) if self.sun_t else None, "merges": self.merges,
                "drops": int(self.w.n - self.merges), "best": TIERS[self.best][0]}

    # --------------------------------------------------------------------------- draw
    def draw(self, c, t):
        P, w = self.P, self.w
        sx, sy = (kit.shake(t, self.sun_t, 22, .6) if self.sun_t else (0, 0))
        # starfield
        tw = 0.5 + 0.5 * np.sin(t * 2 + self.stars[:, 0])
        c.splat(self.stars[:, 0], self.stars[:, 1], (np.c_[tw, tw, tw] * self.stars[:, 2:3] * 0.5).astype(np.float32))
        # jar back panel
        c.rect(540 + sx, (JY0 + JY1) / 2 + sy, (JX1 - JX0) / 2, (JY1 - JY0) / 2, (0.55, 0.7, 1.0), alpha=0.05, radius=18)
        # danger line
        c.line(JX0 + sx, JY0 - 30 + sy, JX1 + sx, JY0 - 30 + sy, 3, (1, .35, .35), alpha=.35 if self.over_t is None else .9)
        # dropper + held planet
        if self.end_t is None:
            k, _ = self.hold
            c.line(self.dropper_x, 470, self.dropper_x, JY1, 2, (1, 1, 1), alpha=.08)
            self.sprites[k].draw(c.img, self.dropper_x, 560, 0.0, t)
        # planets (draw small first so big ones sit on top)
        a = w.alive()
        order = a[np.argsort(self.tier[a])]
        for i in order:
            k = int(self.tier[i])
            age = t - self.born[i]
            sc = (0.7 + 0.3 * (age / 0.14) + 0.06 * math.sin(age / 0.14 * math.pi)) if (age < 0.14 and k > 0) else 1.0
            px, py = float(w.x[i] + sx), float(w.y[i] + sy)
            r = self.radii[k] * sc
            ring = TIERS[k][0] == "Saturn"
            if ring:   # far half of the ring behind the planet
                c.ellipse_outline(px, py, r * 1.75, r * .36, 9, (.86, .76, .56), alpha=.55)
            self.sprites[k].draw(c.img, px, py, float(w.ang[i]), t, sc)
            if ring:   # near half in front
                for q in range(24):
                    a0, a1 = math.pi * q / 24, math.pi * (q + 1) / 24
                    c.line(px + math.cos(a0) * r * 1.75, py + math.sin(a0) * r * .36, px + math.cos(a1) * r * 1.75,
                           py + math.sin(a1) * r * .36, 9, (.92, .82, .6), alpha=.9)
            if k == SUN:
                c.glow_dot(w.x[i] + sx, w.y[i] + sy, self.radii[k] * 1.6, (1, .7, .25), 0.6 + 0.15 * math.sin(t * 6))
        kit.glass_walls(c, [(p[0] + sx, p[1] + sy) for p in self.jar], width=16)
        self.sparks.draw(c, t)
        # UI: hook + evolution ladder
        c.text("Can they make the SUN?", 540, 175, 66)
        n = len(TIERS)
        x0, x1 = 90, 990
        for k in range(n):
            x = x0 + (x1 - x0) * k / (n - 1)
            reached = k <= self.best
            spr = self.icons[k].sprite(0.0, t)
            kit.stamp(c.img, spr, x, 300, alpha=1.0 if reached else 0.28)
            if k == self.best and self.end_t is None:
                c.ring(x, 300, 34, 3, (1, 1, 1), alpha=.8)
        c.text(TIERS[self.best][0], 540, 380, 40, color=(.8, .82, .9), bold=False)
        c.text(f"{self.merges} merges", 540, 1800, 46, color=(.72, .74, .8), bold=False)
        if self.sun_t is not None and t > self.sun_t:
            a = min(1, (t - self.sun_t) * 3)
            c.text("THE SUN!", 540, 560, 120, color=(1, .86, .4), alpha=a)
