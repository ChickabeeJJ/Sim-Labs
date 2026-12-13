"""Retention helpers shared by the 2D and 3D pipelines.

Short-form ranking is driven by "viewed vs swiped away" (the first ~2 s) and by how much of
the video people watch, including rewatches. Every video therefore gets:

* a hook: motion and sound from the very first frame (the title line states the premise),
* a payoff: the moment the story resolves gets a clean caption and a resolving chord, and the
  dead air after it is kept short,
* a loop: the last ~0.45 s cross-fades into the first frame, so the replay is seamless.

On-screen text stays editorial (no stickers, prompts or confetti) so the channel reads as
polished rather than cartoony.
"""
from __future__ import annotations

LOOP_S = 0.45          # cross-fade from the last frames into the first frame


def family(template):
    from simlab.pipeline.titles import META
    return META.get(template, ("", [], "guess"))[2]


def payoff_events(t, root=220.0):
    """A resolving major chord + whoosh: the audible 'you made it' moment."""
    ev = [{"t": t, "kind": "whoosh", "intensity": .5}]
    for k, r in enumerate((1.0, 1.25, 1.5, 2.0)):
        ev.append({"t": t + 0.06 * k, "kind": "note", "timbre": "bell", "pitch": root * 2 * r,
                   "intensity": .55, "pan": (-.4, .4, -.15, .15)[k]})
    return ev


def hook_events(t=0.0):
    """Instant sound on frame 1 (TikTok plays with sound on; silence reads as a dead video)."""
    return [{"t": t + 0.02, "kind": "whoosh", "intensity": .4}]
