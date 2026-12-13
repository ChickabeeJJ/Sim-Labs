"""Retention helpers shared by the 2D and 3D pipelines.

Short-form ranking is driven by "viewed vs swiped away" (the first ~2 s) and by how much of
the video people watch, including rewatches. Every video therefore gets:

* a hook: motion and sound from the very first frame plus a kicker line that gives the viewer
  a reason to stay (pick a side / guess the ending / wait for the last level),
* a payoff: the moment the story resolves is marked with a pop-in banner, a flash and a
  resolving chord, and the dead air after it is kept short,
* a loop: the last ~0.45 s cross-fades into the first frame, so the replay is seamless.

Kicker lines only promise things that are true of every video of that format.
"""
from __future__ import annotations

import random

LOOP_S = 0.45          # cross-fade from the last frames into the first frame
HOOK_S = 2.8           # how long the kicker line stays up

# CTA family of each template (same families as titles.META)
KICKERS = {
    "race": ["Pick a side now", "Pick the winner now", "Who wins? Pick now", "Lock in your pick"],
    "guess": ["Guess the ending now", "Wait for the end...", "Predict the ending", "Guess before it ends"],
    "loop": ["Wait for it...", "Watch it line up", "Keep watching..."],
    "level": ["Wait for the last one", "Each level gets crazier", "Wait for the final level"],
    "cut": ["Wait for the last cut", "Each cut gets crazier"],
}


def family(template):
    from simlab.pipeline.titles import META
    return META.get(template, ("", [], "guess"))[2]


SPECIFIC = {
    "colour_war": ["Pick a colour now", "Pick your colour now", "Which colour? Pick now"],
    "escape_rings_multi": ["Pick a ball now", "Pick your ball now", "Lock in your ball"],
}


def kicker(template, params, seed):
    fam = family(template)
    key = template
    if template == "escape_rings" and int(params.get("n_balls", 1)) > 1:
        key = "escape_rings_multi"
    lines = SPECIFIC.get(key) or KICKERS.get(fam, KICKERS["guess"])
    return random.Random(seed * 7919 + 13).choice(lines)


def pop_scale(dt, dur=0.25):
    """Scale for a pop-in animation dt seconds after it starts: ease-out-back, 0 -> ~1.1 -> 1."""
    if dt <= 0:
        return 0.0
    x = min(1.0, dt / dur) - 1.0
    c1 = 1.70158
    return 1 + (c1 + 1) * x ** 3 + c1 * x ** 2


def payoff_events(t, root=220.0):
    """A resolving major chord + whoosh: the audible 'you made it' moment."""
    ev = [{"t": t, "kind": "whoosh", "intensity": .75}]
    for k, r in enumerate((1.0, 1.25, 1.5, 2.0)):
        ev.append({"t": t + 0.06 * k, "kind": "note", "timbre": "bell", "pitch": root * 2 * r,
                   "intensity": .75, "pan": (-.4, .4, -.15, .15)[k]})
    return ev


def hook_events(t=0.0):
    """Instant sound on frame 1 (TikTok plays with sound on; silence reads as a dead video)."""
    return [{"t": t + 0.02, "kind": "whoosh", "intensity": .45}, {"t": t + 0.15, "kind": "pop", "intensity": .35}]
