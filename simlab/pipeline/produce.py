"""The robot's brain. CLI used by the GitHub Actions workflows.

  python -m simlab.pipeline.produce next  --kind 2d|3d     -> writes job.json (or nothing to do)
  python -m simlab.pipeline.produce render2d --job job.json --out out
  python -m simlab.pipeline.produce matrix3d --job job.json  -> prints chunk list for the CI matrix
  python -m simlab.pipeline.produce chunk3d  --job job.json --index K --blender PATH --work work
  python -m simlab.pipeline.produce assemble3d --job job.json --work work --out out
  python -m simlab.pipeline.produce publish --job job.json --out out
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import random
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "config.json").read_text())
STATE = ROOT / "state"


def _h(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def load_state(kind):
    p = STATE / f"{kind}.json"
    return json.loads(p.read_text()) if p.exists() else {"posts": []}


def save_state(kind, st):
    STATE.mkdir(exist_ok=True)
    st["posts"] = st["posts"][-600:]
    (STATE / f"{kind}.json").write_text(json.dumps(st, indent=1))


def recent_titles():
    out = []
    for k in ("2d", "3d"):
        out += [p.get("title", "") for p in load_state(k)["posts"]]
    return [t for t in out if t]


def slot_time(slot_hour_local: dt.datetime, kind):
    """Jittered publish time for a slot (deterministic per slot)."""
    j = CFG["jitter_minutes"][kind]
    r = random.Random(_h(slot_hour_local.isoformat()))
    off = r.uniform(-j, j)
    # from post_slots_since on, a slot may publish at an exact minute inside its hour
    since = CFG.get("post_slots_since")
    if since and slot_hour_local >= dt.datetime.fromisoformat(since):
        off += (CFG.get("post_slot_minutes") or {}).get(str(slot_hour_local.hour), 0)
    return slot_hour_local + dt.timedelta(minutes=off)


def slot_kind(cand):
    """Which kind ('2d'/'3d') a local slot hour gets, or None if no video is posted then.
    Supports `post_slots_pattern` (e.g. ['3d','3d','3d','2d','3d','3d'] for 3D-heavy schedules)
    and falls back to strict 2D/3D alternation when no pattern is configured."""
    hours = CFG.get("post_slots_local")
    if hours:
        hours = sorted(hours)
        since = CFG.get("post_slots_since")
        if since:
            anchor = dt.datetime.fromisoformat(since).astimezone(cand.tzinfo)
            if cand < anchor:
                # before the switch the previous slot list applies (already scheduled)
                old = sorted(CFG.get("post_slots_prev") or hours)
                if cand.hour not in old:
                    return None
                prev_since = CFG.get("post_slots_prev_since")
                if prev_since:
                    import bisect
                    p_anchor = dt.datetime.fromisoformat(prev_since).astimezone(cand.tzinfo)
                    p_off = bisect.bisect_left(old, p_anchor.hour)
                    idx = ((cand.date() - p_anchor.date()).days * len(old) + old.index(cand.hour) - p_off)
                    first = CFG.get("post_slots_prev_anchor_kind", "3d")
                    other = "2d" if first == "3d" else "3d"
                    return first if idx % 2 == 0 else other
                idx = cand.date().toordinal() * len(old) + old.index(cand.hour)
                return "3d" if idx % 2 == 0 else "2d"
            if cand.hour not in hours:
                return None
            import bisect
            a_off = bisect.bisect_left(hours, anchor.hour)
            idx = ((cand.date() - anchor.date()).days * len(hours) + hours.index(cand.hour) - a_off)
            pat = CFG.get("post_slots_pattern")
            if pat:
                return pat[idx % len(pat)]
            first = CFG.get("post_slots_anchor_kind", "3d")
            other = "2d" if first == "3d" else "3d"
            return first if idx % 2 == 0 else other
        if cand.hour not in hours:
            return None
        pat = CFG.get("post_slots_pattern")
        idx = cand.date().toordinal() * len(hours) + hours.index(cand.hour)
        if pat:
            return pat[idx % len(pat)]
        return "3d" if idx % 2 == 0 else "2d"
    kh = CFG.get("kind_local_hours")
    if kh:
        return "2d" if cand.hour in kh["2d"] else "3d"
    return "2d" if cand.hour % 2 == 0 else "3d"


def platforms_for(hour):
    yt = hour in CFG.get("youtube_local_hours", range(24))
    tt = hour in CFG["tiktok_local_hours"]
    return yt, tt


def open_slots(kind, now=None):
    """How many slots in the lookahead window still have no scheduled video."""
    tz = ZoneInfo(CFG["timezone"])
    now = now or dt.datetime.now(tz)
    lo, hi = CFG["lookahead_hours"][kind]
    taken = {p["slot"] for k in ("2d", "3d") for p in load_state(k)["posts"]}   # one video per slot
    h = now.replace(minute=0, second=0, microsecond=0)
    n = 0
    for k in range(0, int(hi) + 2):
        cand = h + dt.timedelta(hours=k)
        if slot_kind(cand) != kind or not any(platforms_for(cand.hour)):
            continue
        when = slot_time(cand, kind)
        if now + dt.timedelta(hours=lo) <= when <= now + dt.timedelta(hours=hi) and cand.isoformat() not in taken:
            n += 1
    return n


def find_slot(kind, now=None):
    tz = ZoneInfo(CFG["timezone"])
    now = now or dt.datetime.now(tz)
    lo, hi = CFG["lookahead_hours"][kind]
    taken = {p["slot"] for k in ("2d", "3d") for p in load_state(k)["posts"]}   # one video per slot
    h = now.replace(minute=0, second=0, microsecond=0)
    for k in range(0, int(hi) + 2):
        cand = h + dt.timedelta(hours=k)
        if slot_kind(cand) != kind or not any(platforms_for(cand.hour)):
            continue
        when = slot_time(cand, kind)
        if when < now + dt.timedelta(hours=lo) or when > now + dt.timedelta(hours=hi):
            continue
        if cand.isoformat() in taken:
            continue
        return cand, when
    return None, None


COSMETIC = {"palette", "bg", "hue0", "hue_span", "color", "timbre", "scale", "root", "cam_x", "cam_side",
            "color_by", "hue_step", "spin", "twist"}


def signature(template, params, mod=None):
    """Structural fingerprint of a video: everything except colours/camera/sound.
    Templates may define `fingerprint(params)` to pin exact structural dimensions (ignoring random seeds).
    Numbers are bucketed (2 significant figures) so near-identical variations count as repeats."""
    def q(v):
        if isinstance(v, float):
            return float(f"{v:.2g}")
        if isinstance(v, list):
            return [q(x) for x in v]
        if isinstance(v, dict):
            return {k: q(val) for k, val in sorted(v.items())}
        return v
    if mod is not None and hasattr(mod, "fingerprint"):
        core = q(mod.fingerprint(params))
    else:
        core = {k: q(v) for k, v in sorted(params.items()) if k not in COSMETIC}
    return hashlib.sha256(json.dumps([template, core], sort_keys=True, default=str).encode()).hexdigest()[:16]


def used_signatures(template):
    out = set()
    for k in ("2d", "3d"):
        out |= {p.get("sig") for p in load_state(k)["posts"] if p.get("template") == template}
    return out


NO_REPEAT_HOURS = CFG.get("no_repeat_hours", 48)


def recent_templates(slot, hours=NO_REPEAT_HOURS):
    """Templates posted (or already scheduled) within +-`hours` of this slot, on either kind."""
    out = set()
    for k in ("2d", "3d"):
        for p in load_state(k)["posts"]:
            try:
                d = abs((dt.datetime.fromisoformat(p["slot"]) - slot).total_seconds()) / 3600
            except Exception:
                continue
            if d < hours:
                out.add(p.get("template"))
    return out


def boosts():
    """Per-template multipliers learned from analytics (state/boost.json, written by
    scripts/perf_boost.py daily). Bounded so no template disappears or takes over."""
    p = STATE / "boost.json"
    try:
        b = json.loads(p.read_text()).get("boost", {})
    except Exception:
        b = {}
    return {k: max(0.3, min(5.0, float(v))) for k, v in b.items()}


def retired():
    """Templates retired by scripts/perf_boost.py after repeated weak videos (state/retired.json)
    or explicitly listed in config.json retired_templates.
    An entry with "keep": true is ignored (owner override)."""
    out = set(CFG.get("retired_templates") or [])
    try:
        r = json.loads((STATE / "retired.json").read_text())
    except Exception:
        r = {}
    out |= {t for t, v in r.items() if not (isinstance(v, dict) and v.get("keep"))}
    return out


def blocked_templates(slot, b, base_hours=NO_REPEAT_HOURS):
    """Templates that ran too recently for this slot. Proven winners may come back sooner:
    boost >= 2.0 halves the gap (48 h -> 24 h), boost >= 3.0 allows 16 h, and config
    `template_repeat_hours` lets flagship series (e.g. pokemon_press) run daily."""
    overrides = CFG.get("template_repeat_hours") or {}
    out = set()
    for k in ("2d", "3d"):
        for p in load_state(k)["posts"]:
            t = p.get("template")
            try:
                d = abs((dt.datetime.fromisoformat(p["slot"]) - slot).total_seconds()) / 3600
            except Exception:
                continue
            bh = min(base_hours, float(overrides.get(t, base_hours)))
            div = min(3.0, max(1.0, b.get(t, 1.0)))
            if d < max(10.0, bh / div):
                out.add(t)
    return out


def choose_template(kind, seed, slot=None):
    gone = retired()
    weights = {t: w for t, w in CFG[f"templates_{kind}"].items() if w > 0 and t not in gone}
    if not weights:                       # never stall the channel
        weights = {t: w for t, w in CFG[f"templates_{kind}"].items() if w > 0}
    b = boosts()
    # Give brand-new active templates (0 posts so far) a 2.5x launch boost so they debut promptly
    posted_before = {p.get("template") for p in load_state(kind)["posts"]}
    weights = {t: w * b.get(t, 1.0) * (2.5 if t not in posted_before else 1.0) for t, w in weights.items()}
    # no template twice within 48 h (24 h for boosted winners); falls back to shorter gaps if all are used
    if slot is not None:
        blocked = blocked_templates(slot, b)
        free = {t: w for t, w in weights.items() if t not in blocked}
        if not free:
            for h in (36, 24, 12):
                blocked = blocked_templates(slot, b, h)
                free = {t: w for t, w in weights.items() if t not in blocked}
                if free:
                    break
        weights = free or weights
    r = random.Random(seed)
    names = list(weights)
    return r.choices(names, [weights[n] for n in names])[0]


def cmd_next(a):
    kind = a.kind
    if a.sample_template:
        tz = ZoneInfo(CFG["timezone"])
        slot = dt.datetime.now(tz).replace(minute=0, second=0, microsecond=0)
        when = slot
        template = a.sample_template
    else:
        if not CFG.get("posting_enabled") and not a.force:
            print("posting disabled in config.json; nothing to do")
            return
        slot, when = find_slot(kind)
        if slot is None:
            print("no open slot in the lookahead window")
            return
        template = None
    # the run hour is part of the seed: if a render fails, the next hourly run
    # retries the same slot with a different template/variation
    run_hour = dt.datetime.utcnow().strftime("%Y%m%d%H")
    seed = (_h(slot.isoformat() + kind + run_hour) + (a.seed_offset or 0)) % (2 ** 31)
    template = template or choose_template(kind, seed, slot)
    import numpy as np
    used = used_signatures(template)
    if kind == "2d":
        from simlab.two_d import base
        mod = base.load(template)
    else:
        from simlab.three_d import assemble
        mod = assemble.load(template)
    # never repeat a structure: sample until the fingerprint is new (and, for 2D, the dry run passes)
    params = seed2 = facts = None
    for k in range(60):
        s_k = (seed + k * 1_000_003) % (2 ** 31)
        cand = mod.sample_params(np.random.default_rng(s_k))
        if signature(template, cand, mod) in used and k < 59:
            continue
        if kind == "2d":
            ok, f = base.preflight(template, cand, s_k)
            if not ok and k < 59:
                continue
        else:
            if hasattr(mod, "quality") and not mod.quality(cand) and k < 59:
                continue
            f = mod.facts(cand)
        params, seed2, facts = cand, s_k, f
        break
    youtube, tiktok = platforms_for(slot.hour)
    job = {"kind": kind, "slot": slot.isoformat(), "when": when.isoformat(timespec="seconds"),
           "template": template, "seed": int(seed2), "params": params, "preflight": facts, "tiktok": tiktok, "youtube": youtube,
           "sig": signature(template, params, mod)}
    Path(a.job).write_text(json.dumps(job, indent=1, default=str))
    print(json.dumps({k: job[k] for k in ("kind", "slot", "when", "template", "tiktok")}))
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write("has_job=true\n")


def cmd_open(a):
    print(open_slots(a.kind) if CFG.get("posting_enabled") else 0)


def cmd_render2d(a):
    from simlab.two_d import base
    job = json.loads(Path(a.job).read_text())
    meta = base.render(job["template"], job["params"], a.out, job["seed"])
    print(json.dumps(meta["facts"]))


def cmd_matrix3d(a):
    from simlab.three_d import assemble
    job = json.loads(Path(a.job).read_text())
    js = assemble.jobs(job["template"], job["params"], chunk=a.chunk)
    sims = [] if assemble.is_direct(job["template"]) else sorted({j["shot"] for j in js})
    chunks = [{"k": k, "shot": j["shot"]} for k, j in enumerate(js)]
    print(json.dumps({"sims": sims, "chunks": chunks}))
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(f"sims={json.dumps(sims or [-1])}\n")
            f.write(f"chunks={json.dumps(chunks)}\n")


def cmd_sim3d(a):
    from simlab.three_d import assemble
    if a.index < 0:
        print("procedural template: nothing to simulate")
        return
    job = json.loads(Path(a.job).read_text())
    q = a.quality or job.get("quality") or CFG.get("render_3d_quality", "final")
    assemble.sim_shot(job["template"], job["params"], a.index, a.work, blender=a.blender, quality=q)


def cmd_chunk3d(a):
    from simlab.three_d import assemble
    job = json.loads(Path(a.job).read_text())
    q = a.quality or job.get("quality") or CFG.get("render_3d_quality", "final")
    js = assemble.jobs(job["template"], job["params"], chunk=int(job.get("chunk", a.chunk)))
    assemble.render_chunk(job["template"], job["params"], js[a.index], a.work, blender=a.blender, quality=q)


def cmd_assemble3d(a):
    from simlab.three_d import assemble
    job = json.loads(Path(a.job).read_text())
    meta = assemble.assemble(job["template"], job["params"], a.work, a.out, seed=job["seed"])
    print(json.dumps(meta["facts"]))


def archive_clip(path, kind, slot):
    """Keep a copy of every posted video as a GitHub release asset (release 'clips') so the
    weekly compilation can be built later. Best effort: never blocks a post."""
    import subprocess
    name = f"{kind}-{slot[:13].replace(':', '').replace('-', '')}.mp4"
    try:
        subprocess.run(["gh", "release", "view", "clips"], check=True, capture_output=True)
    except Exception:
        subprocess.run(["gh", "release", "create", "clips", "--title", "Posted clips",
                        "--notes", "Every posted video, kept for the weekly compilations."], capture_output=True)
    try:
        tmp = Path(path).with_name(name)
        tmp.write_bytes(Path(path).read_bytes())
        r = subprocess.run(["gh", "release", "upload", "clips", str(tmp), "--clobber"], capture_output=True, text=True)
        if r.returncode != 0:
            print("archive failed:", r.stderr[:200])
            return None
        return name
    except Exception as e:
        print("archive failed:", repr(e)[:200])
        return None


def cmd_publish(a):
    from simlab.pipeline import titles, zernio
    job = json.loads(Path(a.job).read_text())
    out = Path(a.out)
    meta = json.loads((out / "meta.json").read_text())
    t = titles.make(job["template"], meta["facts"], recent_titles(), job["seed"], CFG.get("title_model"))
    print("title:", t["title"], f"({t['source']})")
    record = {"slot": job["slot"], "when": job["when"], "template": job["template"], "seed": job["seed"],
              "sig": job.get("sig"),
              "title": t.get("hook", t["title"]), "yt_title": t["title"], "title_source": t["source"], "tiktok": job["tiktok"], "youtube": job.get("youtube", True),
              "duration": meta["facts"].get("duration"), "created": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"}
    if job["template"] == "pokemon_press" and job.get("params", {}).get("lineup"):
        record["pokemon_ids"] = [int(x) for x in job["params"]["lineup"]]
    if not CFG.get("posting_enabled") and not a.force:
        print("posting disabled: not scheduling")
        (out / "title.json").write_text(json.dumps(t, indent=1))
        return
    v_url = zernio.upload(str(out / "video.mp4"), "video/mp4")
    th_url = zernio.upload(str(out / "thumb.jpg"), "image/jpeg")
    when_local = job["when"][:19]  # naive local time + timezone field
    tt = {"caption": t["tiktok_caption"], "cover_ms": int(min(3000, meta["facts"].get("duration", 3) * 500))} if job["tiktok"] else None
    # TikTok gets its own, tighter cut (see tiktok_cut.py) as a separate post at the same time
    tt_url = None
    if tt:
        from simlab.pipeline import tiktok_cut
        try:
            cut = tiktok_cut.make(out / "video.mp4", out / "tiktok.mp4", job["template"])
            if cut:
                tt_url = zernio.upload(str(cut), "video/mp4")
                print("tiktok cut:", round(tiktok_cut._dur(cut), 1), "s")
        except Exception as e:
            print("tiktok cut failed, posting the original:", repr(e)[:200])
    yt = {"title": t["title"], "description": t["youtube_description"]} if job.get("youtube", True) else None
    res = zernio.schedule_post(slot_key=job["slot"], when_local_iso=when_local, timezone=CFG["timezone"],
                               video_url=v_url, thumb_url=th_url, youtube=yt,
                               tiktok=None if (tt_url and yt) else tt, cfg=CFG, keywords=t.get("keywords"))
    if tt_url and yt:
        r2 = zernio.schedule_post(slot_key=job["slot"] + ":tt", when_local_iso=when_local, timezone=CFG["timezone"],
                                  video_url=tt_url, thumb_url=None, youtube=None, tiktok=tt, cfg=CFG)
        record["tt_post_id"] = r2["post_id"]
    record.update(post_id=res["post_id"], status=res["raw_status"], http=res["status"], video_url=v_url)
    record["asset"] = archive_clip(out / "video.mp4", job["kind"], job["slot"])
    st = load_state(job["kind"])
    st["posts"].append(record)
    save_state(job["kind"], st)
    print("scheduled:", json.dumps(record))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("open"); p.add_argument("--kind", required=True)
    p = sub.add_parser("next"); p.add_argument("--kind", required=True); p.add_argument("--job", default="job.json")
    p.add_argument("--sample-template"); p.add_argument("--seed-offset", type=int, default=0); p.add_argument("--force", action="store_true")
    p = sub.add_parser("render2d"); p.add_argument("--job", default="job.json"); p.add_argument("--out", default="out")
    p = sub.add_parser("matrix3d"); p.add_argument("--job", default="job.json"); p.add_argument("--chunk", type=int, default=45)
    p = sub.add_parser("chunk3d"); p.add_argument("--job", default="job.json"); p.add_argument("--index", type=int, required=True)
    p.add_argument("--blender", default="blender"); p.add_argument("--work", default="work"); p.add_argument("--quality")
    p.add_argument("--chunk", type=int, default=45)
    p = sub.add_parser("sim3d"); p.add_argument("--job", default="job.json"); p.add_argument("--index", type=int, required=True)
    p.add_argument("--blender", default="blender"); p.add_argument("--work", default="work"); p.add_argument("--quality")
    p = sub.add_parser("assemble3d"); p.add_argument("--job", default="job.json"); p.add_argument("--work", default="work"); p.add_argument("--out", default="out")
    p = sub.add_parser("publish"); p.add_argument("--job", default="job.json"); p.add_argument("--out", default="out"); p.add_argument("--force", action="store_true")
    a = ap.parse_args()
    {"next": cmd_next, "render2d": cmd_render2d, "matrix3d": cmd_matrix3d, "chunk3d": cmd_chunk3d, "sim3d": cmd_sim3d,
     "assemble3d": cmd_assemble3d, "publish": cmd_publish, "open": cmd_open}[a.cmd](a)


if __name__ == "__main__":
    main()
