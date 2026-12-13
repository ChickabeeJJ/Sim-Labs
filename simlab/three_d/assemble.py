"""Outside Blender: split work into jobs, then stitch rendered shots into a
final video with labels and physics-synced audio."""
from __future__ import annotations

import glob
import importlib
import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from simlab.common import audio, hooks, video

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "Inter-Bold.otf"
TEMPLATES_3D = ["cuts", "softness", "dragon", "domino", "marbles", "cloth_res", "squeeze", "press",
                "gravity_planets", "bounce_stairs", "friction_ramp", "bowling", "ball_pit", "wrecking_ball", "plinko3d", "tower_hit", "blast", "panels", "liquid_types", "liquid_pour", "liquid_sieve", "dam_break", "vortex_bowl", "wind_flag", "balloon", "trampoline", "hourglass", "drop_height", "chain", "cradle", "pendulum_wave3d", "turntable", "catapult", "stairs_cascade", "shape_race", "ski_jump"]
FPS = 30


def load(name):
    return importlib.import_module(f"simlab.three_d.templates.{name}")


def jobs(name, P, chunk=45):
    """List of (shot, f0, f1) chunks so renders can run in parallel."""
    out = []
    for i, s in enumerate(load(name).plan(P)):
        n = s["frames"]
        sk = s.get("skip", 0)
        vis = n - sk
        k = max(1, math.ceil(vis / chunk))
        step = math.ceil(vis / k)
        for j in range(k):
            out.append({"shot": i, "f0": sk + j * step + 1, "f1": min(n, sk + (j + 1) * step)})
    return out


def _bg_is_dark(P, name):
    mod = load(name)
    if "pal" in P:
        from simlab.three_d import kit
        h = kit.PALS[P["pal"] % len(kit.PALS)]["bg"].lstrip("#")
    elif hasattr(mod, "BGS"):
        h = mod.BGS[P.get("bg", 0)].lstrip("#")
    else:
        h = getattr(mod, "PALETTES", [{"bg": "#202020"}])[P.get("palette", 0)]["bg"].lstrip("#")
    lum = sum(int(h[i: i + 2], 16) * w for i, w in zip((0, 2, 4), (0.2126, 0.7152, 0.0722))) / 255
    return lum < 0.5


def _draw_text(img, text, y, size, dark_bg, fill=None):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(str(FONT), size)
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    x = (img.width - (r - l)) / 2 - l
    fill = fill or ((245, 245, 248) if dark_bg else (24, 24, 28))
    shadow = (0, 0, 0, 110) if dark_bg else (255, 255, 255, 140)
    d.text((x + 2, y - (b - t) / 2 + 3), text, font=f, fill=shadow[:3])
    d.text((x, y - (b - t) / 2), text, font=f, fill=fill)


GOLD = {True: (255, 206, 72), False: (196, 112, 0)}      # final-level label colour (dark / light bg)


def _pill(img, text, y, size, scale=1.0):
    """White rounded kicker label with dark text, pop-in scaled, centred at y."""
    sz = int(round(size * scale))
    if sz < 6:
        return
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(str(FONT), sz)
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    w, h = r - l, b - t
    pw, ph = w / 2 + sz * 0.62, h / 2 + sz * 0.42
    d.rounded_rectangle((540 - pw, y - ph, 540 + pw, y + ph), radius=int(ph), fill=(250, 250, 252))
    d.text((540 - w / 2 - l, y - h / 2 - t), text, font=f, fill=(14, 14, 18))


def _dots(img, n, cur, y, dark_bg):
    """Level progress: one dot per level, done/current filled, the final level in gold."""
    d = ImageDraw.Draw(img)
    gap, r = 34, 8
    x0 = 540 - (n - 1) * gap / 2
    on = (245, 245, 248) if dark_bg else (24, 24, 28)
    off = (110, 110, 118) if dark_bg else (150, 150, 158)
    for k in range(n):
        x = x0 + k * gap
        col = GOLD[dark_bg] if (k == n - 1 and k <= cur) else (on if k <= cur else off)
        rr = r + (2 if k == cur else 0)
        if k <= cur:
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=col)
        else:
            d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=col, width=3)


def _shot_events(work_dir, i, s):
    """Physics sound events of shot i, timed from its first visible frame."""
    out = []
    for ef in sorted(glob.glob(str(Path(work_dir) / f"shot{i}" / "events_*.json"))):
        for e in json.load(open(ef)):
            e = dict(e)
            e["t"] = e["t"] - s.get("skip", 0) / FPS
            if e["t"] >= 0:
                out.append(e)
    return out


def _peak_start(events, dur, length):
    """Start of the most intense `length`-second window of a shot (densest, loudest impacts),
    begun a beat early so the teaser shows the build-up into the hit."""
    if dur <= length:
        return 0.0
    best_t = dur * 0.45
    if events:
        ev = sorted((float(e["t"]), float(e.get("intensity", 1))) for e in events)
        ts = np.array([e[0] for e in ev])
        cum = np.concatenate([[0.0], np.cumsum([e[1] for e in ev])])
        j = np.searchsorted(ts, ts + 0.6, side="left")
        score = cum[j] - cum[np.arange(len(ts))]
        best_t = float(ts[int(np.argmax(score))])
    return float(np.clip(best_t - 0.3, 0, dur - length))


def hud_for(name, P, shot, t_in_shot):
    mod = load(name)
    if hasattr(mod, "hud"):
        return mod.hud(P, shot, t_in_shot)
    items = []
    if shot.get("label"):
        items.append((shot["label"], 250, 88))
    if shot.get("sub"):
        items.append((shot["sub"], 345, 46))
    return items


def encode_chunk(work_dir, j):
    """Turn a chunk's PNG frames into a near-lossless mp4 (small artifact) and drop the PNGs."""
    d = Path(work_dir) / f"shot{j['shot']}"
    out = d / f"chunk_{j['f0']:04d}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", str(j["f0"]),
                    "-i", str(d / "f_%04d.png"), "-frames:v", str(j["f1"] - j["f0"] + 1),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "10", "-pix_fmt", "yuv444p", str(out)], check=True)
    for f in range(j["f0"], j["f1"] + 1):
        (d / f"f_{f:04d}.png").unlink(missing_ok=True)
    return out


def _shot_frames(d, n):
    """Yield frames for a shot from PNGs or chunk mp4s (in order)."""
    pngs = sorted(glob.glob(str(d / "f_*.png")))
    if len(pngs) >= n:
        for fp in pngs[:n]:
            yield np.asarray(Image.open(fp).convert("RGB").resize((1080, 1920), Image.LANCZOS)
                             if Image.open(fp).size != (1080, 1920) else Image.open(fp).convert("RGB"))
        return
    chunks = sorted(glob.glob(str(d / "chunk_*.mp4")))
    count = 0
    for c in chunks:
        p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", c, "-vf", "scale=1080:1920:flags=lanczos",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL)   # a short read is caught by the frame count below
        try:
            while True:
                buf = p.stdout.read(1080 * 1920 * 3)
                if len(buf) < 1080 * 1920 * 3:
                    break
                count += 1
                yield np.frombuffer(buf, np.uint8).reshape(1920, 1080, 3)
        finally:                       # also runs when the caller stops early (teaser)
            p.stdout.close()
            if p.poll() is None:
                p.kill()
            p.wait()
    if count < n:
        raise RuntimeError(f"{d}: only {count}/{n} frames available")


TEASE_S = 1.0


def assemble(name, P, work_dir, out_dir, seed=0):
    """Stitch shots into the final short.

    Retention structure (see simlab/common/hooks.py):
    * multi-level videos open with a 1 s flash-forward of the final level's most intense moment
      ("Wait for this one"), then play every level in order with progress dots; the final
      level's label is gold;
    * single-shot videos open with a kicker line instead;
    * the last LOOP_S seconds cross-fade into the first frame so the replay is seamless."""
    work_dir, out_dir = Path(work_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mod = load(name)
    shots = mod.plan(P)
    dark = _bg_is_dark(P, name)
    silent = out_dir / "silent.mp4"
    vw = video.VideoWriter(silent, 1080, 1920, FPS, crf=17)
    events = []
    t_shot = 0.0
    n_shots = len(shots)
    teaser = n_shots >= 3 and not hasattr(mod, "hud")
    multi = n_shots >= 3
    loop_f = int(round(hooks.LOOP_S * FPS))
    first = None
    cover_s = None

    def dark_of(s):
        return s.get("dark") if s.get("dark") is not None else dark

    def overlays(img, s, i, t_in):
        dk = dark_of(s)
        final = multi and i == n_shots - 1
        for text, y, size in hud_for(name, P, s, t_in):
            _draw_text(img, text, y, size, dk, fill=GOLD[dk] if final and y < 300 else None)
        if multi and not hasattr(mod, "hud"):
            _dots(img, n_shots, i, 410 if s.get("sub") else 345, dk)

    if teaser:
        li = n_shots - 1
        s = shots[li]
        n_vis = s["frames"] - s.get("skip", 0)
        ev = _shot_events(work_dir, li, s)
        t0 = _peak_start(ev, n_vis / FPS, TEASE_S)
        f0, nt = int(round(t0 * FPS)), int(round(TEASE_S * FPS))
        for fi, arr in enumerate(_shot_frames(work_dir / f"shot{li}", n_vis)):
            if fi >= min(n_vis, f0 + nt):
                break
            if fi < f0:
                continue
            img = Image.fromarray(np.array(arr))
            overlays(img, s, li, fi / FPS)
            _pill(img, "Wait for this one", 500 if s.get("sub") else 440, 52, hooks.pop_scale((fi - f0) / FPS))
            frame = np.asarray(img)
            if first is None:
                first = frame.copy()
            vw.write(frame)
        t_shot = vw.frames / FPS
        for e in ev:
            if t0 <= e["t"] < t0 + t_shot:
                events.append(dict(e, t=e["t"] - t0))
        events.append({"t": t_shot, "kind": "whoosh", "intensity": .55})
        cover_s = min(t_shot * 0.6, 0.6)
    else:
        events.extend(hooks.hook_events(0.0))
    kick = None if teaser else hooks.kicker(name, P, seed)
    for i, s in enumerate(shots):
        n_vis = s["frames"] - s.get("skip", 0)
        last = i == n_shots - 1
        for fi, arr in enumerate(_shot_frames(work_dir / f"shot{i}", n_vis)):
            if fi >= n_vis:
                break
            img = Image.fromarray(np.array(arr))
            overlays(img, s, i, fi / FPS)
            t_all = t_shot + fi / FPS
            if kick and t_all < hooks.HOOK_S and not hasattr(mod, "hud"):
                _pill(img, kick, 440 if not s.get("sub") else 500, 52, hooks.pop_scale(t_all - 0.06))
            frame = np.asarray(img)
            if first is None:
                first = frame.copy()
            if last and fi >= n_vis - loop_f:
                a = (fi - (n_vis - loop_f) + 1) / loop_f
                a = a * a * (3 - 2 * a)
                frame = (frame.astype(np.float32) * (1 - a) + first.astype(np.float32) * a + 0.5).astype(np.uint8)
            vw.write(frame)
        for e in _shot_events(work_dir, i, s):
            events.append(dict(e, t=e["t"] + t_shot))
        if i > 0:
            events.append({"t": t_shot, "kind": "whoosh", "intensity": .25})
        t_shot += n_vis / FPS
    vw.close()
    duration = vw.frames / FPS
    track = audio.render_events(events, duration, seed=seed, max_per_window=5, reverb_mix=0.14,
                                bed={"root": 110.0, "scale": "pentatonic", "level": 0.025})
    wav = out_dir / "audio.wav"
    n_fade = min(len(track), int(hooks.LOOP_S * audio.SR))       # audio follows the loop fade
    if n_fade > 1:
        track[-n_fade:] *= np.linspace(1, 0.25, n_fade, dtype=np.float32)[:, None]
    audio.write_wav(wav, track)
    final = out_dir / "video.mp4"
    video.mux(silent, wav, final)
    video.thumbnail(final, out_dir / "thumb.jpg", duration * 0.75)
    silent.unlink(missing_ok=True)
    wav.unlink(missing_ok=True)
    logs = [json.load(open(p)) for p in glob.glob(str(work_dir / "shot*" / "log_*.json"))]
    facts = load(name).facts(P)
    facts.update(duration=round(duration, 2), events=len(events),
                 render_seconds=round(sum(l.get("render_s", 0) for l in logs), 1),
                 per_frame_s=round(np.mean([l.get("per_frame_s", 0) for l in logs]), 2) if logs else None)
    if cover_s is not None:
        facts["cover_s"] = round(cover_s, 2)
    facts["teaser"] = bool(teaser)
    meta = {"template": name, "kind": "3d", "params": P, "seed": seed, "facts": facts}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
    return meta


def is_direct(name):
    return bool(getattr(load(name), "DIRECT", False))


def _blender(blender, args, log_path):
    r = subprocess.run([blender] + args, capture_output=True, text=True)
    tail = (r.stdout[-4000:] + "\n" + r.stderr[-3000:])
    Path(log_path).write_text(tail)
    if r.returncode != 0 or "SHOT_DONE" not in r.stdout:
        raise RuntimeError(f"blender failed ({log_path}):\n{tail}")


RUN = str(Path(__file__).resolve().parent / "run_shot.py")


def sim_shot(name, P, shot, work_dir, blender="blender", quality="final"):
    """Simulate + bake one shot once -> work/shot{i}/shot.blend (+ disk caches, events)."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    pfile = work_dir / "params.json"
    pfile.write_text(json.dumps(P))
    out = work_dir / f"shot{shot}"
    _blender(blender, ["-b", "--factory-startup", "-noaudio", "-P", RUN, "--", "--mode", "sim", "--template", name,
                       "--params", str(pfile), "--shot", str(shot), "--out", str(out), "--quality", quality],
             work_dir / f"sim{shot}.log")


def render_chunk(name, P, j, work_dir, blender="blender", quality="final"):
    """Render one chunk: from the baked shot.blend (physics) or directly (procedural)."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    out = work_dir / f"shot{j['shot']}"
    rng = f"{j['f0']}-{j['f1']}"
    if is_direct(name):
        pfile = work_dir / "params.json"
        pfile.write_text(json.dumps(P))
        args = ["-b", "--factory-startup", "-noaudio", "-P", RUN, "--", "--mode", "direct", "--template", name,
                "--params", str(pfile), "--shot", str(j["shot"]), "--range", rng, "--out", str(out), "--quality", quality]
    else:
        args = ["-b", str(out / "shot.blend"), "-noaudio", "-P", RUN, "--", "--mode", "render", "--range", rng,
                "--out", str(out)]
    _blender(blender, args, work_dir / f"render{j['shot']}_{j['f0']:04d}.log")
    return encode_chunk(work_dir, j)


def run_local(name, P, work_dir, blender="blender", quality="final", only_jobs=None, chunk=45):
    """Everything on this machine: simulate each shot once, then render its chunks."""
    js = jobs(name, P, chunk=chunk)
    shots = sorted({j["shot"] for j in js})
    if not is_direct(name):
        for sh in shots:
            sim_shot(name, P, sh, work_dir, blender, quality)
    for k, j in enumerate(js):
        if only_jobs is None or k in only_jobs:
            render_chunk(name, P, j, work_dir, blender, quality)
    return js
