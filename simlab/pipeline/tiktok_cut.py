"""TikTok edit of a finished video.

TikTok analytics (Dec 2026) showed that the 40-50 s videos kept only 2-3 % of viewers to the
end, while 15-20 s ones kept 13-23 %, and TikTok pushes videos by completion rate. So the
TikTok copy keeps the hook (start) and the payoff (end) at normal speed and plays the middle
faster (picture and sound together, so every hit still lines up with its sound).
YouTube keeps the full-length original.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

HEAD, TAIL = 4.0, 7.0          # seconds kept at 1x at the start and the end
TARGET = 21.0                  # aim for this total length (26 until 1 Jan 2027: 25-30 s cuts kept 7.5 %, 10-15 s kept 17.5 %)
MAX_SPEED = 2.5
NO_RAMP = {"marble_music", "marble_xylophone", "pokemon_press", "shape_sorter"}     # preserve comedic/musical timing


def _dur(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def _atempo(f):
    parts = []
    while f > 2.0:
        parts.append("atempo=2.0")
        f /= 2.0
    parts.append(f"atempo={f:.4f}")
    return ",".join(parts)


def make(src, dst, template=""):
    """Write the TikTok cut to dst; returns dst, or None when the original is already short enough."""
    d = _dur(src)
    if template in NO_RAMP or d <= TARGET + 2:
        return None
    mid = d - HEAD - TAIL
    f = min(MAX_SPEED, mid / max(1.0, TARGET - HEAD - TAIL))
    if f < 1.15:
        return None
    a, b = HEAD, d - TAIL
    dst = Path(dst)
    tmp = dst.with_suffix("")
    enc = ["-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    parts = [(0, a, 1.0), (a, b, f), (b, d, 1.0)]
    files = []
    for i, (t0, t1, sp) in enumerate(parts):
        seg = Path(f"{tmp}_{i}.mp4")
        vf = f"setpts=PTS/{sp:.4f}" if sp != 1.0 else "null"
        af = _atempo(sp) if sp != 1.0 else "anull"
        # one segment at a time keeps memory small (a single filter graph buffers whole sections)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(src),
                        "-vf", vf, "-af", af] + enc + [str(seg)], check=True)
        files.append(seg)
    lst = Path(f"{tmp}_list.txt")
    lst.write_text("".join(f"file '{x.resolve()}'\n" for x in files))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    "-movflags", "+faststart", str(dst)], check=True)
    for x in files + [lst]:
        x.unlink(missing_ok=True)
    return dst
