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

SONGS = {
    "ode_to_joy": ("Ode to Joy", "Beethoven", 132, [
        (64, 1), (64, 1), (65, 1), (67, 1), (67, 1), (65, 1), (64, 1), (62, 1), (60, 1), (60, 1), (62, 1), (64, 1), (64, 1.5), (62, .5), (62, 2),
        (64, 1), (64, 1), (65, 1), (67, 1), (67, 1), (65, 1), (64, 1), (62, 1), (60, 1), (60, 1), (62, 1), (64, 1), (62, 1.5), (60, .5), (60, 2),
        (62, 1), (62, 1), (64, 1), (60, 1), (62, 1), (64, .5), (65, .5), (64, 1), (60, 1), (62, 1), (64, .5), (65, .5), (64, 1), (62, 1), (60, 1), (62, 1), (55, 2)]),
    "jingle_bells": ("Jingle Bells", "J. Pierpont", 150, [
        (64, 1), (64, 1), (64, 2), (64, 1), (64, 1), (64, 2), (64, 1), (67, 1), (60, 1.5), (62, .5), (64, 4),
        (65, 1), (65, 1), (65, 1.5), (65, .5), (65, 1), (64, 1), (64, 1), (64, .5), (64, .5), (64, 1), (62, 1), (62, 1), (64, 1), (62, 2), (67, 2),
        (64, 1), (64, 1), (64, 2), (64, 1), (64, 1), (64, 2), (64, 1), (67, 1), (60, 1.5), (62, .5), (64, 4),
        (65, 1), (65, 1), (65, 1.5), (65, .5), (65, 1), (64, 1), (64, 1), (64, .5), (64, .5), (67, 1), (67, 1), (65, 1), (62, 1), (60, 4)]),
    "fur_elise": ("Für Elise", "Beethoven", 70, [
        (76, .5), (75, .5), (76, .5), (75, .5), (76, .5), (71, .5), (74, .5), (72, .5), (69, 1.5), (60, .5), (64, .5), (69, .5), (71, 1.5),
        (64, .5), (68, .5), (71, .5), (72, 1.5), (64, .5),
        (76, .5), (75, .5), (76, .5), (75, .5), (76, .5), (71, .5), (74, .5), (72, .5), (69, 1.5), (60, .5), (64, .5), (69, .5), (71, 1.5),
        (64, .5), (72, .5), (71, .5), (69, 2)]),
    "mountain_king": ("In the Hall of the Mountain King", "Grieg", 120, [
        (59, .5), (61, .5), (62, .5), (64, .5), (66, .5), (62, .5), (66, 1), (65, .5), (61, .5), (65, 1), (64, .5), (60, .5), (64, 1),
        (59, .5), (61, .5), (62, .5), (64, .5), (66, .5), (62, .5), (66, .5), (71, .5), (69, .5), (66, .5), (62, .5), (66, .5), (69, 2)]),
    "twinkle": ("Twinkle Twinkle Little Star", "traditional", 120, [
        (60, 1), (60, 1), (67, 1), (67, 1), (69, 1), (69, 1), (67, 2), (65, 1), (65, 1), (64, 1), (64, 1), (62, 1), (62, 1), (60, 2),
        (67, 1), (67, 1), (65, 1), (65, 1), (64, 1), (64, 1), (62, 2), (67, 1), (67, 1), (65, 1), (65, 1), (64, 1), (64, 1), (62, 2),
        (60, 1), (60, 1), (67, 1), (67, 1), (69, 1), (69, 1), (67, 2), (65, 1), (65, 1), (64, 1), (64, 1), (62, 1), (62, 1), (60, 2)]),
}


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def sample_params(rng):
    return {"song": str(rng.choice(sorted(SONGS))), "hue0": float(rng.random()), "bar_len": float(rng.uniform(96, 120)),
            "timbre": str(rng.choice(["bell", "glass", "mallet"])), "drift": float(rng.uniform(160, 240)),
            "bg": str(rng.choice(["#05060b", "#08060f", "#03070c"])), "plan_seed": int(rng.integers(1 << 30))}


def _times(P):
    name, comp, bpm, notes = SONGS[P["song"]]
    spb = 60.0 / bpm
    out, t = [], 0.9
    one = sum(b for _, b in notes) * spb
    reps = 1 if one >= 16 else (2 if one * 1.77 >= 16 else 3)
    for rep in range(reps):
        sp = spb / (1.3 ** rep)                     # every repeat plays faster
        if P["song"] == "mountain_king":
            sp = spb / (1 + 0.35 * rep)
        for k, (m, b) in enumerate(notes):
            if P["song"] == "mountain_king":           # Grieg's accelerando inside each pass too
                sp *= 0.993
            out.append((t, m))
            t += b * sp
    return out, t


def plan(P):
    """Hit points, outgoing velocities and bar angles for the whole song (deterministic)."""
    rng = np.random.default_rng(P["plan_seed"])
    hits, t_end = _times(P)
    p = np.array([540.0, 0.0])
    v = np.array([0.0, 0.0])
    t_prev = 0.0
    # first hit: fall from rest
    pts, vin, vout, bars = [], [], [], []
    dt0 = hits[0][0]
    p_hit = p + v * dt0 + np.array([0, .5 * G * dt0 * dt0])
    v_in = v + np.array([0, G * dt0])
    side = 1
    x_lo, x_hi = 170.0, 910.0
    placed = []
    for i, (t, m) in enumerate(hits):
        if i + 1 < len(hits):
            dt = hits[i + 1][0] - t
        else:
            dt = 0.6
        best = None
        for attempt in range(24):
            if (p_hit[0] + side * 120 > x_hi) or (p_hit[0] - side * 120 < x_lo and side < 0):
                side = -side
            dx = side * rng.uniform(0.6, 1.0) * min(400, 460 * dt + 90)
            if not (x_lo < p_hit[0] + dx < x_hi):
                dx = -dx
            dy = P["drift"] * dt * rng.uniform(0.7, 1.3) + 30
            v_out = np.array([dx / dt, (dy - 0.5 * G * dt * dt) / dt])
            # path must stay clear of every bar placed so far
            ts = np.linspace(0.04, dt - 0.04, 14) if dt > 0.1 else np.array([dt / 2])
            path = p_hit + v_out * ts[:, None] + np.c_[np.zeros(len(ts)), .5 * G * ts * ts]
            clear = True
            for (q, ang, _) in placed[-14:]:
                d = path - q
                tx, ty = math.cos(ang), math.sin(ang)
                along = np.clip(d[:, 0] * tx + d[:, 1] * ty, -P["bar_len"] / 2, P["bar_len"] / 2)
                dist = np.hypot(d[:, 0] - along * tx, d[:, 1] - along * ty)
                if (dist < 34).any():
                    clear = False
                    break
            if clear or attempt == 23:
                best = (dx, dy, v_out)
                break
            side = -side if attempt % 2 else side
        dx, dy, v_out = best
        n = v_out - v_in
        n /= (np.linalg.norm(n) + 1e-9)
        ang = math.atan2(n[1], n[0]) + math.pi / 2          # bar runs perpendicular to the impulse
        bar_c = p_hit - n * 20                                # ball (r=12) rests on the bar's face (half-thickness 8)
        placed.append((bar_c, ang, m))
        pts.append(p_hit.copy())
        vin.append(v_in.copy())
        vout.append(v_out.copy())
        p_next = p_hit + v_out * dt + np.array([0, .5 * G * dt * dt])
        v_in = v_out + np.array([0, G * dt])
        p_hit = p_next
        side = -side if rng.random() < 0.75 else side
    return hits, np.array(pts), np.array(vout), placed, t_end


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
