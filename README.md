# Sim Labs robot

Fully automatic satisfying-simulation channel. Runs on free GitHub Actions
(public repo) and schedules every video in Zernio (YouTube Shorts + TikTok).

| Slot (Singapore time) | What | Jitter |
|---|---|---|
| Even hours | 2D minimalist simulation (numpy renderer, 60 fps) | ±3 min |
| Odd hours | 3D Blender simulation (Cycles, real rigid/soft body physics) | ±5 min |

TikTok gets 12 videos a day (`tiktok_local_hours` in `config.json`) because
TikTok caps API posting at about 15 a day; YouTube gets all 24.

## How it works
- `produce-2d.yml` / `produce-3d.yml` run hourly. Each finds the next open
  slot, picks a template (weighted, no back-to-back repeats), samples fresh
  parameters, renders, writes a title, uploads to Zernio and schedules the
  post at the slot's jittered time. State lives in `state/`.
- 3D videos are split into chunks rendered on parallel runners, then stitched.
- Sound is synthesised from the simulation's own collision events (no samples).
- Titles: GitHub Models (free, via the workflow token) with an offline
  phrase bank fallback, so nothing external is required.

## Controls (`config.json`)
- `posting_enabled`: master switch.
- `templates_2d` / `templates_3d`: template weights (0 disables one).
- `tiktok_local_hours`, `jitter_minutes`, `lookahead_hours`.

## Review renders
Push a branch `samples-request` with a `samples.json` list; results appear on
branch `samples-out`.

Secret: the Zernio API key is the Actions secret `ZERNIO_API` (`ZERNIO_API_KEY`
preferred; `ZERNIO_KEY`, `ZERNIO`, `ZERNIO_SECRET`, `API_KEY` also work).
