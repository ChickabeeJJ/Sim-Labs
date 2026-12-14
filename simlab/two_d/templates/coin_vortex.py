"""Coin vortex (spiral wishing well, seen from above): balls roll in at the rim, orbit a funnel
whose pull grows toward the centre (inverse-square, like the real hyperbolic funnel), lose a
little speed to rolling friction and spiral down the hole. Waves of 1, 5, 25, 125, 625 balls;
the last wave is gold. Real ball-ball collisions (C engine)."""
import math

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.common.phys2d import World, polyline_caps
from simlab.two_d import kit, hud
from simlab.two_d.canvas import hsv

NAME = "coin_vortex"
W, H = 1080, 1920
CX, CY, RIM, HOLE = 540.0, 1060.0, 470.0, 52.0
GOLD = np.array([1.0, 0.8, 0.3], np.float32)


def sample_params(rng):
    return {"waves": 5, "base": int(rng.choice([4, 5])), "r": float(rng.uniform(11, 12.5)),
            "gm": float(rng.uniform(0.95, 1.1)) * 1.1e8, "fric": float(rng.uniform(0.05, 0.065)),
            "spin": int(rng.choice([1, -1])), "hue0": float(rng.random()), "bg": str(rng.choice(["#05060b", "#07050e"])),
            "root": float(rng.choice([220.0, 246.9])), "scale": str(rng.choice(["pentatonic", "lydian", "major"]))}


class Sim:
    fps = 60
    max_seconds = 55
    hold_seconds = 3.0
    voices = 5

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.w = World(gravity=(0, 0), e_ball=0.92, mu_ball=0.0, damping=P["fric"], cap=2048)
        self.w.center = (CX, CY, P["gm"], 18.0)
        self.w.ev_min = 250
        ang = np.linspace(0, 2 * math.pi, 97)
        rim = np.c_[CX + (RIM + 14) * np.cos(ang), CY + (RIM + 14) * np.sin(ang)]
        self.w.set_walls(polyline_caps(rim, 14), e=0.5, f=0.02)
        self.w.bounds = None
        sizes = [P["base"] ** k for k in range(P["waves"])]
        self.sizes = sizes
        self.wave_t = []
        t = 0.6
        for k, n in enumerate(sizes):
            self.wave_t.append(t)
            t += 2.6 + 1.0 * k
        self.queue = []          # (t, wave index)
        for k, n in enumerate(sizes):
            dur = min(2.6, 0.2 + n * 0.01)
            for q in range(n):
                self.queue.append((self.wave_t[k] + dur * q / max(1, n), k))
        self.queue.sort()
        self.qi = 0
        self.wave = np.zeros(2048, int)
        self.drained = 0
        self.total = sum(sizes)
        self.sparks = kit.Sparks(rng, gravity=0)
        self.events, self.end_t = [], None
        self.last_tick = -1.0
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .04}
        self.flash_t = -9.0
        # funnel shading (static): bright rim falling to a dark throat, fine rings
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt((xx - CX) ** 2 + (yy - CY) ** 2)
        depth = np.clip((d - HOLE) / (RIM - HOLE), 0, 1)
        shade = (0.06 + 0.22 * depth ** 0.6) * (d < RIM + 2)
        rings = 0.5 + 0.5 * np.cos(np.sqrt(np.maximum(d - HOLE, 0)) * 3.2)
        shade = shade * (0.85 + 0.15 * rings)
        hole = d < HOLE
        tint = np.array([.55, .68, 1.0], np.float32)
        self.funnel = (shade[..., None] * tint).astype(np.float32)
        self.funnel[hole] = 0.0
        self.fmask = d < RIM + 26

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def _wave_col(self, k):
        if k == self.P["waves"] - 1:
            return GOLD
        return hsv(0.5 + self.P["hue0"] * 0.25 + k * 0.13, .7, 1.0)    # cool hues; gold stays unique

    def step(self, dt):
        P, w, t = self.P, self.w, self.t
        self.sparks.step(dt, t)
        # release balls at the rim, rolling tangentially a bit below orbital speed
        while self.qi < len(self.queue) and self.queue[self.qi][0] <= t:
            _, k = self.queue[self.qi]
            self.qi += 1
            a = (-math.pi / 2 + self.rng.uniform(-0.25, 0.25)) if self.sizes[k] <= 25 else self.rng.uniform(0, 2 * math.pi)
            rr = RIM - P["r"] - 4 - self.rng.uniform(0, 18)
            x, y = CX + rr * math.cos(a), CY + rr * math.sin(a)
            vorb = math.sqrt(P["gm"] / rr) * self.rng.uniform(0.93, 1.0)
            tx, ty = -math.sin(a) * P["spin"], math.cos(a) * P["spin"]
            i = w.add(x, y, P["r"], vx=tx * vorb, vy=ty * vorb)[0]
            if len(self.wave) < w.cap:
                self.wave = np.r_[self.wave, np.zeros(w.cap - len(self.wave), int)]
            self.wave[i] = k
            if q_is_first(self.queue, self.qi - 1):
                self.events.append({"t": t, "kind": "whoosh", "intensity": .25 + .12 * k})
        # stragglers: rolling friction rises after the last wave so the bowl always empties
        w.damping = P["fric"] + max(0.0, t - self.queue[-1][0] - 1.5) * 0.06
        ev = w.step(dt, substeps=8, iters=2)
        a = w.alive()
        d = np.hypot(w.x[a] - CX, w.y[a] - CY)
        gone = a[d < HOLE - P["r"] * 0.3]
        if len(gone):
            w.remove(gone)
            self.drained += len(gone)
            for i in gone[:6]:
                self.sparks.burst(CX, CY, self._wave_col(self.wave[i]), n=6, speed=220, life=.4, t=t)
            self.flash_t = t
            if t - self.last_tick > 0.05:
                self.last_tick = t
                self.events.append({"t": t, "kind": "note", "timbre": "glass", "intensity": .3,
                                    "pitch": scale_freq(int(self.drained ** 0.5) % 15, P["root"], P["scale"])})
        nclick = 0
        for (i, kind, j, sp) in ev:
            if nclick < 2 and sp > 400:
                self.events.append({"t": t, "kind": "tick", "intensity": min(.2, sp / 4000)})
                nclick += 1
        if self.qi >= len(self.queue) and len(w.alive()) == 0 and self.end_t is None:
            self.end_t = t + 0.4
            for q in range(5):
                self.events.append({"t": t + q * .14, "kind": "note", "timbre": "bell", "intensity": .8,
                                    "pitch": scale_freq(9 + q * 2, P["root"], P["scale"])})

    def quality(self):
        return self.end_t is not None and 20 < self.end_t < 52 and self.drained >= self.total * 0.98

    def facts(self):
        return {"balls": self.total, "waves": self.sizes, "seconds": round(self.end_t, 1) if self.end_t else None}

    def draw(self, c, t):
        P, w = self.P, self.w
        m = self.fmask
        c.img[m] = c.img[m] * 0.3 + self.funnel[m]
        c.ring(CX, CY, RIM + 14, 14, (.75, .85, 1), alpha=.9, glow=.25)
        fl = max(0.0, 1 - (t - self.flash_t) / .2)
        c.ring(CX, CY, HOLE + 3, 5, (.8, .9, 1), alpha=.5 + .5 * fl, glow=.3 + .6 * fl)
        a = w.alive()
        if len(a):
            k = self.wave[a]
            cols = np.array([self._wave_col(q) for q in range(P["waves"])], np.float32)[k]
            # balls get smaller and darker as they sink toward the throat (perspective cue)
            d = np.hypot(w.x[a] - CX, w.y[a] - CY)
            depth = np.clip((d - HOLE) / (RIM - HOLE), 0, 1)
            cols = cols * (0.55 + 0.45 * depth[:, None] ** 0.5)
            for band in (0, 1, 2):
                sel = (np.minimum((depth * 3).astype(int), 2) == band)
                if sel.any():
                    c.discs(w.x[a][sel], w.y[a][sel], P["r"] * (0.72 + 0.14 * band), cols[sel], shaded=True)
        self.sparks.draw(c, t)
        c.text("Every wave is 5x bigger", 540, 150, 64) if P["base"] == 5 else c.text("Every wave is 4x bigger", 540, 150, 64)
        c.text("Can the funnel swallow them all?", 540, 232, 42, color=(.8, .82, .9), bold=False)
        wv = sum(1 for wt in self.wave_t if wt <= t)
        for k, n in enumerate(self.sizes):
            x = 540 + (k - (len(self.sizes) - 1) / 2) * 170
            on = k < wv
            kit.pill(c, x, 360, hud.big(n), size=40, fg=tuple(self._wave_col(k)) if on else (.5, .5, .55),
                     bg=tuple(self._wave_col(k)), bg_alpha=.18 if on else .05)
        c.text(f"{hud.big(self.drained)} / {hud.big(self.total)} swallowed", 540, 1700, 52)


def q_is_first(queue, i):
    return i == 0 or queue[i - 1][1] != queue[i][1]
