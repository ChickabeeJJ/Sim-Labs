# Growth playbook (research, Dec 2026)

What the robot does and why. Config lives in `config.json`.

## How many posts

| Platform | Evidence | Robot setting |
|---|---|---|
| YouTube Shorts | Studies put the sweet spot at 1–3 Shorts/day; median 0→100K channels posted ~1.2/day; at 2+/day per-Short completion and like rates tend to drop. Ranking is per video (viewed-vs-swiped, % viewed), so weak extra uploads just waste the test audience. Our channel is also hard-capped at ~10 API uploads/day (`uploadLimitExceeded`). | **4/day** (Dec 2026, owner's call) |
| TikTok | TikTok itself suggests 1–4/day; Buffer (11M posts) sees per-post views rise up to 11+/week; TT Calculator (1.9M videos) sees per-post engagement fall ~28% at 4+/day; posting bursts can trip spam filters. | **4/day**, 6 h apart |
| YouTube long-form | Weekly compilation, numbered: `Compilation #N`, **under 15 min** (unverified channels cannot upload longer videos). | **1/week** |

The same video goes to both platforms at the same moment (cross-posting is normal; each
platform ranks it on its own audience). 3 strong videos > 12 diluted ones.

## When (Singapore time; audience assumed global, US-weighted)

* **07:00 SGT** = 6 pm US Eastern: just before the 7–9 pm evening peak that Buffer found for
  Shorts ("publish before peak").
* **01:00 SGT** = 12 pm US Eastern / 6 pm Central Europe: US lunch + EU evening.
* **13:00 SGT** = US late night / Europe early morning / India–Middle East morning (added Dec 2026).
* **19:00 SGT** = Asia/Australia evening, EU lunch.
* Compilation: **Sunday 22:00 SGT** = Sunday ~9–10 am US Eastern (Buffer: Sunday 10 am is the
  best long-form slot).
* Slots alternate 2D, 3D, 2D, 3D and the pattern flips every day, so each hour sees both kinds.

## Titles and descriptions

* Title: hook first, front-loaded, ≤ 60 characters, no hashtags, only true facts.
* YouTube description: one sentence + a question that invites comments, a keyword line,
  then 5 hashtags with the two template-specific ones first (YouTube shows the first three
  above the title; it ignores all tags past 60, and long lists read as spam).
* TikTok caption: title + question + one keyword hashtag + 4 tags (TikTok search reads captions).
* Calls to action match the video (race → "who were you rooting for?", staged → "which level…",
  cuts → "what should we cut next?").

## Retention: hook, payoff, loop (Dec 2026)

Our own analytics (first 64 posts): a 47 s 2D TikTok kept 64% of viewers at 1 s, 37% at 3 s
and 4% at 30 s; the best YouTube Shorts were the short 16–20 s 3D "A vs B" / "levels" videos
("Pluto vs Sun" 2.2k views). Industry write-ups agree the first 1–3 s decide distribution,
15–30 s is the sweet spot, and since March 2025 every replay counts as a Shorts view.

* **Hook**: motion and sound on frame 1 and a clear premise line; multi-level 3D videos open
  with a 1 s flash-forward of the final level's peak (small "Coming up" label). No "guess the
  ending" style prompts: on-screen text stays editorial so the channel looks professional.
* **Shorter 2D**: pacing targets ~20–35 s instead of 40–58 s; every 2D story must finish
  (videos that would end on a time-out are resampled).
* **Payoff**: clean caption + resolving chord at the exact resolving moment; ≤ ~2 s of tail after it.
* **Loop**: the last 0.45 s cross-fades into frame 1.
* **Titles** tease the ending, never reveal it (outcome facts are withheld from the title model).

## Formats (variety)

Bouncing-ball "escape", "multiplying balls in a container" and ball-battle videos are the
viral genres of the niche (Know Your Meme; vidIQ channel stats). Added Dec 2026, all original:
`escape_spawn` (every escape = 2 new balls), `colour_war` (2–4 colours paint the arena,
countdown, most area wins), `polygon_sides` (every bounce adds a side).

## What to watch (bi-weekly check-in)

* Shorts: viewed vs swiped away, average % viewed, shares. TikTok: completion and rewatch.
* If a template's average views stay in the bottom quartile for 2 weeks, lower its weight.
* Compilation: pick by views (countdown to #1); if YouTube ever shows it rejected for length,
  verify the channel (youtube.com/verify) or keep `max_minutes` under 15.
* YouTube monetisation note: YouTube does not pay "mass-produced / repetitive" content
  (policy renamed "inauthentic content", July 2025). Keep variety high (the uniqueness engine
  does this) and keep the compilations clearly edited (numbered chapters, title cards).
