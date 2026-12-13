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

from simlab.common import audio, hooks, video
from simlab.two_d.arena import Fragments
from simlab.two_d.canvas import Canvas, _text_mask, hsv

TEMPLATES_2D = [
    "escape_rings", "multiply_race", "grow_ball", "ellipse_foci",
    "chaos_balls", "pendulum_wave", "galton_board", "double_pendulum", "orbit_string", "paint_ball", "harmonograph",
    "escape_spawn", "colour_war", "polygon_sides",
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


def _pill(c, text, y, size, scale, fg, bg, alpha=1.0):
    """Rounded label (pop-in scaled) centred at (540, y)."""
    fit = _text_mask(text, size, True).shape[1]
    if fit > 880:                                   # long text: shrink so the pill fits the frame
        size = size * 880 / fit
    s = int(round(size * scale))
    if s < 6 or alpha <= 0.01:
        return
    m = _text_mask(text, s, True)
    hh = m.shape[0] / 2 + s * 0.34
    hw = min(530.0, m.shape[1] / 2 + s * 0.62)
    c.rect(540, y, hw, hh, bg, alpha=0.92 * alpha, radius=hh)
    c.text(text, 540, y, s, color=fg, alpha=alpha)


class Retention:
    """Hook (kicker line + instant sound), payoff (banner, flash, confetti, chord) and loop."""

    def __init__(self, name, params, sim, seed):
        self.sim = sim
        self.kick = hooks.kicker(name, params, seed)
        self.y = getattr(sim, "hook_y", 440)
        self.rng = np.random.default_rng(seed + 99)      # never touch the simulation's own RNG
        self.frags = Fragments()
        self.pay = None
        root = (getattr(sim, "bed", None) or {}).get("root", 110.0) * 2
        self.root = float(np.clip(root, 160, 330))
        sim.events.extend(hooks.hook_events(0.0))

    def update(self, t, dt):
        po = self.sim.payoff() if hasattr(self.sim, "payoff") else None
        if po and self.pay is None:
            self.pay = (str(po[0]), float(po[1]))
            self.sim.events.extend(hooks.payoff_events(self.pay[1], self.root))
            for k in range(7):
                self.frags.burst_point(540 + self.rng.uniform(-260, 260), self.y, hsv(k / 7 + self.rng.random() * .1, .75),
                                       self.rng, n=34, speed=900)
        self.frags.step(dt, g=1400)

    def draw(self, c, t):
        self.frags.draw(c, size=3.0)
        if self.pay is not None:
            d = t - self.pay[1]
            hold = getattr(self.sim, "payoff_hold", None)        # None: banner stays to the end
            if d >= 0 and (hold is None or d < hold + 0.3):
                if d < 0.18:
                    c.img += np.float32(0.14 * (1 - d / 0.18))            # short impact flash
                fade = 1.0 if hold is None else float(np.clip((hold + 0.3 - d) / 0.3, 0, 1))
                _pill(c, self.pay[0], self.y, 80, hooks.pop_scale(d, 0.28), (.05, .05, .07), (1.0, .82, .26), fade)
                return
        if t < hooks.HOOK_S:
            d = t - 0.06
            fade = float(np.clip((hooks.HOOK_S - t) / 0.3, 0, 1))
            _pill(c, self.kick, self.y, 50, hooks.pop_scale(d), (.05, .05, .07), (1, 1, 1), fade)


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
    ret = Retention(name, params, sim, seed)
    silent = out_dir / "silent.mp4"
    vw = video.VideoWriter(silent, canvas.w, canvas.h, fps)
    max_s = preview_seconds or sim.max_seconds
    dt = 1.0 / fps
    t = 0.0
    hold_left = None
    first = None
    t0 = time.time()
    while True:
        sim.t = t
        sim.step(dt)
        ret.update(t, dt)
        canvas.clear()
        canvas.fade_trails(getattr(sim, "trail_keep", 0.9))
        sim.draw(canvas, t)
        ret.draw(canvas, t)
        frame = canvas.finish(glow_sigma=getattr(sim, "glow_sigma", 10), glow_gain=getattr(sim, "glow_gain", 1.0))
        if first is None:
            first = frame.copy()
        if hold_left is not None:
            # seamless loop: the last LOOP_S seconds cross-fade into the very first frame
            a = float(np.clip(1 - (hold_left - dt) / hooks.LOOP_S, 0, 1))
            if a > 0:
                a = a * a * (3 - 2 * a)
                frame = (frame.astype(np.float32) * (1 - a) + first.astype(np.float32) * a + 0.5).astype(np.uint8)
        vw.write(frame)
        t += dt
        if hold_left is None and (sim.done or t >= max_s):
            hold_left = max(getattr(sim, "hold_seconds", 1.5) if sim.done else 0.0, hooks.LOOP_S)
        if hold_left is not None:
            hold_left -= dt
            if hold_left <= 1e-6:
                break
    vw.close()
    duration = vw.frames / fps
    wav = out_dir / "audio.wav"
    track = audio.render_events(sim.events, duration, seed=seed, bed=getattr(sim, "bed", None),
                                max_per_window=getattr(sim, "voices", 4))
    n_fade = min(len(track), int(hooks.LOOP_S * audio.SR))       # audio follows the loop fade
    if n_fade > 1:
        track[-n_fade:] *= np.linspace(1, 0.25, n_fade, dtype=np.float32)[:, None]
    audio.write_wav(wav, track)
    final = out_dir / "video.mp4"
    video.mux(silent, wav, final)
    thumb = out_dir / "thumb.jpg"
    video.thumbnail(final, thumb, min(duration * 0.7, duration - 0.1))
    silent.unlink(missing_ok=True)
    wav.unlink(missing_ok=True)
    facts = sim.facts()
    facts.update(duration=round(duration, 2), render_seconds=round(time.time() - t0, 1), events=len(sim.events))
    if ret.pay is not None:
        facts["payoff"] = ret.pay[0]
    meta = {"template": name, "kind": "2d", "params": params, "seed": seed, "facts": facts}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
    return meta
