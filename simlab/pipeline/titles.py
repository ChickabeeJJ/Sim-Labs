"""Titles + captions. Tries a free LLM (GitHub Models, authenticated with the
workflow's own GITHUB_TOKEN); falls back to a large offline phrase bank so the
robot never depends on anything external to name a video."""
from __future__ import annotations

import json
import os
import random
import re
import urllib.request

BASE_TAGS = ["#physics", "#simulation", "#satisfying", "#oddlysatisfying"]
TAGS = {
    "escape_rings": ["#ballescape", "#bouncingball"], "multiply_race": ["#math", "#exponential"],
    "grow_ball": ["#bouncingball", "#asmr"], "ellipse_foci": ["#math", "#geometry", "#optics"],
    "chaos_balls": ["#chaostheory", "#butterflyeffect"], "pendulum_wave": ["#pendulum", "#science"],
    "galton_board": ["#probability", "#math", "#statistics"], "double_pendulum": ["#chaostheory", "#doublependulum"],
    "cuts": ["#3danimation", "#3d", "#rigidbody"], "orbit_string": ["#math", "#cardioid"],
    "paint_ball": ["#bouncingball", "#asmr"], "harmonograph": ["#pendulum", "#art", "#math"], "softness": ["#3danimation", "#3d", "#softbody"],
    "dragon": ["#fractal", "#math", "#3danimation"], "domino": ["#domino", "#3danimation", "#3d"],
    "marbles": ["#marbles", "#3danimation", "#3d"], "cloth_res": ["#clothsim", "#3danimation", "#3d"],
    "squeeze": ["#softbody", "#3danimation", "#3d"], "press": ["#hydraulicpress", "#softbody", "#3danimation"],
}


def _n(x):
    return f"{x:,}" if isinstance(x, int) else str(x)


def offline(template, f, rng):
    T = []
    if template == "escape_rings":
        L = f.get("layers", 20)
        if f.get("balls", 1) > 1:
            T += [f"{f['balls']} balls race through {L} spinning rings", f"Which ball breaks the most rings?",
                  f"{f['balls']} balls, {L} rings, one winner", f"Race to escape {L} layers"]
        else:
            T += [f"Can the ball escape {L} layers?", f"1 ball vs {L} spinning rings", f"Will it break all {L} rings?",
                  f"This ball needs to escape {L} layers", f"Escape {L} rings or stay trapped forever?",
                  f"The ball that wouldn't stay trapped", f"{L} layers of spinning rings vs 1 tiny ball"]
    elif template == "multiply_race":
        a = f"{f['left_start']} ball{'s' if f['left_start'] != 1 else ''} {f['left_rule']}"
        b = f"{f['right_start']} ball{'s' if f['right_start'] != 1 else ''} {f['right_rule']}"
        T += [f"{a} vs {b} every layer", f"{a.capitalize()} vs {b}: who breaks out first?",
              f"Which grows faster: {f['left_rule']} or {f['right_rule']}?",
              f"{f['layers']} walls, same strength: {f['left_rule']} vs {f['right_rule']}",
              f"Every hit counts: {a} vs {b}"]
    elif template == "grow_ball":
        if f.get("mode") == "shrink":
            T += ["Every bounce, the circle gets smaller", "The circle shrinks every time it's hit",
                  f"{f['bounces']} bounces until there's no room left", "Shrinking circle vs bouncing ball"]
        else:
            T += ["Every bounce, the ball gets bigger", f"It took {f['bounces']} bounces to fill the circle",
                  "This ball grows every time it bounces", "Watch it grow until it fills the circle"]
    elif template == "ellipse_foci":
        T += ["Every particle meets at the same point", "Why ellipses are magic", "The secret of an ellipse",
              "Fire light from one focus of an ellipse...", f"{_n(f.get('particles', 3000))} particles, one perfect focus",
              "The ellipse trick nobody taught you"]
        if f.get("mode") in ("center", "offset"):
            T = ["What happens if you miss the focus?", "Light inside an ellipse, but off-centre",
                 f"{_n(f.get('particles', 3000))} particles bouncing inside an ellipse", "Ellipse chaos from one point"]
    elif template == "chaos_balls":
        T += [f"{_n(f['balls'])} balls start almost in the same place", "The butterfly effect, visualised",
              f"{_n(f['balls'])} balls, a tiny difference, total chaos", "Order to chaos in seconds",
              "They all start together... watch what happens"]
    elif template == "pendulum_wave":
        T += [f"{f['pendulums']} pendulums, one hypnotic pattern", "The pendulum wave", "Pendulums that dance in sync",
              f"Watch {f['pendulums']} pendulums fall in and out of sync", "Perfectly tuned pendulums"]
    elif template == "galton_board":
        T += [f"{_n(f['balls'])} random bounces make a perfect curve", "Randomness creates a bell curve",
              "The Galton board never lies", "Why random isn't messy", f"{_n(f['balls'])} balls vs {f['rows']} rows of pegs"]
    elif template == "double_pendulum":
        T += [f"{_n(f['pendulums'])} double pendulums that start almost identical", "Chaos theory in one video",
              "A tiny difference becomes total chaos", "Double pendulums: order to chaos"]
    elif template == "cuts":
        c = f["cuts"]
        T += [f"1 cut vs {c[-1]} cuts", f"1 cut vs {c[-1]} cuts: {_n(f['max_pieces'])} pieces",
              "Wire-cutting a cube, then dropping it", f"{c[-1]} wire cuts, then it drops",
              f"What {c[-1]} cuts do to a cube", f"Cutting a cube into {_n(f['max_pieces'])} pieces",
              f"From 8 pieces to {_n(f['max_pieces'])}"]
    elif template == "softness":
        T += ["0% softness vs 100% softness", "How soft is too soft?", f"Softness from 0% to 100%",
              "Same shape, different softness", "Rigid vs jelly vs squishy"]
    elif template == "dragon":
        T += [f"Folding a line {f['iterations']} times", f"The dragon curve unfolds {f['iterations']} times",
              f"{_n(f['segments'])} segments from one simple rule", "Fold a strip of paper in half, again and again",
              "This fractal comes from paper folding"]
        if f.get("angle", 90) != 90:
            T = [f"What if you fold at {int(f['angle'])}°?", f"Folding a line {f['iterations']} times at {int(f['angle'])}°",
                 f"A paper-folding fractal at {int(f['angle'])}°"]
    elif template == "domino":
        T += [f"{_n(f['dominoes'])} dominoes in a {f['arms']}-arm spiral", "The most satisfying domino spiral",
              f"{f['arms']} spirals, {_n(f['dominoes'])} dominoes, one push", "Domino spiral chain reaction"]
    elif template == "marbles":
        c = f["counts"]
        T += [f"{_n(c[0])} vs {_n(c[-1])} marbles", f"Filling a glass jar with {_n(c[-1])} marbles",
              f"{_n(c[0])} marble vs {_n(c[-1])} marbles" if c[0] == 1 else f"{_n(c[0])} marbles vs {_n(c[-1])} marbles",
              "How many marbles fit in a jar?"]
    elif template == "cloth_res":
        v = f.get("faces", [1, 10000])
        T += [f"1 face vs {_n(v[-1])} faces", "Low poly vs high poly cloth", f"Cloth from 1 face to {_n(v[-1])} faces",
              "Why cloth needs more faces", f"How many faces does cloth need?"]
    elif template == "squeeze":
        where = "the ring" if f.get("obstacle") == "ring" else "the hole"
        T += ["0% vs 100% soft", f"Can a {f.get('material', 'gold')} capsule squeeze through {where}?",
              f"How soft does it need to be to fit through {where}?", "Rigid vs soft: will it fit?",
              f"{f['levels'][0]}% vs {f['levels'][-1]}% softness"]
    elif template == "press":
        T += ["Hydraulic press vs 0% to 100% softness", "What the press does at every softness",
              "0% vs 100% soft under a hydraulic press", "Soft body vs hydraulic press"]
    elif template == "orbit_string":
        T += [f"Connect {f['points']} points with one rule", "Multiplication tables make this?",
              "Times tables on a circle", f"From x{int(f['from'])} to x{int(f['to'])}: hidden shapes in multiplication"]
    elif template == "paint_ball":
        m = f.get("mode", "grow")
        T += ["Can it paint the whole circle?", f"{f['bounces']} bounces to paint everything",
              {"grow": "It grows every hit until the circle is painted", "split": "One ball duplicates every hit... watch",
               "speed": "Every hit makes it faster: can it paint it all?"}[m],
              {"grow": "Ball grows every bounce", "split": "1 ball becomes 64", "speed": "Faster every bounce"}[m]]
    elif template == "harmonograph":
        T += [f"Two pendulums drawing at a {f['ratio']} ratio", "A pendulum drew this", "Harmonograph art from pure physics",
              "What two swinging pendulums can draw"]
    if template == "pendulum_wave3d":
        T += [f"{f['stages'][0]}, one hypnotic pattern", "The 3D pendulum wave", "Chrome pendulums falling in and out of sync"]
    if not T and f.get("stages"):
        st = f["stages"]
        topic = f.get("topic", "physics")
        T += [f"{st[0]} vs {st[-1]}", f"{topic.capitalize()}: {st[0]} to {st[-1]}", f"{st[0]} vs {st[-1]}... wait for it",
              f"What changes from {st[0]} to {st[-1]}?", f"{len(st)} levels of {topic}"]
    if not T:
        T = ["Satisfying physics simulation"]
    return rng.choice(T)


def _caption(template, title, rng):
    lines = {
        "2d": ["Every bounce is real physics.", "Simulated frame by frame.", "Sound on.", "Watch till the end.",
               "Which part was most satisfying?", "Rendered with real physics."],
        "3d": ["Real rigid-body physics, simulated frame by frame.", "Sound on for the impacts.", "Which one is the most satisfying?",
               "Simulated and rendered frame by frame.", "Comment what we should cut next."],
    }
    from simlab.three_d.assemble import TEMPLATES_3D
    k = "3d" if template in TEMPLATES_3D else "2d"
    return f"{title}. {rng.choice(lines[k])}"


def _llm(template, facts, recent, model):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_MODELS_TOKEN")
    if not tok:
        return None
    sys_p = ("You write titles for short, minimalist physics-simulation videos (YouTube Shorts / TikTok). "
             "Rules: max 70 characters; curiosity hook; no clickbait lies: only use the facts given; "
             "at most one emoji, usually none; no hashtags in the title; avoid repeating any recent title. "
             "Return JSON: {\"title\": str, \"caption\": str (one short sentence)}.")
    user = json.dumps({"format": template, "facts": facts, "recent_titles": recent[-25:]})
    body = json.dumps({"model": model, "temperature": 0.95, "max_tokens": 120,
                       "response_format": {"type": "json_object"},
                       "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]}).encode()
    try:
        out, err = None, None
        for url, mdl in (("https://models.github.ai/inference/chat/completions", model),
                         ("https://models.inference.ai.azure.com/chat/completions", model.split("/")[-1])):
            payload = json.loads(body)
            payload["model"] = mdl
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                                                  "Accept": "application/vnd.github+json",
                                                  "X-GitHub-Api-Version": "2022-11-28"})
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    raw = r.read().decode()
                out = json.loads(raw)
                if "choices" in out:
                    break
                err = f"unexpected: {raw[:160]!r}"
            except Exception as e:
                err = repr(e)[:200]
                out = None
        if not out or "choices" not in out:
            raise ValueError(err)
        content = out["choices"][0]["message"]["content"] or ""
        m = re.search(r"\{.*\}", content, re.S)
        if not m:
            raise ValueError(f"no JSON in reply: {content[:120]!r}")
        js = json.loads(m.group(0))
        t = re.sub(r"\s+", " ", str(js.get("title", ""))).strip().strip('"')
        c = re.sub(r"\s+", " ", str(js.get("caption", ""))).strip()
        if 8 <= len(t) <= 90 and "#" not in t and t.lower() not in {x.lower() for x in recent}:
            return {"title": t, "caption": c[:200]}
    except Exception as e:  # rate limit, outage: fall back silently
        print("title LLM unavailable:", repr(e)[:200])
    return None


def make(template, facts, recent, seed, model="openai/gpt-4.1-mini"):
    rng = random.Random(seed)
    res = _llm(template, facts, recent, model)
    source = "llm"
    if res is None:
        source = "offline"
        for _ in range(12):
            t = offline(template, facts, rng)
            if t.lower() not in {x.lower() for x in recent[-40:]}:
                break
        res = {"title": t, "caption": _caption(template, t.rstrip("?.!"), rng)}
    tags = BASE_TAGS + TAGS.get(template, [])
    rng.shuffle(tags)
    tags = tags[:5]
    yt_desc = f"{res['caption']}\n\n{' '.join(tags + ['#shorts'])}"
    tt_caption = f"{res['title']} {' '.join(tags)}"
    return {"title": res["title"], "caption": res["caption"], "youtube_description": yt_desc,
            "tiktok_caption": tt_caption[:2200], "source": source}
