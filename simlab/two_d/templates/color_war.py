"""Color war: four colours split a tiled arena. Each colour's balls fly freely over their own
tiles and flip any enemy tile they touch (bouncing off it). Every few seconds each colour gets
new balls in proportion to its territory, so a lead snowballs until one colour owns the board.
Nothing is scripted: the winner is whoever the physics favours. Hook: "Which color wins?"."""
import math

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.two_d import kit
from simlab.two_d.canvas import hex2rgb

NAME = "color_war"
W, H = 1080, 1920
AX0, AY0, AS = 60, 500, 960          # arena origin + size (px)
TEAMS = {"RED": "#ff4d5e", "BLUE": "#3d7bff", "GREEN": "#2ecf72", "YELLOW": "#ffc93c",
         "PURPLE": "#a35cff", "ORANGE": "#ff8a2a", "PINK": "#ff5fc8", "CYAN": "#22d3ee"}
EMOJI = {"RED": "🔴", "BLUE": "🔵", "GREEN": "🟢", "YELLOW": "🟡", "PURPLE": "🟣", "ORANGE": "🟠", "PINK": "🩷", "CYAN": "🩵"}


def sample_params(rng):
    sets = [["RED", "BLUE", "GREEN", "YELLOW"], ["ORANGE", "PURPLE", "CYAN", "GREEN"], ["PINK", "BLUE", "YELLOW", "GREEN"],
            ["RED", "CYAN", "YELLOW", "PURPLE"]]
    names = list(sets[int(rng.integers(len(sets)))])
    rng.shuffle(names)
    return {"teams": [str(n) for n in names], "cell": int(rng.choice([24, 30, 32])), "speed": float(rng.uniform(650, 760)),
            "r": float(rng.uniform(10, 12)), "wave": float(rng.uniform(2.6, 3.2)), "per_wave": int(rng.choice([6, 7, 8])),
            "layout": str(rng.choice(["quads", "stripes", "rings"])), "bg": str(rng.choice(["#07080c", "#0a0a10"])),
            "root": float(rng.choice([220.0, 246.9])), "scale": str(rng.choice(["pentatonic", "major"]))}


class Sim:
    fps = 60
    max_seconds = 58
    hold_seconds = 3.5
    voices = 6

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        n = AS // P["cell"]
        self.n = n
        self.cs = AS / n
        yy, xx = np.mgrid[0:n, 0:n]
        if P["layout"] == "quads":
            own = (yy >= n // 2) * 2 + (xx >= n // 2)
        elif P["layout"] == "stripes":
            own = np.minimum(xx * 4 // n, 3)
        else:   # concentric squares from the corners: 4 bands of equal-ish area by angle
            ang = (np.arctan2(yy - n / 2 + .5, xx - n / 2 + .5) + math.pi) / (2 * math.pi)
            own = np.minimum((ang * 4).astype(int), 3)
        self.own = own.astype(np.int8)
        self.cols = np.array([hex2rgb(TEAMS[k]) for k in P["teams"]], np.float32)
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.team = np.zeros(0, int)
        self.born = np.zeros(0)
        for k in range(4):
            self._add(k, 1)
        self.next_wave = P["wave"]
        self.wave_no = 0
        self.flips = np.zeros(4, int)
        self.alive_teams = [True] * 4
        self.out_t = [None] * 4
        self.sparks = kit.Sparks(rng, gravity=0)
        self.flash = np.zeros((n, n), np.float32)
        self.events, self.end_t, self.winner, self.win_t = [], None, None, None
        self.last_tick = np.full(4, -1.0)
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .03}
        self.history = []

    @property
    def done(self):
        return self.end_t is not None and self.t > self.end_t

    def share(self):
        return np.bincount(self.own.ravel(), minlength=4) / self.own.size

    def _add(self, k, m):
        cells = np.argwhere(self.own == k)
        if not len(cells) or m <= 0:
            return
        # spawn on own tiles, preferring tiles deep inside own territory
        pick = cells[self.rng.integers(len(cells), size=m)]
        p = (pick[:, ::-1] + 0.5) * self.cs + (AX0, AY0)
        a = self.rng.uniform(0, 2 * math.pi, m)
        v = np.c_[np.cos(a), np.sin(a)] * self.P["speed"]
        self.p = np.vstack([self.p, p])
        self.v = np.vstack([self.v, v])
        self.team = np.r_[self.team, np.full(m, k)]
        self.born = np.r_[self.born, np.full(m, self.t)]

    def _cell(self, x, y):
        cx = np.clip(((x - AX0) / self.cs).astype(int), 0, self.n - 1)
        cy = np.clip(((y - AY0) / self.cs).astype(int), 0, self.n - 1)
        return cx, cy

    def step(self, dt):
        P, t = self.P, self.t
        self.flash *= math.exp(-dt * 6)
        self.sparks.step(dt, t)
        if self.end_t is not None:
            return
        # reinforcement waves: balls in proportion to territory (the leader snowballs)
        if t >= self.next_wave:
            self.wave_no += 1
            sh = self.share()
            # armies follow territory: the bigger side gets more, the smaller side loses balls
            wts = sh ** 3
            total = P["per_wave"] * 4 * (1 + self.wave_no * 0.6)
            for k in range(4):
                if not self.alive_teams[k]:
                    continue
                want = max(1, int(round(total * wts[k] / wts.sum())))
                have = int((self.team == k).sum())
                if want > have:
                    self._add(k, want - have)
                elif want < have:
                    idx = self.rng.choice(np.nonzero(self.team == k)[0], have - want, replace=False)
                    for q in idx[:30]:
                        self.sparks.burst(self.p[q, 0], self.p[q, 1], self.cols[k], n=6, speed=240, life=.35, t=t)
                    keep = np.ones(len(self.team), bool)
                    keep[idx] = False
                    self.p, self.v, self.team, self.born = self.p[keep], self.v[keep], self.team[keep], self.born[keep]
            self.next_wave = t + P["wave"]
            self.events.append({"t": t, "kind": "whoosh", "intensity": .3})
        r = P["r"]
        sub = 4
        h = dt / sub
        for _ in range(sub):
            self.p += self.v * h
            # arena walls
            for ax, lo, hi in ((0, AX0 + r, AX0 + AS - r), (1, AY0 + r, AY0 + AS - r)):
                m = self.p[:, ax] < lo
                self.p[m, ax] = 2 * lo - self.p[m, ax]
                self.v[m, ax] = np.abs(self.v[m, ax])
                m = self.p[:, ax] > hi
                self.p[m, ax] = 2 * hi - self.p[m, ax]
                self.v[m, ax] = -np.abs(self.v[m, ax])
            # enemy tiles: probe the leading edge in x and in y separately
            for ax in (0, 1):
                probe = self.p.copy()
                probe[:, ax] += np.sign(self.v[:, ax]) * r
                cx, cy = self._cell(probe[:, 0], probe[:, 1])
                hit = self.own[cy, cx] != self.team
                if not hit.any():
                    continue
                idx = np.nonzero(hit)[0]
                self.v[idx, ax] *= -1
                # one ball flips one tile per contact
                for i in idx:
                    old = self.own[cy[i], cx[i]]
                    self.own[cy[i], cx[i]] = self.team[i]
                    self.flips[self.team[i]] += 1
                    self.flash[cy[i], cx[i]] = 1.0
                    k = self.team[i]
                    if t - self.last_tick[k] > 0.06:
                        self.last_tick[k] = t
                        self.events.append({"t": t, "kind": "note", "timbre": "soft", "intensity": .32,
                                            "pitch": scale_freq(k * 2 + int(self.share()[k] * 8), P["root"], P["scale"]),
                                            "pan": (self.p[i, 0] - 540) / 540 * .7})
                # small angle noise so balls never lock into a loop
                j = self.rng.uniform(-0.05, 0.05, len(idx))
                c, s = np.cos(j), np.sin(j)
                vx, vy = self.v[idx, 0].copy(), self.v[idx, 1].copy()
                self.v[idx, 0], self.v[idx, 1] = c * vx - s * vy, s * vx + c * vy
            # a ball whose own tile was taken from under it is "trapped": it just keeps fighting out
        # elimination
        sh = self.share()
        for k in range(4):
            sh = self.share()
            if self.alive_teams[k] and (sh[k] == 0 or (t > 8 and sh[k] < 0.03)):
                # knocked out below 3%: its last tiles go to whoever surrounds them
                ys, xs = np.nonzero(self.own == k)
                for (yy, xx) in zip(ys, xs):
                    nb = self.own[max(0, yy - 1):yy + 2, max(0, xx - 1):xx + 2].ravel()
                    nb = nb[nb != k]
                    self.own[yy, xx] = np.bincount(nb, minlength=4).argmax() if len(nb) else int(np.argmax(sh))
                    self.flash[yy, xx] = 1.0
                self.alive_teams[k] = False
                self.out_t[k] = t
                gone = self.team == k
                for q in np.nonzero(gone)[0][:40]:
                    self.sparks.burst(self.p[q, 0], self.p[q, 1], self.cols[k], n=10, speed=380, life=.5, t=t)
                self.p, self.v, self.team, self.born = self.p[~gone], self.v[~gone], self.team[~gone], self.born[~gone]
                self.events.append({"t": t, "kind": "pop", "intensity": .9})
                self.events.append({"t": t + .02, "kind": "thud", "intensity": .6})
        if sum(self.alive_teams) == 1 and self.winner is None:
            self.winner = self.alive_teams.index(True)
            self.win_t = t
            self.end_t = t + 0.3
            for q in range(6):
                self.events.append({"t": t + q * .16, "kind": "note", "timbre": "bell", "intensity": .8,
                                    "pitch": scale_freq(7 + q * 2, P["root"], P["scale"])})
            for q in range(5):
                self.sparks.burst(AX0 + AS * self.rng.random(), AY0 + AS * self.rng.random(), self.cols[self.winner],
                                  n=50, speed=700, life=1.2, t=t + 0)
        self.history.append(sh)

    def quality(self):
        return self.winner is not None and 24 < self.win_t < 56

    def facts(self):
        return {"winner": self.P["teams"][self.winner] if self.winner is not None else None,
                "emoji": EMOJI.get(self.P["teams"][self.winner], "") if self.winner is not None else "",
                "teams": self.P["teams"], "win_seconds": round(self.win_t, 1) if self.win_t else None,
                "balls": int(len(self.p))}

    def draw(self, c, t):
        P = self.P
        n, cs = self.n, self.cs
        # tiles: team colour (darker), flash brighter when just flipped, thin gaps between tiles
        base = self.cols[self.own] * 0.6 + self.flash[..., None] * 0.4
        img = cv2.resize(base, (AS, AS), interpolation=cv2.INTER_NEAREST)
        g = np.ones((AS, AS), np.float32)
        step = AS / n
        for k in range(1, n):
            q = int(round(k * step))
            g[q - 1:q + 1, :] *= 0.84
            g[:, q - 1:q + 1] *= 0.84
        img *= g[..., None]
        c.img[AY0:AY0 + AS, AX0:AX0 + AS] = img
        c.rect(AX0 + AS / 2, AY0 + AS / 2, AS / 2 + 6, AS / 2 + 6, (.9, .92, 1), radius=10, outline=6, alpha=.8)
        # balls: lighter tint of their colour with a white rim, so they pop off their own tiles
        if len(self.p):
            cols = np.clip(self.cols[self.team] * 0.75 + 0.3, 0, 1)
            c.discs(self.p[:, 0], self.p[:, 1], P["r"], cols, rim=(1, 1, 1), rim_w=2.5, shaded=True)
        self.sparks.draw(c, t)
        # HUD: title, stacked share bar, per-colour % and ball counts
        c.text("Which color wins?", 540, 170, 76)
        c.text("Biggest territory gets the most balls", 540, 255, 40, color=(.76, .78, .86), bold=False)
        sh = self.share()
        x = 90.0
        bw = 900.0
        for k in range(4):
            wk = bw * sh[k]
            if wk > 1:
                c.rect(x + wk / 2, 400, wk / 2, 24, self.cols[k], radius=6 if wk > 14 else 0)
            x += wk
        for k in range(4):
            cx = 180 + k * 240
            a = 1.0 if self.alive_teams[k] else 0.3
            c.circle(cx - 70, 1610, 16, self.cols[k], alpha=a)
            c.text(f"{sh[k] * 100:.0f}%", cx + 18, 1610, 46, alpha=a)
            nb = int((self.team == k).sum())
            c.text(f"{nb} ball{'s' if nb != 1 else ''}" if self.alive_teams[k] else "OUT", cx, 1665, 30,
                   color=(.7, .72, .8), bold=False, alpha=a)
        if self.winner is not None and t >= self.win_t:
            a = min(1, (t - self.win_t) * 3)
            name = P["teams"][self.winner]
            c.rect(540, AY0 + AS / 2, 400, 110, (0.02, 0.02, 0.03), alpha=.88 * a, radius=36)
            c.rect(540, AY0 + AS / 2, 400, 110, self.cols[self.winner], alpha=a, radius=36, outline=6)
            c.glow_dot(540, AY0 + AS / 2, 380, self.cols[self.winner], .5 * a)
            c.text(f"{name} WINS!", 540, AY0 + AS / 2, 104, color=(1, 1, 1), alpha=a)
