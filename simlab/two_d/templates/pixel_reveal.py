"""Pixel reveal: ~3,000 balls pour into a glass jar in what looks like random colours... and
when the last one settles they form a picture. The physics is simulated once in full (C engine,
deterministic), each ball is coloured by the picture at the spot where it comes to rest, and the
same run is played back. Nothing is nudged: every ball lands exactly where physics put it."""
import json
import math
from pathlib import Path

import cv2
import numpy as np

from simlab.common.music import scale_freq
from simlab.common.phys2d import World, polyline_caps
from simlab.two_d import kit, hud

NAME = "pixel_reveal"
W, H = 1080, 1920
JX0, JX1, JY1 = 80, 1000, 1790
PICS = {  # name: (on-screen label, emoji for titles)
    "sunset": ("SUNSET", "🌅"), "watermelon": ("WATERMELON", "🍉"), "heart": ("HEART", "❤️"),
    "smiley": ("SMILEY", "😊"), "rainbow": ("RAINBOW", "🌈"), "earth": ("PLANET EARTH", "🌍"),
    "mushroom": ("MUSHROOM", "🍄"), "fish": ("FISH", "🐟"), "pizza": ("PIZZA", "🍕"), "cat": ("CAT", "🐱"),
}


# Pictures you choose: drop .png/.jpg files into assets/pictures/ (see the README there).
MY_PICS = Path(__file__).resolve().parents[3] / "assets" / "pictures"
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


def my_pictures():
    """{file name: (label, emoji)} for the owner's own pictures in assets/pictures/."""
    if not MY_PICS.is_dir():
        return {}
    meta = {}
    mf = MY_PICS / "pictures.json"
    if mf.exists():
        try:
            meta = json.loads(mf.read_text())
        except ValueError:
            meta = {}
    out = {}
    for f in sorted(MY_PICS.iterdir()):
        if f.suffix.lower() in IMG_EXT:
            m = meta.get(f.name, {})
            label = m.get("label") or f.stem.replace("_", " ").replace("-", " ").upper()
            out[f.name] = (label[:18], m.get("emoji", ""))
    return out


def pic_info(name):
    """(label, emoji) of a built-in picture or one of the owner's files."""
    if name in PICS:
        return PICS[name]
    return my_pictures().get(name, (Path(name).stem.upper()[:18], ""))


def _load_own(name, w, h):
    """The owner's picture fitted (not stretched) into the square the pile fills; the margin takes
    the picture's own edge colour so the balls round the sides blend in."""
    img = cv2.imread(str(MY_PICS / name), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(name)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:                                   # transparent PNG: flatten onto white
        a = img[..., 3:4].astype(np.float32) / 255
        img = (img[..., :3].astype(np.float32) * a + 255 * (1 - a)).astype(np.uint8)
    ih, iw = img.shape[:2]
    k = min(w / iw, h / ih)
    nw, nh = max(1, int(round(iw * k))), max(1, int(round(ih * k)))
    small = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    edge = np.concatenate([small[0], small[-1], small[:, 0], small[:, -1]]).reshape(-1, 3)
    canvas = np.empty((h, w, 3), np.uint8)
    canvas[:] = np.median(edge, axis=0).astype(np.uint8)
    y0, x0 = (h - nh) // 2, (w - nw) // 2
    if nh < h:
        y0 = h - nh                                          # sit the picture on the jar floor
    canvas[y0:y0 + nh, x0:x0 + nw] = small
    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) / 255


def picture(name, w=300, h=300):
    """RGB float image in [0,1] (h,w), drawn with simple bold shapes (reads well at ~50x55 balls),
    or the owner's own picture file when `name` is one."""
    if name not in PICS:
        return _load_own(name, w, h)
    img = np.zeros((h, w, 3), np.uint8)
    C = lambda hx: tuple(int(hx[i:i + 2], 16) for i in (5, 3, 1))  # BGR from #rrggbb

    def circ(x, y, r, col):
        cv2.circle(img, (int(x * w), int(y * h)), int(r * w), C(col), -1, cv2.LINE_AA)

    def poly(pts, col):
        cv2.fillPoly(img, [np.array([[int(px * w), int(py * h)] for px, py in pts])], C(col), cv2.LINE_AA)

    def rect(x0, y0, x1, y1, col):
        cv2.rectangle(img, (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h)), C(col), -1)

    if name == "sunset":
        for k in range(12):
            t = k / 11
            col = np.array([255, 120 + 80 * t, 60 + 40 * t]) * (1 - t) + np.array([255, 70, 120]) * t
            rect(0, k / 12 * .62, 1, (k + 1) / 12 * .62, "#%02x%02x%02x" % tuple(int(v) for v in np.clip(col, 0, 255)))
        circ(.5, .55, .2, "#ffe066")
        poly([(0, .62), (.18, .42), (.34, .62)], "#3b2a5a")
        poly([(.55, .62), (.78, .36), (1, .62)], "#2d2148")
        rect(0, .62, 1, 1, "#1d4e89")
        for k in range(5):
            rect(.3 + k * .02, .66 + k * .06, .7 - k * .02, .68 + k * .06, "#ffd166")
    elif name == "watermelon":
        rect(0, 0, 1, 1, "#bfe9ff")
        cv2.ellipse(img, (w // 2, int(h * .25)), (int(w * .55), int(h * .7)), 0, 0, 180, C("#2f9e44"), -1)
        cv2.ellipse(img, (w // 2, int(h * .25)), (int(w * .5), int(h * .64)), 0, 0, 180, C("#e9f5db"), -1)
        cv2.ellipse(img, (w // 2, int(h * .25)), (int(w * .46), int(h * .6)), 0, 0, 180, C("#ff4d6d"), -1)
        rng = np.random.default_rng(3)
        for _ in range(14):
            a = rng.uniform(.3, 2.8)
            rr = rng.uniform(.15, .42)
            circ(.5 + math.cos(a) * rr, .25 + math.sin(a) * rr * 1.2, .022, "#1b1b1b")
    elif name == "heart":
        rect(0, 0, 1, 1, "#ffd6e7")
        t = np.linspace(0, 2 * math.pi, 200)
        x = 16 * np.sin(t) ** 3
        y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        poly(list(zip(.5 + x / 38, .5 + y / 38)), "#e63946")
        circ(.36, .36, .06, "#ff8fa3")
    elif name == "smiley":
        rect(0, 0, 1, 1, "#a2d2ff")
        circ(.5, .5, .42, "#ffd60a")
        circ(.36, .4, .06, "#3d2c00")
        circ(.64, .4, .06, "#3d2c00")
        cv2.ellipse(img, (w // 2, int(h * .55)), (int(w * .22), int(h * .17)), 0, 10, 170, C("#3d2c00"), max(3, w // 30), cv2.LINE_AA)
    elif name == "rainbow":
        rect(0, 0, 1, 1, "#cdeffd")
        cols = ["#ff595e", "#ff924c", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93"]
        for k, cc in enumerate(cols):
            circ(.5, .95, .55 - k * .07, cc)
        circ(.5, .95, .13, "#cdeffd")
        for x in (.18, .82):
            circ(x, .9, .12, "#ffffff")
            circ(x + .1, .93, .1, "#ffffff")
            circ(x - .1, .93, .1, "#ffffff")
    elif name == "earth":
        rect(0, 0, 1, 1, "#0b1026")
        circ(.5, .5, .42, "#1e6fd9")
        rng = np.random.default_rng(5)
        n = kit.noise(h, w, 40, rng)
        yy, xx = np.mgrid[0:h, 0:w]
        inside = (xx / w - .5) ** 2 + (yy / h - .5) ** 2 < .42 ** 2
        land = inside & (n > .55)
        img[land] = C("#3fae5a")
        img[inside & (n > .8)] = C("#f1f1f1")
    elif name == "mushroom":
        rect(0, 0, 1, 1, "#d8f3dc")
        rect(.38, .5, .62, .95, "#fff3e0")
        cv2.ellipse(img, (w // 2, int(h * .55)), (int(w * .45), int(h * .42)), 0, 180, 360, C("#e63946"), -1)
        for (x, y, r) in [(.35, .3, .07), (.6, .22, .06), (.72, .42, .05), (.25, .46, .05), (.5, .42, .05)]:
            circ(x, y, r, "#ffffff")
    elif name == "fish":
        rect(0, 0, 1, 1, "#90e0ef")
        cv2.ellipse(img, (int(w * .45), h // 2), (int(w * .3), int(h * .2)), 0, 0, 360, C("#ff9f1c"), -1)
        poly([(.72, .5), (.95, .3), (.95, .7)], "#ff9f1c")
        for x in (.35, .45, .55):
            rect(x, .31, x + .035, .69, "#ffffff")
        circ(.25, .45, .035, "#1b1b1b")
    elif name == "pizza":
        rect(0, 0, 1, 1, "#ffe8d6")
        poly([(.1, .12), (.9, .12), (.5, .95)], "#ffb703")
        rect(.1, .08, .9, .18, "#bc6c25")
        for (x, y) in [(.35, .3), (.6, .3), (.48, .5), (.42, .7), (.56, .62), (.3, .22)]:
            circ(x, y, .05, "#d62828")
    elif name == "cat":
        rect(0, 0, 1, 1, "#e9d5ff")
        circ(.5, .58, .34, "#f4a261")
        poly([(.2, .42), (.25, .08), (.45, .3)], "#f4a261")
        poly([(.8, .42), (.75, .08), (.55, .3)], "#f4a261")
        circ(.38, .52, .05, "#1b1b1b")
        circ(.62, .52, .05, "#1b1b1b")
        poly([(.46, .64), (.54, .64), (.5, .69)], "#e76f51")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32) / 255


def sample_params(rng):
    # your own pictures take over as soon as there is one in assets/pictures/
    # (config.json "pixel_reveal_pictures": "mine" only yours, "mix" yours and the built-in ones)
    own = sorted(my_pictures())
    mode = _mode()
    pool = own if (own and mode == "mine") else (own + sorted(PICS) if own else sorted(PICS))
    return {"pic": str(rng.choice(pool)), "r": float(rng.uniform(8.6, 9.6)), "n": int(rng.choice([2400, 2600, 2800])),
            "rate": float(rng.uniform(115, 135)), "sweep": float(rng.uniform(0.28, 0.4)),
            "bg": str(rng.choice(["#06070c", "#0a0a12"])), "root": float(rng.choice([220.0, 246.9])),
            "scale": str(rng.choice(["pentatonic", "major"]))}


def _mode():
    try:
        cfg = json.loads((Path(__file__).resolve().parents[3] / "config.json").read_text())
        return cfg.get("pixel_reveal_pictures", "mine")
    except (OSError, ValueError):
        return "mine"


class Sim:
    fps = 60
    max_seconds = 45
    hold_seconds = 3.5
    voices = 4

    def __init__(self, P, rng):
        self.P, self.rng, self.t = P, rng, 0.0
        # ---- pass 1: simulate the whole pour once and record every frame
        w = World(gravity=(0, 2000), e_ball=0.12, mu_ball=0.35, damping=0.25, cap=P["n"] + 16)
        jar = [(JX0, 640), (JX0, JY1), (JX1, JY1), (JX1, 640)]
        self.jar = jar
        w.set_walls(polyline_caps(jar, 14), e=0.1, f=0.25)
        w.bounds = (JX0 - 4, 0, JX1 + 4, 2000)          # anything that hops the rim is gone
        r = P["r"]
        dt = 1 / self.fps
        frames, spout = [], []
        made, t, settle_t = 0, 0.0, None
        acc = 0.0
        while t < self.max_seconds:
            sx = 540 + math.sin(t * P["sweep"] * 2 * math.pi) * (JX1 - JX0 - 80) / 2
            if made < P["n"]:
                acc += P["rate"] * min(1, 0.25 + t / 3) * dt
                k = int(acc)
                acc -= k
                k = min(k, P["n"] - made)
                if k:
                    xs = sx + (np.arange(k) - (k - 1) / 2) * 2.3 * r
                    w.add(xs, np.full(k, 560.0), r, vx=0, vy=1150)
                    made += k
            w.step(dt, substeps=6, iters=4)
            frames.append(np.c_[w.x[: w.n], w.y[: w.n], w.active[: w.n]].astype(np.float32))
            spout.append(sx)
            t += dt
            if made >= P["n"]:
                sp = np.hypot(w.vx[: w.n], w.vy[: w.n])
                self._made_t = getattr(self, "_made_t", t)
                if settle_t is None and (np.percentile(sp, 98) < 20 or t - self._made_t > 3.0):
                    settle_t = t
                if settle_t is not None and t - settle_t > 0.6:
                    break
        self.frames, self.spout = frames, spout
        self.settle_t = settle_t
        self.n_frames = len(frames)
        fin = frames[-1][:, :2]
        self.fin_alive = frames[-1][:, 2] > 0
        self.fin = fin
        # ---- colour every ball by the picture at its resting spot (picture fills the pile)
        top = float(np.percentile(fin[self.fin_alive, 1], 1.5)) - r
        self.pile_top = top
        pic = picture(P["pic"], 300, 300)
        u = np.clip((fin[:, 0] - JX0) / (JX1 - JX0), 0, .999)
        v = np.clip((fin[:, 1] - top) / (JY1 - top), 0, .999)
        self.colors = pic[(v * 300).astype(int), (u * 300).astype(int)]
        self.pic = pic
        self.events, self.end_t, self.reveal_t = [], None, None
        self.bed = {"root": P["root"] / 2, "scale": P["scale"], "level": .035}
        # audio: a soft rain of ticks while pouring, then the reveal chord
        last = 0
        for f in range(0, self.n_frames, 3):
            nn = len(frames[f])
            if nn > last:
                self.events.append({"t": f / self.fps, "kind": "tick", "intensity": .12 + .1 * rng.random(),
                                    "pan": (spout[f] - 540) / 540 * .6})
                last = nn
        self.reveal_t = self.n_frames / self.fps
        for q in range(6):
            self.events.append({"t": self.reveal_t + .05 + q * .14, "kind": "note", "timbre": "bell", "intensity": .7,
                                "pitch": scale_freq(5 + q * 2, P["root"], P["scale"])})
        self.events.append({"t": self.reveal_t, "kind": "whoosh", "intensity": .6})

    @property
    def done(self):
        return self.t >= self.reveal_t

    def step(self, dt):
        pass

    def quality(self):
        return self.settle_t is not None and self.fin_alive.sum() > 0.97 * self.P["n"] and 20 < self.reveal_t < 44

    def facts(self):
        lab, emo = pic_info(self.P["pic"])
        return {"pic": self.P["pic"], "label": lab, "emoji": emo,
                "balls": int(self.P["n"]), "seconds": round(self.reveal_t, 1)}

    def draw(self, c, t):
        P = self.P
        f = min(self.n_frames - 1, int(t * self.fps))
        pos = self.frames[f]
        c.rect((JX0 + JX1) / 2, (640 + JY1) / 2, (JX1 - JX0) / 2, (JY1 - 640) / 2, (.6, .75, 1), alpha=.05, radius=12)
        if len(pos):
            m = pos[:, 2] > 0
            c.discs(pos[m, 0], pos[m, 1], P["r"] * 0.97, self.colors[: len(pos)][m], shaded=True)
        kit.glass_walls(c, self.jar, width=14)
        # spout
        if f < self.n_frames - 1 and len(pos) < P["n"]:
            sx = self.spout[f]
            c.rect(sx, 535, 46, 22, (.85, .88, .95), radius=10)
        n = len(pos)
        c.text(f"{hud.big(P['n'])} balls", 540, 150, 72)
        c.text("They're making a picture… wait for it", 540, 235, 40, color=(.78, .8, .88), bold=False)
        kit.bar(c, 240, 330, 600, 14, n / P["n"], (1, 1, 1))
        if t >= self.reveal_t:
            k = min(1.0, (t - self.reveal_t) / 0.6)
            # sweep highlight across the finished picture
            x = JX0 + (JX1 - JX0) * k
            c.glow_dot(x, (self.pile_top + JY1) / 2, 260, (1, 1, 1), .25 * (1 - k))
            c.text(pic_info(P["pic"])[0], 540, 470, 96 if len(pic_info(P["pic"])[0]) <= 12 else 64, alpha=k)
