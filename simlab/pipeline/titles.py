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
    elif template == "shape_fill":
        e, lab = f.get("emoji", ""), f.get("label", "shape")
        T += [f"1 bounce = 2 balls: can they fill the {e}?", f"Multiplying balls inside a {e} (wait for the wave)",
              f"Can bouncing balls fill every corner of the {e}?", f"Filling a {lab} {e} with multiplying balls",
              f"Every bounce makes a new ball. Fill the {e}!"]
    elif template == "perfect_fit":
        n, look = f.get("pieces", 6), f.get("look", "wooden")
        T += [f"{n} {look} pieces drop until the hole is gone", f"Can all {n} pieces fit perfectly?",
              f"{n} {look} pieces, one perfect fit", f"Every piece clicks in until the slot vanishes",
              f"The most satisfying perfect fit ({n} pieces)"]
    elif template == "glass_drop":
        n, fin = f.get("balls", 5), f.get("finale", "gold")
        T += [f"{n} glass balls shatter, then a giant {fin} ball drops", f"Glass balls burst one by one... wait for the {fin} one",
              f"{n} glass balls vs a honeycomb floor", f"Shattering {n} glass balls (wait for the end)"]
    elif template == "merge_drop":
        T += ["Can they make the SUN? \u2600\ufe0f", "Merging planets until the Sun appears", "Moon + Moon = Mars... can they reach the Sun?",
              "Planet merge: watch until the SUN \u2600\ufe0f", f"{f.get('merges', 50)} merges to make the Sun"]
    elif template == "gate_multiplier":
        n = f.get("balls", 2000)
        T += [f"1 ball became {_n(n)}", f"Start with 1 ball... end with {_n(n)}", "x2, x3, x10 GOLD: how many reach the cup?",
              "Multiplier gates turned 1 ball into thousands", "Wait for the GOLD x10 gate"]
    elif template == "plinko_chain":
        n = f.get("balls", 600)
        T += ["Every slot drops MORE balls", f"1 Plinko ball became {_n(n)}", "Plinko chain reaction (wait for the gold)",
              "What happens when every slot drops more balls?"]
    elif template == "color_war":
        e = {"RED": "\U0001F534", "BLUE": "\U0001F535", "GREEN": "\U0001F7E2", "YELLOW": "\U0001F7E1", "PURPLE": "\U0001F7E3",
             "ORANGE": "\U0001F7E0", "PINK": "\U0001FA77", "CYAN": "\U0001FA75"}
        em = "".join(e.get(x, "") for x in f.get("teams", []))
        T += [f"Which color wins? {em}", f"Color war: pick your side {em}", "Biggest territory gets the most balls... who wins?",
              f"4 colors, 1 winner {em}", "Comment your color before it ends"]
    elif template == "pixel_reveal":
        n, e = f.get("balls", 2600), f.get("emoji", "")
        T += [f"{_n(n)} balls make a picture... wait for it", "Wait for the picture to appear",
              f"What will {_n(n)} falling balls draw?", "Every ball lands in exactly the right spot"]
        if e:
            T.append(f"These {_n(n)} balls are hiding a {e}")
    elif template == "marble_music":
        T += ["Every bounce is a note... guess the song \U0001F3B5", "Guess the song from the bounces \U0001F3B5",
              "This ball plays a famous song", "Can you name the song before it ends?"]
    elif template == "brick_breaker":
        hp = f.get("total_hp", 300)
        T += [f"1 ball vs {_n(hp)} HP", "Every block broken = +1 ball", "Can 1 ball clear the whole wall?",
              "Wait for the GOLD block", f"From 1 ball to {f.get('balls', 30)} balls"]
    elif template == "coin_vortex":
        n = f.get("balls", 781)
        T += ["Every wave is bigger... can the funnel swallow them all?", f"{_n(n)} balls vs one spiral funnel",
              "Wait for the GOLD wave", "The most satisfying spiral funnel"]
    elif template == "merge_3d":
        T += ["Rubber + rubber = wood... can they make the CORE?", "Merging materials until the glowing core",
              "Rubber to gold to... wait for the end", "Can they reach the final material?"]
    elif template == "gear_chain":
        r = f.get("rpm_last", 10000)
        T += [f"Each gear is faster: the last one hits {_n(r)} RPM", f"From {f.get('rpm_first', 8):g} RPM to {_n(r)} RPM",
              "How fast does the last gear spin?", "Gear reduction in reverse: watch the last gear"]
    elif template == "domino_grow":
        T += [f"From a {f.get('first', '1 cm')} domino to a {f.get('last', '2 m')} giant", "Each domino is bigger than the last",
              "Domino chain reaction: wait for the GOLD giant", f"{f.get('dominoes', 20)} dominoes, each 1.3x bigger"]
    elif template == "marble_xylophone":
        T += ["This marble plays a famous song \U0001F3B5", "Guess the song from the bars \U0001F3B5", "Every bounce is a note",
              "A marble xylophone tower (guess the song)"]
    elif template == "helix_run":
        T += ["1, 5, 25... then 100 GOLD marbles", "Marbles spiral down a helix (wait for the gold)",
              "The most satisfying marble run", "100 gold marbles down a chrome helix"]
    elif template == "bubble_wrap":
        T += ["Every ball pops a bubble... then the GOLD roller", f"{f.get('bubbles', 280)} bubbles vs raining balls",
              "Bubble wrap ASMR: wait for the roller", "1, 3, 9, 27, 81 balls on bubble wrap"]
    elif template == "zoom_marble":
        T += ["Infinite zoom into a marble fractal", "This zoom never ends (perfect loop)",
              "Falling into marble cubes forever", "Where does the zoom end? It doesn't"]
    elif template == "zoom_steps":
        T += ["Infinite block zoom (perfect loop)", "The next block always fits",
              "Marble, wood, clay, stone... forever", "This block zoom never ends"]
    elif template == "zoom_rings":
        T += ["Infinite ring zoom (perfect loop)", "How many rings can you count?",
              "This tunnel of rings never ends", "An infinite zoom that loops perfectly"]
    elif template == "multiply_shape":
        sh, em = f.get("shape", "heart"), f.get("emoji", "")
        T += [f"1 bounce = 2 balls: how fast can they fill the {em or sh}?", f"Multiplying balls inside a {em or sh}",
              f"Can multiplying balls fill the whole {sh}?", f"1 ball to {_n(f.get('balls', 500))} inside a {sh}"]
    elif template == "coil_posts":
        T += ["Rainbow posts coil into a spiral", "8, then 15, then 30 posts coil inward",
              "Thirty posts coil around a gold one", "A row of posts winds itself up"]
    elif template == "oval_notes":
        T += [f"{f.get('marbles', 8)} marbles circle a rainbow oval, a note per step", "Every step plays a note",
              "One marble, then eight: a marble round", "Marbles hop around a rainbow xylophone"]
    elif template == "step_climber":
        T += [f"{f.get('marbles', 8)} marbles, {f.get('steps', 7)} moving steps", "The marble stair lifter",
              "These steps carry marbles to the top", f"{f.get('marbles', 8)} marbles climb, the last one is gold"]
    elif template == "soft_pipe":
        T += ["0% vs 100% soft sphere x pipe", "Can a soft ball fit through the pipe?",
              "Sphere vs narrow pipe: 0% to 100% soft", "0% soft gets stuck... 100% slips through"]
    elif template == "bounce_stairs":
        T += ["0% vs 100% bounce (wait for the last one)", "0% bounce just rolls... 100% goes wild",
              "Bounciness 0% to 100%, one step at a time", "Every level bouncier than the last (wait for 100%)",
              "0% vs 100% bouncy ball on the stairs"]
    elif template == "marble_fill":
        T += ["1 marble, then 10, then 100... then GOLD", f"Filling a {f.get('shape', 'vase')} with {_n(f.get('marbles', 800))} marbles",
              "Wait for the gold marbles", "How many marbles fit in the glass?"]
    elif template == "last_ball":
        n, w = f.get("balls", 10), f.get("winner")
        T += [f"{n} balls, 1 survivor: comment your color", "Last ball inside wins (pick a color now)",
              f"Only one of these {n} balls stays in", "Which color stays inside till the end?",
              f"{n} colors enter, 1 leaves a winner"]
    elif template == "three_body":
        n = f.get("copies", 100)
        T += [f"{n} three-body problems that start almost identical", "Three stars, one tiny difference",
              f"{n} copies of the same 3 stars... watch them split", "The three-body problem, {0} times".format(n),
              "Same start, 3 stars, total chaos"]
    elif template == "hourglass":
        nk, ts = f.get("necks") or [3, 22], f.get("times") or ["4 min", "1 s"]
        T += [f"Same sand: {nk[0]} mm neck vs {nk[-1]} mm neck", f"{nk[0]} mm neck: {ts[0]}. {nk[-1]} mm: {ts[-1]}",
              "How long does an hourglass take? Watch the neck", f"From {ts[0]} to {ts[-1]}: only the neck changes",
              f"{len(nk)} hourglass necks, one amount of sand"]
    elif template == "pokemon_press":
        fin = f.get("finale", "Mewtwo")
        tons = f.get("tonnage", 500)
        pks = f.get("pokemon") or ["Diglett", fin]
        T += [f"Pokémon vs {tons}-Ton Hydraulic Press (wait for {fin})",
              f"Can {pks[0]} & {fin} stop a {tons}-Ton Press?",
              f"Pokémon vs Hydraulic Press — wait for {fin} 💥",
              f"{len(pks)} Pokémon vs {tons}-Ton Hydraulic Press",
              f"Who survives the {tons}-Ton Press? ({fin} finale)"]
    elif template == "weight_drop":
        ws = f.get("weights") or ["100 g", "100 Tons"]
        st = f.get("structure", "glass bridge")
        art = "" if st.endswith("s") else "a "
        T += [f"{ws[0]} vs {ws[-1]} on {art}{st}",
              f"{ws[0]} to {ws[-1]} vs {art}{st} (wait for the end)",
              f"Can {art}{st} survive {ws[-1]}?",
              f"Dropping {ws[0]} vs {ws[-1]} onto {art}{st}"]
    elif template == "shape_sorter":
        n, sh = f.get("pieces", 12), f.get("shape", "blocks")
        T += [f"{n} {sh} lock in until zero gap is left",
              f"Every piece clicks flush (wait for the GOLD one)",
              f"{n} {sh}, one perfect fit",
              f"Watch {n} {sh} seal the slot shut"]
    elif template == "crusher_mill":
        fin = f.get("finale", "DIAMOND")
        T += [f"Industrial Shredder vs Everything (wait for {fin})",
              f"Can {fin} jam a steel shredder?",
              f"Shredder vs 4 materials — {fin} broke it",
              f"What happens when {fin} hits the shredder?"]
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
    t = rng.choice(T)
    br = rng.choice(["(wait for the end)", "(watch till the end)", "(wait for it)"])
    if rng.random() < 0.35 and "wait" not in t.lower() and "..." not in t and len(t) + 1 + len(br) <= 58:
        t = t.rstrip(".") + " " + br
    return t


def _caption(template, title, rng):
    lines = {
        "2d": ["Every bounce is real physics.", "Simulated frame by frame.", "Sound on.", "Watch till the end.",
               "Rendered with real physics."],
        "3d": ["Real physics, simulated frame by frame.", "Sound on for the impacts.",
               "Simulated and rendered frame by frame.", "Watch till the end."],
    }
    from simlab.three_d.assemble import TEMPLATES_3D
    k = "3d" if template in TEMPLATES_3D else "2d"
    return f"{title}. {rng.choice(lines[k])}"


def _llm(template, facts, recent, model):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_MODELS_TOKEN")
    if not tok:
        return None
    sys_p = ("You write titles for short, minimalist physics-simulation videos (YouTube Shorts / TikTok). "
             "Rules: max 60 characters; write it the way the viral sim channels do: open with a number or a "
             "comparison ('0% vs 100% ...', '1 vs 1,000 ...', 'Eight marbles ...'), name the object, and you may end "
             "with a short payoff in brackets such as '(wait for the gold one)' when the facts support it; "
             "no clickbait lies: only use the facts given; "
             "at most one emoji, only one that names the object; no hashtags (they are added later); "
             "avoid repeating any recent title. "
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


# ---- metadata built from the 2026 platform research (see docs/growth_playbook.md) --------
# Per template: (search keyword phrase, specific hashtags, call-to-action family)
META = {
    "escape_rings": ("ball escape simulation", ["#ballescape", "#bouncingball"], "guess"),
    "multiply_race": ("exponential growth race", ["#math", "#exponential"], "race"),
    "grow_ball": ("bouncing ball physics", ["#bouncingball", "#asmr"], "guess"),
    "ellipse_foci": ("ellipse reflection physics", ["#geometry", "#math"], "guess"),
    "chaos_balls": ("chaos theory simulation", ["#chaostheory", "#butterflyeffect"], "guess"),
    "pendulum_wave": ("pendulum wave", ["#pendulum", "#science"], "loop"),
    "galton_board": ("galton board probability", ["#probability", "#statistics"], "guess"),
    "double_pendulum": ("double pendulum chaos", ["#doublependulum", "#chaostheory"], "guess"),
    "orbit_string": ("math string art", ["#math", "#stringart"], "loop"),
    "paint_ball": ("bouncing ball fills the circle", ["#bouncingball", "#asmr"], "guess"),
    "harmonograph": ("harmonograph math art", ["#math", "#art"], "loop"),
    "shape_fill": ("multiplying balls simulation", ["#bouncingball", "#oddlysatisfying"], "guess"),
    "cuts": ("3D cutting simulation", ["#asmr", "#3danimation"], "cut"),
    "softness": ("soft body simulation", ["#softbody", "#3danimation"], "level"),
    "dragon": ("dragon curve fractal", ["#fractal", "#math"], "level"),
    "domino": ("domino chain reaction", ["#domino", "#chainreaction"], "level"),
    "marbles": ("marble run physics", ["#marbles", "#asmr"], "level"),
    "cloth_res": ("cloth simulation", ["#clothsim", "#3danimation"], "level"),
    "squeeze": ("soft body squeeze", ["#softbody", "#asmr"], "guess"),
    "press": ("hydraulic press simulation", ["#hydraulicpress", "#softbody"], "level"),
    "gravity_planets": ("gravity on every planet", ["#space", "#gravity"], "level"),
    "bounce_stairs": ("bouncy ball physics", ["#bouncingball", "#3danimation"], "level"),
    "friction_ramp": ("friction experiment", ["#friction", "#science"], "level"),
    "bowling": ("bowling physics", ["#bowling", "#strike"], "level"),
    "ball_pit": ("ball pit physics", ["#ballpit", "#asmr"], "level"),
    "wrecking_ball": ("wrecking ball destruction", ["#destruction", "#3danimation"], "level"),
    "plinko3d": ("plinko probability", ["#plinko", "#probability"], "guess"),
    "tower_hit": ("tower destruction physics", ["#destruction", "#3danimation"], "level"),
    "panels": ("glass breaking simulation", ["#glassbreaking", "#destruction"], "level"),
    "liquid_types": ("liquid simulation", ["#fluidsimulation", "#liquid"], "level"),
    "liquid_pour": ("pouring liquids", ["#fluidsimulation", "#asmr"], "level"),
    "liquid_sieve": ("liquid through a sieve", ["#fluidsimulation", "#liquid"], "level"),
    "dam_break": ("dam break simulation", ["#fluidsimulation", "#water"], "level"),
    "hourglass": ("hourglass physics", ["#hourglass", "#asmr"], "level"),
    "drop_height": ("drop test from every height", ["#droptest", "#3danimation"], "level"),
    "chain": ("chain physics", ["#chain", "#3danimation"], "level"),
    "cradle": ("newton's cradle", ["#newtonscradle", "#asmr"], "loop"),
    "pendulum_wave3d": ("pendulum wave", ["#pendulum", "#asmr"], "loop"),
    "turntable": ("centripetal force experiment", ["#centrifugalforce", "#science"], "level"),
    "catapult": ("catapult physics", ["#catapult", "#3danimation"], "level"),
    "stairs_cascade": ("balls falling down stairs", ["#asmr", "#3danimation"], "level"),
    "shape_race": ("rolling race physics", ["#race", "#science"], "race"),
    "ski_jump": ("ski jump physics", ["#skijump", "#3danimation"], "level"),
    "perfect_fit": ("perfect fit", ["#perfectfit", "#oddlysatisfying"], "loop"),
    "merge_drop": ("planet merge game", ["#suikagame", "#planets"], "guess"),
    "gate_multiplier": ("ball multiplier", ["#multiplier", "#oddlysatisfying"], "guess"),
    "plinko_chain": ("plinko simulation", ["#plinko", "#chainreaction"], "guess"),
    "color_war": ("color war simulation", ["#colorwar", "#marblerace"], "race"),
    "pixel_reveal": ("ball pixel art", ["#pixelart", "#oddlysatisfying"], "guess"),
    "marble_music": ("bouncing ball music", ["#music", "#guessthesong"], "guess"),
    "brick_breaker": ("brick breaker simulation", ["#brickbreaker", "#bouncingball"], "guess"),
    "coin_vortex": ("spiral funnel", ["#vortex", "#oddlysatisfying"], "loop"),
    "last_ball": ("last ball standing", ["#marblerace", "#ballescape"], "race"),
    "three_body": ("three body problem", ["#threebodyproblem", "#chaostheory"], "guess"),
    "merge_3d": ("material merge", ["#suikagame", "#3danimation"], "guess"),
    "gear_chain": ("gear ratio", ["#gears", "#engineering"], "guess"),
    "domino_grow": ("domino chain reaction", ["#domino", "#chainreaction"], "loop"),
    "marble_xylophone": ("marble music machine", ["#marblemachine", "#guessthesong"], "guess"),
    "helix_run": ("marble run", ["#marblerun", "#oddlysatisfying"], "loop"),
    "bubble_wrap": ("bubble wrap asmr", ["#bubblewrap", "#asmr"], "loop"),
    "marble_fill": ("marble fill", ["#marbles", "#oddlysatisfying"], "loop"),
    "glass_drop": ("glass breaking", ["#glassbreaking", "#asmr"], "loop"),
    "multiply_shape": ("multiplying balls", ["#bouncingball", "#oddlysatisfying"], "guess"),
    "coil_posts": ("satisfying spiral", ["#spiral", "#oddlysatisfying"], "loop"),
    "oval_notes": ("marble music", ["#marbles", "#asmr"], "loop"),
    "step_climber": ("marble machine", ["#marblemachine", "#marbles"], "loop"),
    "soft_pipe": ("soft body simulation", ["#softbody", "#jelly"], "level"),
    "zoom_marble": ("infinite zoom", ["#infinitezoom", "#fractal"], "loop"),
    "zoom_steps": ("infinite zoom", ["#infinitezoom", "#blocks"], "loop"),
    "zoom_rings": ("infinite zoom", ["#infinitezoom", "#loop"], "loop"),
    "pokemon_press": ("pokemon vs hydraulic press", ["#pokemon", "#hydraulicpress", "#3danimation"], "pokemon"),
    "weight_drop": ("weight test physics", ["#weighttest", "#destruction", "#3danimation"], "level"),
    "shape_sorter": ("perfect fit 3d", ["#perfectfit", "#oddlysatisfying", "#3danimation"], "loop"),
    "crusher_mill": ("shredder simulation", ["#shredder", "#crusher", "#asmr"], "guess"),
}
CTA = {
    "race": ["Which side were you rooting for?", "Did you pick the winner?", "Which rule would you bet on?"],
    "guess": ["Did you guess the ending?", "Guess the ending before it happens.", "Did it end how you expected?"],
    "level": ["Which level was the most satisfying?", "Which one would you watch again?", "Which stage got you?"],
    "cut": ["What should we cut next?", "Which cut was the most satisfying?"],
    "loop": ["How many times did you watch it?", "Which moment was the most satisfying?"],
    "pokemon": ["Which Pokémon should face the hydraulic press next? Comment below!",
                "Who could stop a 1,000-ton press? Comment your pick!",
                "Did your favorite Pokémon survive? Comment who's next!"],
}
CORE_TAGS = ["#physics", "#simulation", "#satisfying"]


def _meta(template):
    return META.get(template, ("physics simulation", ["#oddlysatisfying", "#science"], "guess"))


def _short_title(t, limit=60):
    """Front-loaded titles: keep under ~60 chars so nothing important is truncated."""
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit].rsplit(" ", 1)[0].rstrip(",:;-")
    return cut + ("?" if t.endswith("?") else "")


# Tag mixes copied from the sim channels that go viral (Dec 2026 research, docs/growth_playbook.md):
# 3D Blender shorts end titles/captions with "#3d #blender #satisfying"-style tags; 2D ball sims
# with "#oddlysatisfying #physics #simulation". Broad "satisfying" tags first, then the niche ones.
TAGS_3D = ["#3d", "#blender", "#satisfying", "#oddlysatisfying", "#simulation", "#3danimation", "#physics"]
TAGS_2D = ["#oddlysatisfying", "#satisfying", "#physics", "#simulation", "#asmr"]


def _is_3d(template):
    try:
        from simlab.three_d.assemble import TEMPLATES_3D
        return template in TEMPLATES_3D
    except Exception:
        return template not in {"escape_rings", "multiply_race", "grow_ball", "ellipse_foci", "chaos_balls",
                                "pendulum_wave", "galton_board", "double_pendulum", "orbit_string", "paint_ball",
                                "harmonograph", "shape_fill", "merge_drop", "gate_multiplier", "plinko_chain",
                                "color_war", "pixel_reveal", "marble_music", "brick_breaker", "coin_vortex",
                                "last_ball", "three_body"}


def _uniq(tags):
    out = []
    for t in tags:
        if t and t.lower() not in [x.lower() for x in out]:
            out.append(t)
    return out


def tag_sets(template):
    """(title tags, YouTube description tags, TikTok tags) for a template."""
    kw, spec, fam = _meta(template)
    three = _is_3d(template)
    base = TAGS_3D if three else TAGS_2D
    # one search-keyword hashtag, only when it is short enough that people actually type it
    kwtag = "#" + re.sub(r"[^a-z0-9]", "", kw.lower())
    kwtag = kwtag if len(kw.split()) <= 2 and len(kwtag) <= 16 else None
    title_tags = (["#3d", "#blender", "#satisfying"] if three else ["#oddlysatisfying", "#physics", "#simulation"])
    yt = _uniq([spec[0], "#satisfying" if three else "#oddlysatisfying", base[0]] + spec[1:] + base + [kwtag, "#shorts"])[:10]
    tt = _uniq(spec[:2] + (["#3d", "#blender", "#satisfying", "#simulation"] if three
                           else ["#oddlysatisfying", "#satisfying", "#physics"]) + [kwtag])[:6]
    return title_tags, yt, tt


def _with_title_tags(title, tags, limit=100):
    out = title
    for t in tags:
        if t.lower() in out.lower():
            continue
        if len(out) + 1 + len(t) > limit:
            break
        out += " " + t
    return out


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
    kw, spec, fam = _meta(template)
    title = _short_title(res["title"])
    cta = rng.choice(CTA[fam])
    title_tags, yt_tags, tt_tags = tag_sets(template)
    # YouTube: the hook stays in the first ~60 characters; the viral sim channels then end the
    # title with three hashtags (YouTube links them and they cost nothing in the visible part).
    yt_title = _with_title_tags(title, title_tags)
    sentence = res["caption"] if source == "llm" else _caption(template, title.rstrip("?.!"), rng)
    # description: the first three hashtags show above the title, so the specific tag leads
    yt_desc = f"{sentence}\n{cta}\n\n{kw[0].upper() + kw[1:]} - a new physics simulation every few hours.\n\n{' '.join(yt_tags)}"
    # TikTok: hook + question + 5-6 tags (search reads the caption; 3-6 tags is the usual advice)
    tt_caption = f"{title}{'' if title[-1] in '?!.' else '.'} {cta} {' '.join(tt_tags)}"
    # YouTube keyword tags (the hidden tags field, max 500 characters): search phrases, not hashtags
    kws = [kw] + [t.lstrip("#") for t in spec] + (["3d animation", "blender", "blender simulation", "satisfying 3d"]
                                                  if _is_3d(template) else ["satisfying", "bouncing balls"])
    kws += ["physics simulation", "oddly satisfying", "satisfying video", "simulation", "sim labs"]
    keywords, total = [], 0
    for k in kws:
        if k.lower() not in [x.lower() for x in keywords] and total + len(k) + 1 <= 480:
            keywords.append(k)
            total += len(k) + 1
    return {"title": yt_title, "hook": title, "caption": sentence, "youtube_description": yt_desc, "keywords": keywords,
            "tiktok_caption": tt_caption[:2200], "source": source}
