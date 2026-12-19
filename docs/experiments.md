# Growth experiments log

Each bi-weekly review reads this first, judges the open experiments against the metric named,
keeps what worked and reverts what did not, then adds its own entries. Newest at the top.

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
