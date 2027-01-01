"""Ball-drop "guess the image" renderer.

Thousands of balls pour into a box; the settled pile forms a Pokémon's official
artwork from PokeAPI. The physics runs once (pymunk) and records every ball's
position per frame; each ball is then coloured by the artwork under its final
spot and the recorded motion is drawn. Sound is synthesised here (no music).
1080x1920, 30 fps, about 25 s.

  python -m simlab.guess_image.render --id 921 --day 1 --out out/guess
"""
import argparse, csv, math, os, random, subprocess, sys, urllib.request, wave
from pathlib import Path

import numpy as np
import pymunk
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
CACHE = str(ROOT / "work" / "guess_image_cache")
DATA_URL = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/{}.csv"
ART_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{}.png"
FONT_BLACK = str(ROOT / "assets" / "fonts" / "InterDisplay-Black.otf")
FONT_BOLD = str(ROOT / "assets" / "fonts" / "Inter-ExtraBold.otf")
BRAND = "SIM LABZ"
TYPE_COLORS = {
    "normal": "#A8A77A", "fire": "#EE8130", "water": "#6390F0", "electric": "#F7D02C",
    "grass": "#7AC74C", "ice": "#96D9D6", "fighting": "#C22E28", "poison": "#A33EA1",
    "ground": "#E2BF65", "flying": "#A98FF3", "psychic": "#F95587", "bug": "#A6B91A",
    "rock": "#B6A136", "ghost": "#735797", "dragon": "#6F35FC", "dark": "#705746",
    "steel": "#B7B7CE", "fairy": "#D685AD",
}

W, H, FPS = 1080, 1920, 30
R = 9.0                       # ball radius (px)
BOX_L, BOX_R = 50, 1030       # inner walls
BOX_BOT = 1590                # inner floor
BOX_TOP = 560                 # top of the image area we aim to fill
SPOUT_Y = 430
T_START = 0.6                 # balls start pouring
POUR = 15.5                   # seconds of pouring
SETTLE = 1.5                  # extra seconds for the pile to settle
CD = 3.0                      # 3-2-1 after it settles
HOLD = 4.5                    # reveal hold
SS = 2                        # supersampling for smooth circles
BG_BALL = (238, 236, 248)     # colour for balls outside the Pokémon

def fetch(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
    return path


def table(name):
    p = fetch(DATA_URL.format(name), os.path.join(CACHE, name + ".csv"))
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pokemon_info(pid):
    names = {r["pokemon_species_id"]: r["name"] for r in table("pokemon_species_names")
             if r["local_language_id"] == "9"}
    gen = {r["id"]: r["generation_id"] for r in table("pokemon_species")}
    tnames = {r["id"]: r["identifier"] for r in table("types")}
    types = sorted((r for r in table("pokemon_types") if r["pokemon_id"] == str(pid)),
                   key=lambda r: int(r["slot"]))
    return {
        "id": pid,
        "name": names[str(pid)],
        "gen": int(gen[str(pid)]),
        "types": [tnames[r["type_id"]] for r in types],
    }


def artwork(pid):
    p = fetch(ART_URL.format(pid), os.path.join(CACHE, "art", f"{pid}.png"))
    return Image.open(p).convert("RGBA")


# ---------------------------------------------------------------- helpers
def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def font(path, size):
    return ImageFont.truetype(path, size)


def text_center(draw, cx, cy, txt, fnt, fill, stroke=0, stroke_fill=(0, 0, 0)):
    draw.text((cx, cy), txt, font=fnt, fill=fill, anchor="mm",
              stroke_width=stroke, stroke_fill=stroke_fill)


def fit_font(path, txt, max_w, start):
    size = start
    while size > 40:
        f = font(path, size)
        if f.getlength(txt) <= max_w:
            return f
        size -= 4
    return font(path, size)


# ---------------------------------------------------------------- static layers
def make_background(c1, c2):
    """Vertical gradient between two colours (numpy for speed)."""
    y = np.linspace(0, 1, H)[:, None, None]
    a, b = np.array(c1)[None, None], np.array(c2)[None, None]
    g = a + (b - a) * y
    g = np.broadcast_to(g, (H, W, 3)).astype(np.uint8)
    return Image.fromarray(g, "RGB")


def make_rays(n=18, color=(255, 255, 255), alpha=34):
    """Big sunburst image, rotated per frame."""
    S = 2300
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S / 2
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = a0 + math.pi / n
        d.polygon([(c, c), (c + S * math.cos(a0), c + S * math.sin(a0)),
                   (c + S * math.cos(a1), c + S * math.sin(a1))], fill=color + (alpha,))
    return img


def silhouette(art):
    alpha = art.split()[3]
    sil = Image.new("RGBA", art.size, (18, 18, 28, 255))
    sil.putalpha(alpha)
    # white glow outline so it pops on any background
    glow = Image.new("RGBA", art.size, (255, 255, 255, 255))
    glow.putalpha(alpha.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(6)))
    out = Image.new("RGBA", art.size, (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(sil)
    return out


def shadow_of(img, blur=18, opacity=110):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 255))
    sh.putalpha(img.split()[3].point(lambda v: v * opacity // 255).filter(ImageFilter.GaussianBlur(blur)))
    return sh


def pad(img, p=60):
    out = Image.new("RGBA", (img.width + 2 * p, img.height + 2 * p), (0, 0, 0, 0))
    out.alpha_composite(img, (p, p))
    return out



# ---------------------------------------------------------------- physics
def simulate(seed):
    rnd = random.Random(seed)
    space = pymunk.Space()
    space.gravity = (0, 2600)
    space.iterations = 20
    walls = [((BOX_L, 300), (BOX_L, BOX_BOT)), ((BOX_R, 300), (BOX_R, BOX_BOT)),
             ((BOX_L - 20, BOX_BOT), (BOX_R + 20, BOX_BOT))]
    for a, b in walls:
        s = pymunk.Segment(space.static_body, a, b, 0)
        s.friction, s.elasticity = 0.6, 0.1
        space.add(s)

    area = (BOX_R - BOX_L) * (BOX_BOT - BOX_TOP)
    n_target = int(area * 0.885 / (math.pi * R * R))
    steps_per_frame, sub = 2, 3
    dt = 1.0 / (FPS * steps_per_frame) / sub
    total_frames = int((T_START + POUR + SETTLE + CD + HOLD) * FPS)
    sim_frames = int((T_START + POUR + SETTLE) * FPS)
    pour_steps = int(POUR * FPS * steps_per_frame)
    per_step = n_target / pour_steps
    n_spouts = 4

    bodies, frames = [], []
    acc = 0.0
    step = 0
    for f in range(sim_frames):
        t = f / FPS
        for _ in range(steps_per_frame):
            if T_START <= t and step < pour_steps:
                acc += per_step
                k = 0
                while acc >= 1 and len(bodies) < n_target:
                    acc -= 1
                    i = k % n_spouts
                    k += 1
                    # spouts sweep across the box so the pile stays level
                    ph = step / (FPS * steps_per_frame) * (0.9 + 0.17 * i) + i * 1.7
                    x = (BOX_L + BOX_R) / 2 + math.sin(ph) * (BOX_R - BOX_L - 4 * R) / 2
                    x += rnd.uniform(-3, 3)
                    y = SPOUT_Y - rnd.uniform(0, 3 * R) - (k // n_spouts) * 2.2 * R
                    b = pymunk.Body(1, pymunk.moment_for_circle(1, 0, R))
                    b.position = (x, y)
                    b.velocity = (rnd.uniform(-40, 40), 1100)
                    s = pymunk.Circle(b, R)
                    s.friction, s.elasticity = 0.35, 0.05
                    space.add(b, s)
                    bodies.append(b)
                step += 1
            elif T_START <= t:
                step += 1
            for _ in range(sub):
                space.step(dt)
            # damp a little so it settles calmly
            for b in bodies:
                vx, vy = b.velocity
                b.velocity = (vx * 0.999, vy * 0.999)
        pos = np.full((n_target, 2), np.nan, dtype=np.float32)
        for i, b in enumerate(bodies):
            pos[i] = b.position
        frames.append(pos)
    # after the sim, freeze the last positions for the remaining frames
    return np.stack(frames), total_frames


# ---------------------------------------------------------------- colour
def ball_colours(final, art):
    """Map artwork into the box and colour each ball by what lies under it."""
    xs, ys = final[:, 0], final[:, 1]
    ok = ~np.isnan(xs) & (xs > BOX_L) & (xs < BOX_R) & (ys < BOX_BOT + 5)
    # pile surface: per-column highest ball, then a robust "full up to here" line
    cols = np.linspace(BOX_L + 2 * R, BOX_R - 2 * R, 40)
    tops = []
    for c in cols:
        m = ok & (np.abs(xs - c) < 2 * R)
        if m.any():
            tops.append(ys[m].min())
    top = float(np.percentile(tops, 85)) + R
    rect_w, rect_h = BOX_R - BOX_L, int(BOX_BOT - top)

    bbox = art.getbbox()
    a = art.crop(bbox)
    margin = 0.94
    sc = min(rect_w * margin / a.width, rect_h * margin / a.height)
    a = a.resize((max(1, int(a.width * sc)), max(1, int(a.height * sc))), Image.LANCZOS)
    a = ImageEnhance.Color(a).enhance(1.25)
    # light Pokémon (e.g. Mewtwo) get dark filler balls so they stand out
    px = np.asarray(art, dtype=np.float32)
    opaque = px[..., 3] > 128
    lum = (px[..., :3][opaque] @ np.array([0.299, 0.587, 0.114])).mean() if opaque.any() else 0
    fill = BG_BALL if lum < 160 else (58, 54, 92)
    canvas = Image.new("RGBA", (rect_w, rect_h), fill + (255,))
    canvas.alpha_composite(a, ((rect_w - a.width) // 2, (rect_h - a.height) // 2))
    # average over each ball's area: blur by ~ball radius, then point-sample
    img = np.asarray(canvas.convert("RGB").filter(ImageFilter.BoxBlur(int(R * 0.7))), dtype=np.uint8)

    cols_out = np.tile(np.array(fill, np.uint8), (len(final), 1))
    for i in range(len(final)):
        if not ok[i]:
            continue
        px, py = int(xs[i] - BOX_L), int(ys[i] - top)
        if 0 <= px < rect_w and 0 <= py < rect_h:
            cols_out[i] = img[py, px]
    return cols_out, top


# ---------------------------------------------------------------- audio
def make_audio(path, dur, reveal, cd_start, pour_end):
    sr = 44100
    n = int(dur * sr)
    buf = np.zeros(n, np.float32)
    rnd = np.random.default_rng(1)

    def add(start, tone):
        i = int(start * sr)
        j = min(n, i + len(tone))
        if i < n:
            buf[i:j] += tone[: j - i]

    def note(freq, length, vol, decay):
        t = np.arange(int(length * sr)) / sr
        env = np.exp(-t * decay) * np.minimum(1, t * 400)
        return (vol * env * (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t))).astype(np.float32)

    # soft patter of balls while pouring
    t = T_START + 0.4
    while t < pour_end + 1.0:
        fade = 1.0 if t < pour_end else max(0.0, 1 - (t - pour_end))
        add(t, note(rnd.uniform(1800, 3200), 0.04, 0.05 * fade, 90))
        t += rnd.exponential(1 / 45)
    for k in range(3):
        add(cd_start + k, note(1400 if k < 2 else 1800, 0.12, 0.35, 40))
    for k, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
        add(reveal + 0.07 * k, note(f, 1.6, 0.22, 2.5))
    buf = np.clip(buf, -1, 1)
    pcm = (buf * 32767 * 0.9).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())


# ---------------------------------------------------------------- render
def render(pid, number, outdir, seed=None):
    """Render one video; returns (mp4 path, info)."""
    info = pokemon_info(pid)
    art = artwork(pid)
    frames, total = simulate(seed if seed is not None else pid)
    cols, img_top = ball_colours(frames[-1], art)

    t_settled = T_START + POUR + SETTLE
    cd_start = t_settled
    reveal = cd_start + CD
    dur = total / FPS

    bg = make_background((40, 44, 120), (110, 40, 150))
    tcol = hex2rgb(TYPE_COLORS.get(info["types"][0], "#6390F0"))
    bg_r = make_background(mix(tcol, (255, 255, 255), 0.25), mix(tcol, (20, 20, 40), 0.45))
    f_title = font(FONT_BLACK, 104)
    f_brand = font(FONT_BOLD, 40)
    f_small = font(FONT_BOLD, 48)
    name_up = info["name"].upper()
    f_name = fit_font(FONT_BLACK, name_up, W - 120, 140)
    types_txt = " / ".join(x.capitalize() for x in info["types"])
    hint = f"Hint: {types_txt} type · Gen {info['gen']}"
    f_hint = fit_font(FONT_BOLD, hint, W - 140, 50)

    # artwork badge for the reveal
    a = art.crop(art.getbbox())
    bs = 300 / max(a.size)
    a = a.resize((int(a.width * bs), int(a.height * bs)), Image.LANCZOS)
    badge = Image.new("RGBA", (360, 360), (0, 0, 0, 0))
    ImageDraw.Draw(badge).rounded_rectangle([0, 0, 359, 359], 40, fill=(255, 255, 255, 240))
    badge.alpha_composite(a, ((360 - a.width) // 2, (360 - a.height) // 2))
    badge_sh = shadow_of(pad(badge, 40), blur=16, opacity=120)
    badge = pad(badge, 40)

    col_t = [tuple(int(v) for v in c) for c in cols]
    edge = [tuple(max(0, int(v * 0.72)) for v in c) for c in cols]
    rs = R * SS

    os.makedirs(outdir, exist_ok=True)
    slug = f"day{number:04d}_{pid:04d}_{info['name'].lower().replace(' ', '-')}"
    wav = os.path.join(outdir, slug + ".wav")
    mp4 = os.path.join(outdir, slug + ".mp4")
    make_audio(wav, dur, reveal, cd_start, T_START + POUR)

    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4,
    ], stdin=subprocess.PIPE)

    CX = W // 2
    box_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box_layer)
    bd.rounded_rectangle([BOX_L - 14, 330, BOX_R + 14, BOX_BOT + 14], 26, fill=(10, 8, 30, 120))
    bd.line([(BOX_L - 7, 340), (BOX_L - 7, BOX_BOT + 7), (BOX_R + 7, BOX_BOT + 7), (BOX_R + 7, 340)],
            fill=(255, 255, 255, 200), width=6, joint="curve")

    static_layer = None
    for fi in range(total):
        t = fi / FPS
        revealed = t >= reveal
        pos = frames[min(fi, len(frames) - 1)]
        frame = (bg_r if revealed else bg).copy().convert("RGBA")
        frame.alpha_composite(box_layer)

        # balls (supersampled layer); reused once the pile has stopped moving
        if fi >= len(frames) - 1 and static_layer is not None:
            layer = static_layer
        else:
          layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
          ld = ImageDraw.Draw(layer)
          for i in range(len(pos)):
              x, y = pos[i]
              if x != x or y > H + 20:      # nan = not spawned yet
                  continue
              x, y = x * SS, y * SS
              ld.ellipse([x - rs, y - rs, x + rs, y + rs], fill=col_t[i], outline=edge[i], width=SS)
          layer = layer.resize((W, H), Image.BILINEAR)
          if fi >= len(frames) - 1:
              static_layer = layer
        frame.alpha_composite(layer)

        d = ImageDraw.Draw(frame)
        text_center(d, CX, 110, BRAND, f_brand, (255, 255, 255, 230))
        if not revealed:
            k = ease_out(t / 0.5)
            y0 = int(-100 + (210 + 100) * k)
            text_center(d, CX, y0, "GUESS THE POKÉMON!", fit_font(FONT_BLACK, "GUESS THE POKÉMON!", W - 100, 96),
                           (255, 214, 64), 8, (25, 20, 60))
            # hint and status line under the box
            if t >= 5.0:
                al = int(255 * ease_out((t - 5.0) / 0.4))
                hy = 1700
                tw = f_hint.getlength(hint)
                d.rounded_rectangle([CX - tw / 2 - 34, hy - 46, CX + tw / 2 + 34, hy + 46], 46,
                                    fill=(0, 0, 0, int(al * 0.45)))
                text_center(d, CX, hy, hint, f_hint, (255, 255, 255, al))
            if t < cd_start:
                text_center(d, CX, 300, "Guess before it's done!", f_small, (255, 255, 255), 5, (25, 20, 60))
            else:
                num = max(1, 3 - int(t - cd_start))
                ph = (t - cd_start) % 1.0
                ps = 1 + 0.25 * max(0.0, 1 - ph * 4)
                fcd = font(FONT_BLACK, int(64 * ps))
                text_center(d, CX, 300, f"Reveal in {num}...", fcd, (255, 255, 255), 6, (25, 20, 60))
        else:
            tr = t - reveal
            ns = ease_out_back((tr - 0.1) / 0.4)
            if ns > 0.01:
                fn = font(FONT_BLACK, max(10, int(f_name.size * ns)))
                text_center(d, CX, 220, name_up, fn, (255, 214, 64), 10, (25, 20, 60))
            bsz = ease_out_back((tr - 0.35) / 0.45)
            if bsz > 0.01:
                b = badge.resize((max(1, int(badge.width * bsz * 0.85)),) * 2, Image.BILINEAR)
                s = badge_sh.resize(b.size, Image.BILINEAR)
                bx, by = BOX_R - b.width + 30, 330 - 30
                frame.alpha_composite(s, (bx + 8, by + 14))
                frame.alpha_composite(b, (bx, by))
            if tr > 0.8:
                al = int(255 * ease_out((tr - 0.8) / 0.4))
                text_center(d, CX, 1680, "Did you get it? Comment below!", f_small, (255, 255, 255, al), 5, (25, 20, 60))
                text_center(d, CX, 1760, "New Pokémon every day", f_small, (255, 255, 255, al), 5, (25, 20, 60))
            if tr < 0.4:
                frame.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * (1 - tr / 0.4)))))

        ff.stdin.write(frame.convert("RGB").tobytes())

    ff.stdin.close(); ff.wait()
    os.remove(wav)
    if ff.returncode != 0:
        raise SystemExit(f"ffmpeg failed for {pid}")
    return mp4, info




def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, required=True, help="Pokémon id (1-1025)")
    ap.add_argument("--day", type=int, required=True)
    ap.add_argument("--out", default="out/guess")
    a = ap.parse_args()
    mp4, info = render(a.id, a.day, a.out)
    print(mp4, info["name"])


if __name__ == "__main__":
    main()
