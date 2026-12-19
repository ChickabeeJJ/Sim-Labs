"""Driver shared by all 2D templates.

A template module defines:
    NAME: str
    def sample_params(rng) -> dict          # random variation of the format
    class Sim(params, rng):
        fps, max_seconds, hold_seconds
        step(dt)                            # advance physics (substep inside)
        draw(canvas, t)                     # draw current state
        done -> bool                        # finished (outro hold follows)
        events: list[dict]                  # audio events (time in seconds)
        bed: dict | None                    # optional drone bed
        facts() -> dict                     # numbers for titles/captions
"""
from __future__ import annotations

import importlib
import json
import time
from pathlib import Path

import numpy as np

from simlab.common import audio, video
from simlab.two_d.canvas import Canvas

TEMPLATES_2D = [
    "escape_rings", "multiply_race", "grow_ball", "ellipse_foci",
    "chaos_balls", "pendulum_wave", "galton_board", "double_pendulum", "orbit_string", "paint_ball", "harmonograph", "shape_fill",
    "merge_drop", "gate_multiplier", "plinko_chain", "color_war", "pixel_reveal", "marble_music", "brick_breaker", "coin_vortex",
    "last_ball", "three_body",
    "last_ball", "three_body",
]


def load(name):
    return importlib.import_module(f"simlab.two_d.templates.{name}")


def preflight(name, params, seed):
    """Physics-only dry run (no drawing, ~1 s). Returns (ok, facts)."""
    mod = load(name)
    rng = np.random.default_rng(seed)
    sim = mod.Sim(params, rng)
    dt, t = 1.0 / getattr(sim, "fps", 60), 0.0
    while t < sim.max_seconds and not sim.done:
        sim.t = t
        sim.step(dt)
        t += dt
    ok = sim.quality() if hasattr(sim, "quality") else True
    ok = ok and len(sim.events) > 3
    return ok, {**sim.facts(), "sim_seconds": round(t, 1), "finished": bool(sim.done)}


def pick(name, seed, attempts=8):
    """Sample params until the dry run passes quality checks."""
    mod = load(name)
    for k in range(attempts):
        s = seed + k * 1_000_003
        params = mod.sample_params(np.random.default_rng(s))
        ok, facts = preflight(name, params, s)
        if ok:
            return params, s, facts
    return params, s, facts


def render(name, params, out_dir, seed, preview_seconds=None):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mod = load(name)
    rng = np.random.default_rng(seed)
    sim = mod.Sim(params, rng)
    fps = getattr(sim, "fps", 60)
    canvas = Canvas(bg=params.get("bg", "#07080c"))
    if getattr(sim, "use_trails", False):
        canvas.enable_trails()
    silent = out_dir / "silent.mp4"
    vw = video.VideoWriter(silent, canvas.w, canvas.h, fps)
    max_s = preview_seconds or sim.max_seconds
    dt = 1.0 / fps
    t = 0.0
    hold_left = None
    t0 = time.time()
    while True:
        sim.t = t
        sim.step(dt)
        canvas.clear()
        canvas.fade_trails(getattr(sim, "trail_keep", 0.9))
        sim.draw(canvas, t)
        vw.write(canvas.finish(glow_sigma=getattr(sim, "glow_sigma", 10), glow_gain=getattr(sim, "glow_gain", 1.0)))
        t += dt
        if hold_left is None and (sim.done or t >= max_s):
            hold_left = getattr(sim, "hold_seconds", 1.5) if sim.done else 0.0
        if hold_left is not None:
            hold_left -= dt
            if hold_left <= 0:
                break
    vw.close()
    duration = vw.frames / fps
    wav = out_dir / "audio.wav"
    track = audio.render_events(sim.events, duration, seed=seed, bed=getattr(sim, "bed", None),
                                max_per_window=getattr(sim, "voices", 4))
    audio.write_wav(wav, track)
    final = out_dir / "video.mp4"
    video.mux(silent, wav, final)
    thumb = out_dir / "thumb.jpg"
    video.thumbnail(final, thumb, min(duration * 0.7, duration - 0.1))
    silent.unlink(missing_ok=True)
    wav.unlink(missing_ok=True)
    facts = sim.facts()
    facts.update(duration=round(duration, 2), render_seconds=round(time.time() - t0, 1), events=len(sim.events))
    meta = {"template": name, "kind": "2d", "params": params, "seed": seed, "facts": facts}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
    return meta
