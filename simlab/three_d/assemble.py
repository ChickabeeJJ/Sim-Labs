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

from simlab.common import audio, video

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "Inter-Bold.otf"
TEMPLATES_3D = ["cuts", "softness", "dragon", "domino", "marbles", "cloth_res", "squeeze", "press",
                "gravity_planets", "bounce_stairs", "friction_ramp", "bowling", "ball_pit", "wrecking_ball", "plinko3d", "tower_hit", "panels", "liquid_types", "liquid_pour", "liquid_sieve", "dam_break", "vortex_bowl", "wind_flag", "balloon", "trampoline", "hourglass", "drop_height", "chain", "cradle", "pendulum_wave3d", "turntable", "catapult", "stairs_cascade", "shape_race", "ski_jump", "perfect_fit", "glass_drop",
                "merge_3d", "gear_chain", "domino_grow", "marble_xylophone", "helix_run", "bubble_wrap", "marble_fill",
                "multiply_shape", "coil_posts", "oval_notes", "step_climber", "soft_pipe",
                "zoom_marble", "zoom_steps", "zoom_rings",
                "pokemon_press", "weight_drop", "shape_sorter", "crusher_mill"]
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
    elif isinstance(P.get("bg"), str) and P["bg"].startswith("#"):
        h = P["bg"].lstrip("#")
    elif hasattr(mod, "BGS"):
        h = mod.BGS[P.get("bg", 0)].lstrip("#")
    else:
        h = getattr(mod, "PALETTES", [{"bg": "#202020"}])[P.get("palette", 0)]["bg"].lstrip("#")
    lum = sum(int(h[i: i + 2], 16) * w for i, w in zip((0, 2, 4), (0.2126, 0.7152, 0.0722))) / 255
    return lum < 0.5


def _draw_text(img, text, y, size, dark_bg):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(str(FONT), size)
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    x = (img.width - (r - l)) / 2 - l
    fill = (245, 245, 248) if dark_bg else (24, 24, 28)
    shadow = (0, 0, 0, 110) if dark_bg else (255, 255, 255, 140)
    d.text((x + 2, y - (b - t) / 2 + 3), text, font=f, fill=shadow[:3])
    d.text((x, y - (b - t) / 2), text, font=f, fill=fill)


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
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        while True:
            buf = p.stdout.read(1080 * 1920 * 3)
            if len(buf) < 1080 * 1920 * 3:
                break
            count += 1
            yield np.frombuffer(buf, np.uint8).reshape(1920, 1080, 3)
        p.wait()
    if count < n:
        raise RuntimeError(f"{d}: only {count}/{n} frames available")


def assemble(name, P, work_dir, out_dir, seed=0):
    work_dir, out_dir = Path(work_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    shots = load(name).plan(P)
    dark = _bg_is_dark(P, name)
    silent = out_dir / "silent.mp4"
    vw = video.VideoWriter(silent, 1080, 1920, FPS, crf=17)
    events = []
    t_shot = 0.0
    mod = load(name)
    overlay_fn = getattr(mod, "overlay", None)
    for i, s in enumerate(shots):
        n_vis = s["frames"] - s.get("skip", 0)
        # a seamless loop renders one period and plays it `repeat` times
        rep = max(1, int(s.get("repeat", 1)))
        for r in range(rep):
            for fi, arr in enumerate(_shot_frames(work_dir / f"shot{i}", n_vis)):
                if fi >= n_vis:
                    break
                img = Image.fromarray(np.array(arr))
                t_in = (r * n_vis + fi) / FPS
                if overlay_fn is not None:
                    img = overlay_fn(img, P, s, t_in) or img
                for text, y, size in hud_for(name, P, s, t_in):
                    _draw_text(img, text, y, size, s.get("dark") if s.get("dark") is not None else dark)
                vw.write(np.asarray(img))
        for r in range(rep):
            for ef in sorted(glob.glob(str(work_dir / f"shot{i}" / "events_*.json"))):
                for e in json.load(open(ef)):
                    e = dict(e)
                    e["t"] = e["t"] - s.get("skip", 0) / FPS
                    if e["t"] < 0:
                        continue
                    e["t"] += t_shot + r * n_vis / FPS
                    events.append(e)
        if i > 0:
            events.append({"t": t_shot, "kind": "whoosh", "intensity": .25})
        t_shot += rep * n_vis / FPS
    vw.close()
    duration = vw.frames / FPS
    track = audio.render_events(events, duration, seed=seed, max_per_window=5, reverb_mix=0.14,
                                bed={"root": 110.0, "scale": "pentatonic", "level": 0.025})
    wav = out_dir / "audio.wav"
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
