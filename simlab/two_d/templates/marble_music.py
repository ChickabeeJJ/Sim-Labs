"""Marble music: a glowing ball falls through the dark and every bounce plays the next note of
a public-domain melody (Ode to Joy, Jingle Bells, Fur Elise, Hall of the Mountain King, Twinkle
Twinkle). Each bar is placed exactly where a ballistic arc under constant gravity reaches it on
the beat and is angled along the impulse that sends the ball on to the next bar, so the timing
is exact. The tune speeds up on the repeat; at the end the camera pulls back to show the whole
lit-up path. Hook: "Guess the song"."""
import math

import numpy as np

from simlab.two_d import kit
from simlab.two_d.canvas import hsv

NAME = "marble_music"
W, H = 1080, 1920
G = 2400.0

from simlab.common.bounce_plan import SONGS, midi_hz, _times  # noqa: E402,F401
from simlab.common import bounce_plan as _bp  # noqa: E402


def sample_params(rng):
    return {"song": str(rng.choice(sorted(SONGS))), "hue0": float(rng.random()), "bar_len": float(rng.uniform(96, 120)),
            "timbre": str(rng.choice(["bell", "glass", "mallet"])), "drift": float(rng.uniform(160, 240)),
            "bg": str(rng.choice(["#05060b", "#08060f", "#03070c"])), "plan_seed": int(rng.integers(1 << 30))}


def plan(P):
    return _bp.plan(P)


class Sim:
    fps = 60
    max_seconds = 60
    hold_seconds = 3.2
    voices = 4

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        self.hits, self.pts, self.vout, self.bars, self.t_end = plan(P)
        self.hit_t = np.array([h[0] for h in self.hits])
        self.events = [{"t": float(t), "kind": "note", "timbre": P["timbre"], "intensity": .85,
                        "pitch": midi_hz(m), "pan": float((self.pts[i][0] - 540) / 540 * .5)}
                       for i, (t, m) in enumerate(self.hits)]
        self.events += [{"t": float(t) + .002, "kind": "tick", "intensity": .08} for (t, m) in self.hits]
        self.end_t = self.hit_t[-1] + 0.5
        self.bed = None
        ms = [m for _, m in self.hits]
        self.mlo, self.mhi = min(ms), max(ms)
        self.cam = 0.0
        ys = self.pts[:, 1]
        self.world_top, self.world_bot = float(ys.min()) - 200, float(ys.max()) + 200
        self.sparks = kit.Sparks(rng)
        self.prev_k = -1

    @property
    def done(self):
        return self.t > self.end_t

    def ball(self, t):
        k = int(np.searchsorted(self.hit_t, t, side="right")) - 1
        if k < 0:
            p0 = np.array([540.0, 0.0])
            return p0 + np.array([0, .5 * G * t * t]), k
        dt = t - self.hit_t[k]
        return self.pts[k] + self.vout[k] * dt + np.array([0, .5 * G * dt * dt]), k

    def step(self, dt):
        t = self.t
        p, k = self.ball(t)
        self.sparks.step(dt, t)
        if k != self.prev_k and k >= 0:
            for q in range(self.prev_k + 1, k + 1):
                self.sparks.burst(self.pts[q][0], self.pts[q][1], self._col(q), n=18, speed=340, life=.45, t=t)
            self.prev_k = k
        # camera keeps the ball at ~42% of the screen, smoothed
        target = p[1] - H * 0.42
        self.cam += (target - self.cam) * min(1, dt * 4.5)

    def _col(self, i):
        m = self.hits[i][1]
        return hsv(self.P["hue0"] + (m - self.mlo) / max(1, self.mhi - self.mlo) * 0.75, .65, 1.0)

    def quality(self):
        return 14 < self.end_t < 50

    def facts(self):
        name, comp, bpm, _ = SONGS[self.P["song"]]
        return {"song": name, "composer": comp, "notes": len(self.hits), "seconds": round(self.end_t, 1)}

    def draw(self, c, t):
        P = self.P
        # zoom-out finale: blend from follow-cam to a whole-path view
        z = 0.0
        if t > self.end_t:
            z = min(1.0, (t - self.end_t) / 1.4)
            z = z * z * (3 - 2 * z)
        span = self.world_bot - self.world_top
        s_full = min(1.0, (H - 520) / span)
        s = 1.0 + (s_full - 1.0) * z
        cy_follow = self.cam + H / 2
        cy_full = (self.world_top + self.world_bot) / 2
        cy = cy_follow + (cy_full - cy_follow) * z
        oy = H / 2 + (60 if z > 0 else 0) * z

        def X(x):
            return 540 + (x - 540) * s

        def Y(y):
            return oy + (y - cy) * s

        p, k = self.ball(t)
        # ball trail (last 0.35 s)
        tt = np.linspace(max(0, t - 0.35), t, 14)
        tr = [self.ball(u)[0] for u in tt]
        for q in range(len(tr) - 1):
            a = (q + 1) / len(tr)
            c.line(X(tr[q][0]), Y(tr[q][1]), X(tr[q + 1][0]), Y(tr[q + 1][1]), 10 * s * a, (1, 1, 1), alpha=.18 * a)
        # bars
        L = P["bar_len"]
        for i, (q, ang, m) in enumerate(self.bars):
            yy = Y(q[1])
            if yy < -100 or yy > H + 100:
                continue
            col = self._col(i)
            lit = self.hit_t[i] <= t
            fl = max(0.0, 1 - (t - self.hit_t[i]) / 0.3) if lit else 0.0
            hl = L / 2 * s
            dx, dy = math.cos(ang) * hl, math.sin(ang) * hl
            alpha = 1.0 if lit else 0.35
            c.line(X(q[0]) - dx, yy - dy, X(q[0]) + dx, yy + dy, 16 * s, col * (1.0 if lit else 0.6), alpha=alpha)
            if lit:
                c.glow_dot(X(q[0]), yy, 70 * s, col, 0.25 + 1.2 * fl)
        self.sparks.draw(c, t)
        if z > 0:   # the whole flight path, traced
            ts = np.linspace(0, self.hit_t[-1], 900)
            pp = np.array([self.ball(u)[0] for u in ts])
            for q in range(0, len(pp) - 1):
                c.line(X(pp[q][0]), Y(pp[q][1]), X(pp[q + 1][0]), Y(pp[q + 1][1]), 2.2, (1, 1, 1), alpha=.45 * z)
        if t <= self.end_t + 0.2:
            c.circle(X(p[0]), Y(p[1]), 12 * s, (1, 1, 1), glow=.9)
        # HUD
        name, comp, bpm, _ = SONGS[P["song"]]
        for q in range(8):     # soft fade behind the title
            c.rect(540, 0, 540, 330 - q * 30, (0.02, 0.02, 0.04), alpha=.1)
        if t < self.end_t:
            c.text("Every bounce is a note", 540, 150, 64)
            c.text("Guess the song?", 540, 232, 46, color=(.8, .82, .9), bold=False)
            kit.bar(c, 240, 1800, 600, 12, max(0, k + 1) / len(self.hits), (1, 1, 1))
        else:
            a = min(1, (t - self.end_t) * 2.5)
            c.text(name, 540, 160, 64 if len(name) < 22 else 50, alpha=a)
            c.text(comp, 540, 240, 42, color=(.8, .82, .9), bold=False, alpha=a)
