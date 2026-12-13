# Sim Labs robot

Fully automatic satisfying-simulation channel. Runs on free GitHub Actions
(public repo) and schedules every video in Zernio (YouTube Shorts + TikTok).

| Slot (Singapore time) | What |
|---|---|
| 01:00, 07:00, 13:00, 19:00 | One video to **both** YouTube Shorts and TikTok. Slots alternate 2D / 3D and the pattern flips daily. ±3 min (2D) / ±5 min (3D) jitter. |
| Sunday 22:00 | Weekly long-form YouTube compilation (under 15 min). |

Why these times and counts: `docs/growth_playbook.md`.

## How it works
- `heartbeat.yml` wakes `produce-2d.yml` / `produce-3d.yml` when a slot in the lookahead
  window is open. Each finds the next open slot, picks a template (weighted, no back-to-back
  repeats, never the same structure twice), samples fresh parameters, renders, writes a
  title, uploads to Zernio and schedules the post at the slot's jittered time. State lives
  in `state/`.
- 3D videos are split into chunks rendered on parallel runners, then stitched.
- Sound is synthesised from the simulation's own collision events (no samples).
- Titles: GitHub Models (free, via the workflow token) with an offline phrase bank
  fallback. Titles never give away the ending.
- Every short is built for retention (`simlab/common/hooks.py`):
  - **Hook**: motion and sound from frame 1, with the premise as the title line; multi-level
    3D videos open with a 1 s flash-forward of the final level's most intense moment (small
    "Coming up" label).
  - **Payoff**: the moment the story resolves gets a clean caption ("RED WINS", "100 BALLS",
    "100% PAINTED") that fades in with a thin rule, plus a resolving chord; 3D levels show
    small progress dots. No stickers, prompts, confetti or flashes: the look stays polished.
    Dead air after the payoff is kept under ~2 s.
  - **Loop**: the last 0.45 s cross-fades into the first frame, so replays are seamless.
- `compile.yml` builds the weekly compilation: the week's most-viewed videos as a countdown
  to #1 (views from Zernio analytics; varied selection if analytics are missing), a cold-open
  highlight montage, chapters and a thumbnail, capped at `compilation.max_minutes` (14.5)
  because YouTube rejects uploads over 15 minutes from unverified channels. If Zernio reports
  the scheduled compilation as failed, it is rebuilt and retried (up to 2 times).

## Controls (`config.json`)
- `posting_enabled`: master switch.
- `templates_2d` / `templates_3d`: template weights (0 disables one).
- `post_slots_local`, `youtube_local_hours`, `tiktok_local_hours`: daily slots.
- `jitter_minutes`, `lookahead_hours`.
- `compilation`: `weekday`, `hour`, `max_minutes` (raise above 15 only after verifying the
  YouTube channel at youtube.com/verify).

## Review renders
Push a branch `samples-request` with a `samples.json` list; results appear on
branch `samples-out`.

Secret: the Zernio API key is the Actions secret `ZERNIO_API` (`ZERNIO_API_KEY`
preferred; `ZERNIO_KEY`, `ZERNIO`, `ZERNIO_SECRET`, `API_KEY` also work).
