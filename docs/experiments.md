# Growth experiments log

Each bi-weekly review reads this first, judges the open experiments against the metric named,
keeps what worked and reverts what did not, then adds its own entries. Newest at the top.

## 2027-01-01 (bi-weekly check-in, 11:23 SGT) - judging + shorter TikTok cut

Data: `state/review_snapshot.json` (new `scripts/review_snapshot.py`, run via maintenance workflow;
the Zernio connector in the review session now points at another workspace, so the repo key is used).
Posts 36 h+ old since 16 Dec: YouTube n=78, median 1,073 views (mean 1,741); TikTok n=51, median 154.
Health: all runs green, every slot 18 Dec - 1 Jan posted on both platforms, 14 upcoming posts queued
per account, compilation #4 published 27 Dec (567 s). 8 failed posts are stale YouTube quota failures
from the 7-8 Dec burst: not retried (would re-upload old videos and burn the daily cap).

Judged:
- #1 TikTok cut: TikTok median 107 -> 154 (+44 %). KEEP. Completion still ~10 % median, and it falls with
  length: 10-15 s cuts 17.5 %, 15-25 s ~10 %, 25-30 s 7.5 % (hence #17).
- #2 no TikTok bursts: KEEP. But the daily `guess_image` gets 2-7 views on TikTok (5 of 5 posts; 679 median
  on YouTube). It lands 1 h before the 19:00 slot. Flagged to the owner, not changed (owner feature).
- #3/#9 perf boost: YouTube median flat (~1,100 -> 1,073) but hits are bigger (perfect_fit 22.9K, merge_drop 12.8K).
  Owner raised the cap to 5.0 on 30 Dec; keep. Watch: perfect_fit posted 3x in 60 h (29-31 Dec); the 29 Dec
  YT copy got 124 views and the 30 Dec TikTok copy 4 - possible fatigue/duplicate throttling.
- #4 strict alternation, #5 music-first, #7 5-slot hours: superseded by the owner's 30 Dec schedule.
  For the record, YT median by hour: 19h 1,288 / 11h 1,216 / 22h 1,080 / 01h 1,049 / 07h 980; TikTok flat 147-169.
  Music templates: marble_music 994 YT / 126 TT (below median) - consistent with the owner zeroing them.
- #10 auto-retirement: working (brick_breaker 96-139 views, retired). #11 vivid colours: no clean before/after; drop as a tracked experiment.
- #14-16 (owner, 30-31 Dec): started ~10 h ago, judge on the next run.

17. **TikTok cut TARGET 26 s -> 21 s** (`simlab/pipeline/tiktok_cut.py`; HEAD 4 s / TAIL 7 s at 1x unchanged,
    MAX_SPEED 2.5 unchanged, so very long videos land ~24 s). Hypothesis: shorter cuts lift completion,
    which drives TikTok distribution. Metric: TikTok median completion (baseline 10 %) and median views
    (baseline 154) on cut posts over the next 14 days. Revert if completion does not rise.

Songs: + Swan Lake theme (Tchaikovsky), Gymnopedie No. 1 (Satie) - both TikTok classical staples. Bank 39.
Note: music templates are at weight 0 since 30 Dec, so songs are on standby only.

18. **(owner) Guess series is now "Guess the Pokémon", YouTube only.** New on-screen text, title, caption and
    hashtag, including the videos already queued (day 7 on). TikTok dropped (2-7 views on 5 of 5 posts).
    Metric: YouTube median views of the series (baseline 679). Owner also confirmed perfect_fit's repeat rate is fine.

19. **(owner) Even spacing at exact minutes, from 2 Jan SGT.** 01:37, 04:48 (Guess the Pokémon, YouTube only), 08:11,
    11:38, 15:22 (2D), 18:47, 22:09; gaps 3h11-3h44 (were 1-4 h, with 18:00 and 19:00 back to back). Minutes live in
    `post_slot_minutes`. Basis: YouTube viewers GB 23K, ID 14K, IN 12K, US 9K, VN 7K (views by country); TikTok viewers
    60 % SG, 11 % MY, so TikTok skips the small-hours slot. Own medians favour ~19h and ~11h SGT, but the gaps between
    hours are mostly inside the noise (n=14-15 each), so treat this as a test. Compilation moved to Sunday 12:00 UTC.
    Metric: median views per slot, both platforms, after 14 days (baselines: YT 1,080, TikTok 146-154), adjusting for
    template strength. Move a slot only if it is under 60 % of the median.
20. **(owner) Guess the Pokémon has no 3-2-1 countdown**; the name lands as soon as the pile settles (~22 s video).
    Metric: YouTube median views of the series (baseline 679).
Reliability: state commits now merge instead of losing a post record (caused 2+ failed runs in late Dec), queue lookahead
26 -> 40 h, `scripts/watchdog.py` retries failed posts from the heartbeat.

## 2026-12-30 (owner request) - 3D-first 6/day schedule, kill pixel_reveal, Pokemon vs Hydraulic Press, 3 new viral 3D templates

Data (YouTube `@Sim-labz` + `state/boost.json`, 30 Dec): 67 subs, 121 videos, 149K total views, median 1,132 views YT / 150 TT.
Top Shorts: `merge_drop` 12K; `perfect_fit` 7K, 6.2K, 4.1K; `cuts` 3.8K, 3.2K, 2.9K; `double_pendulum` 3.7K;
`merge_3d` 2.8K; `shape_fill` 2.6K; `softness` 2.4K; `dragon` 2.3K; `gravity_planets` 2.2K; `marbles` 2.1K.
Weakest: `brick_breaker` (77-91 views, score 0.68), `marble_music` (score 0.89 despite weight 5),
`pixel_reveal` (887-1.3K, non-Pokemon ball picture), `marble_xylophone` (score 0.94 despite weight 4).

14. **3D-first 6 main slots/day (5 3D + 1 elite 2D)** from 31 Dec 22:00 SGT (`[1, 6, 10, 15, 19, 22]` SGT,
    pattern `["3d","3d","3d","2d","3d","3d"]`), plus daily Pokemon `guess_image` at 18:00 SGT (7 uploads/day).
    Retires `pixel_reveal` (keeps Pokemon `guess_image`) and `brick_breaker`; boosts winners up to 5.0x.
15. **New flagship 3D template `pokemon_press`** (`simlab/three_d/templates/pokemon_press.py` + `poke_models.py` + `assets/pokemon_3d_index.json`):
    inspired by 17M-21M-view 3DCG Pokemon vs Hydraulic Press Shorts — imports real 3D `.glb` Pokemon models
    from `Pokemon-3D-api/assets` (971 direct GLBs across Gen 1-9 + 56 Mega Evolution swaps, with PokeAPI
    metadata & artwork fallback covering all 1,025 Pokemon) using lore-accurate species/type abilities
    (Dig, Transform counter-press, Self-Destruct/Explosion, Phantom Force, Thunderbolt, Inflate, Flamethrower,
    Ice Beam, Hydro Pump, Solar Beam, Teleport, Magnet Rise, Counter, Iron Defense, Psychic, Rest, Mega Evolution)
    with 8 new procedural SFX voices in `audio.py` and custom Shorts overlays in `assemble.py`.
16. **Three new high-variety viral 3D templates** (`weight_drop`, `shape_sorter`, `crusher_mill`) + enabled
    previously idle viral 3D templates (`multiply_shape`, `step_climber`, `coil_posts`, `soft_pipe`,
    `oval_notes`, `zoom_steps`, `zoom_rings`) + structural `fingerprint()` uniqueness in `produce.py`.
    Metric: channel median views and share of Shorts hitting 5K-10K+ views over the next 14 days.

## 2026-12-19 (owner request) - post winners more, retire losers, vivid colours, hourglass fix

Data (YouTube, Zernio, 19 Dec 01:30 UTC, 56 videos): median ~1,100 views for regularly scheduled
posts. Top: perfect_fit 6,214; double_pendulum 3,641; gravity_planets (Pluto vs Sun, catch-up)
2,243; chain 1,442; liquid_types 1,437; ellipse_foci 1,403; escape_rings 1,391.

9. **Stronger performance weighting** (`scripts/perf_boost.py`, now refreshed daily by the produce
   workflows). Score = shrunk mean of relative views (cap 6x, prior 1), boost = score^1.5 in
   0.4..4.0 (was median^0.7 in 0.5..2.5 and ignored templates with one post). Templates with a
   boost of 2+ may repeat after 24 h instead of 48 h. double_pendulum base weight 1 -> 2.
   With today's data: perfect_fit 4.0x, double_pendulum ~1.9x, everything else 0.85-1.2x.
   Metric: channel median views per post over the next 14 days vs ~1,100.
10. **Auto-retirement** (`state/retired.json`): a template is retired after 3 judged videos in a
   row under 50 % of the platform median, or 2 in a row under 30 %. Judged = 48 h old, YouTube
   first, not a burst post, not during a channel-wide dip, not under 15 % (throttled). At least
   8 templates per kind stay active. Delete a line (or set "keep": true) to bring one back.
   With today's data nothing qualifies (lowest judged video: 0.83x the median).
11. **Vivid colours in 3D** (`bl.vivid_rgba`): AgX rolled saturated ball colours off to pastel.
   Coloured materials (s >= 0.22, v >= 0.5) are pushed to ~full saturation and 28 % darker;
   per-object colours get the same through a Hue/Saturation node. Backdrops, wood, liquids and
   metals are unchanged. Metric: like rate on 3D ball templates vs before.
13. **Owner review round (19 Dec):** retired gate_multiplier, orbit_string and color_war (weakest 2D so
   far, see state/retired.json); new 2D templates last_ball (elimination race, comment your colour) and
   three_body (60-150 copies of the Pythagorean three-body problem) added at weight 0 until the owner
   approves the samples; bounce_stairs rebuilt as side-by-side lanes (0 % rolls, 100 % keeps bouncing);
   weekly compilation now makes up a missed week and retries a failed YouTube upload once.
   Metric: 2D median views per post over the next 14 days vs ~1,100.
12. **Hourglass rewritten** as a procedural (DIRECT) template: the particle version leaked sand
   through the glass. Sand volume is conserved, flow follows Beverloo's law, each stage shows
   the real drain time (sped up and labelled when slow).

## 2026-12-15 (owner request) - 5 posts/day at peak hours, no compilation intro

7. **5 slots/day from 16 Dec 11:00 SGT: 01, 07, 11, 19, 22** (was 01, 07, 13, 19). 13:00 SGT
   (05 UTC, after midnight in the US) was dropped because the post-time data showed 05 UTC near zero on TikTok.
   11:00 is US West prime time. 19:00 (11 UTC) is the best hour on both accounts, and 22:00 (14 UTC) is
   YouTube's next best. Each hour so far has only 1-2 posts behind it, so this is a starting point.
   Strict 2D/3D alternation continues: slots are counted from the anchor (16 Dec 11:00 = 3D).
   Metric: median views per post per slot hour after 14 days. Move the weakest hour if it is
   under 60 % of the channel median, keeping gaps of 3 h or more.
8. **Weekly compilation: no intro card.** It opens straight on the strongest clip (the outro stays).
   Metric: compilation average view duration / first-30 s retention vs. #1-#2.

## 2026-12-15 (bi-weekly check-in, 11:23 SGT) - judging + analytics fix

Judged: the five experiments below started a few hours earlier, and only one TikTok cut post has
data so far (26 s, 48 views at 2 h, 7 % completion). It is too early to judge anything, so all
five stay as they are. Judge them on the next run with at least 10 days of posts.

Sequence check: strict alternation holds from the 14 Dec 19:00 slot onward. The 2D/2D pair on
14 Dec 13:00/19:00 and the double_pendulum repeat 42 h apart (14 Dec 01:00, 15 Dec 19:00) were
rendered before the new rules existed, so they are not bugs.

Change:
6. **perf_boost was scoring the wrong data.** Cross-posts share one latePostId, so
   `zernio.post_analytics` overwrote one platform's row with the other's, and the TikTok median came out at
   1 view. Throttled catch-up posts (13-91 views on YouTube, 0-3 on TikTok) also dragged templates
   like squeeze and grow_ball to the 0.5 floor. The fix keys rows per platform (`<id>:<platform>`,
   summed under `<id>` for compile.py), drops posts under 20 views, and drops posts under 15 % of
   their platform's median. Recomputed boost: 0.69 to 1.06 (it was 0.5 to 1.06), medians YT 1203 / TT 351.
   Hypothesis: weights now follow real template performance rather than burst artefacts.
   Metric: no single template above 20 % of posts in the next 14 days, and the channel median on both
   platforms holds or rises.

Songs: + Silent Night, Hark! The Herald Angels Sing, Good King Wenceslas (seasonal, public domain).
Bank 33.

## 2026-12-15 - TikTok reach (owner: "TikTok videos are getting so little views")

Baseline, TikTok, posts from 1-15 Dec (40 posts): median 107 views, mean 149, best 889
("Can the ball escape 20 layers?"). Average watch time 5-10 s on every length.
Completion rate: 15-20 s videos 13-23 %, 40-50 s videos 1.5-5 %.
14 posts made in one catch-up burst on 8-9 Dec got 0-3 views each, so TikTok throttles
bursts of posts from a new account.

Changes:
1. **TikTok cut** (`simlab/pipeline/tiktok_cut.py`): TikTok gets its own copy that keeps the
   first 4 s and the last 7 s at 1x and speeds up the middle (up to 2.5x), aiming for about 26 s.
   Music templates are left untouched. YouTube keeps the full video.
   Metric: TikTok completion rate and median views for posts after 15 Dec, compared with the
   baseline above.
2. **Never batch-post to TikTok.** Catch-ups go to YouTube only, and there are 4 evenly
   spaced slots a day. Metric: no post under 20 views.
3. **Analytics boost** (`scripts/perf_boost.py`, refreshed weekly by compile.yml): template
   weight multiplier = (median views relative to the channel median) ^ 0.7, bounded
   0.5..2.5, judged per platform. Metric: the channel median rises week over week.
4. **Strict 2D/3D alternation** (01 3D, 07 2D, 13 3D, 19 2D) and **no template within 48 h**,
   for variety in the feed. Metric: average watch time per post.
5. **More music.** The bank now has 30 public-domain songs (songs/), and music templates are weighted
   highest. Metric: music vs non-music median views.

Open question: TikTok Creator Rewards needs videos of at least 1 min. Revisit this once the
account is past 10k followers. Until then, completion rate matters more.
