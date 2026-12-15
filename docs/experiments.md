# Growth experiments log

Each bi-weekly review reads this first, judges the open experiments against the metric named,
keeps what worked and reverts what did not, then adds its own entries. Newest at the top.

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
