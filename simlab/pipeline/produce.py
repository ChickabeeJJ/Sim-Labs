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
    return slot_hour_local + dt.timedelta(minutes=off)


def slot_kind(cand):
    """Which kind ('2d'/'3d') a local slot hour gets, or None if no video is posted then.
    With post_slots_local the daily slots alternate 2D, 3D, 2D, ... continuing across days
    (with an even number of slots the pattern flips every day)."""
    hours = CFG.get("post_slots_local")
    if hours:
        if cand.hour not in hours:
            return None
        day = cand.date().toordinal()
        idx = day * len(hours) + sorted(hours).index(cand.hour)
        if len(hours) % 2 == 0:
            idx += day          # even slot count: flip the pattern daily so every hour gets both kinds
        return "2d" if idx % 2 == 0 else "3d"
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


def signature(template, params):
    """Structural fingerprint of a video: everything except colours/camera/sound.
    Numbers are bucketed (2 significant figures) so near-identical variations count as repeats."""
    def q(v):
        if isinstance(v, float):
            return float(f"{v:.2g}")
        if isinstance(v, list):
            return [q(x) for x in v]
        return v
    core = {k: q(v) for k, v in sorted(params.items()) if k not in COSMETIC}
    return hashlib.sha256(json.dumps([template, core], sort_keys=True, default=str).encode()).hexdigest()[:16]


def used_signatures(template):
    out = set()
    for k in ("2d", "3d"):
        out |= {p.get("sig") for p in load_state(k)["posts"] if p.get("template") == template}
    return out


def choose_template(kind, seed):
    weights = dict(CFG[f"templates_{kind}"])
    recent = [p["template"] for p in load_state(kind)["posts"][-3:]]
    for t in recent:
        if t in weights and len(weights) > 3:
            weights[t] *= 0.15          # avoid back-to-back repeats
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
    template = template or choose_template(kind, seed)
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
        if signature(template, cand) in used and k < 59:
            continue
        if kind == "2d":
            ok, f = base.preflight(template, cand, s_k)
            if not ok and k < 59:
                continue
        else:
            f = mod.facts(cand)
        params, seed2, facts = cand, s_k, f
        break
    youtube, tiktok = platforms_for(slot.hour)
    job = {"kind": kind, "slot": slot.isoformat(), "when": when.isoformat(timespec="seconds"),
           "template": template, "seed": int(seed2), "params": params, "preflight": facts, "tiktok": tiktok, "youtube": youtube,
           "sig": signature(template, params)}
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


def cover_ms(facts):
    """TikTok cover frame: the 3D flash-forward (the most intense moment) when there is one,
    else ~3 s in (after the kicker line has gone, the scene is in full swing)."""
    if facts.get("cover_s") is not None:
        return int(float(facts["cover_s"]) * 1000)
    return int(min(3000, facts.get("duration", 3) * 500))


def cmd_publish(a):
    from simlab.pipeline import titles, zernio
    job = json.loads(Path(a.job).read_text())
    out = Path(a.out)
    meta = json.loads((out / "meta.json").read_text())
    t = titles.make(job["template"], meta["facts"], recent_titles(), job["seed"], CFG.get("title_model"))
    print("title:", t["title"], f"({t['source']})")
    record = {"slot": job["slot"], "when": job["when"], "template": job["template"], "seed": job["seed"],
              "sig": job.get("sig"),
              "title": t["title"], "title_source": t["source"], "tiktok": job["tiktok"], "youtube": job.get("youtube", True),
              "duration": meta["facts"].get("duration"), "teaser": bool(meta["facts"].get("teaser")),
              "payoff": meta["facts"].get("payoff"), "created": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"}
    if not CFG.get("posting_enabled") and not a.force:
        print("posting disabled: not scheduling")
        (out / "title.json").write_text(json.dumps(t, indent=1))
        return
    v_url = zernio.upload(str(out / "video.mp4"), "video/mp4")
    th_url = zernio.upload(str(out / "thumb.jpg"), "image/jpeg")
    when_local = job["when"][:19]  # naive local time + timezone field
    res = zernio.schedule_post(slot_key=job["slot"], when_local_iso=when_local, timezone=CFG["timezone"],
                               video_url=v_url, thumb_url=th_url,
                               youtube={"title": t["title"], "description": t["youtube_description"]} if job.get("youtube", True) else None,
                               tiktok={"caption": t["tiktok_caption"], "cover_ms": cover_ms(meta["facts"])} if job["tiktok"] else None,
                               cfg=CFG)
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
