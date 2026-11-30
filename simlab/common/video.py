"""ffmpeg helpers: stream raw frames in, mux audio, make a thumbnail."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np


class VideoWriter:
    def __init__(self, path, w, h, fps, crf=18, preset="medium"):
        self.path = str(path)
        self.proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
             "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
             "-profile:v", "high", "-movflags", "+faststart", self.path],
            stdin=subprocess.PIPE)
        self.frames = 0

    def write(self, frame_u8: np.ndarray):
        self.proc.stdin.write(np.ascontiguousarray(frame_u8).tobytes())
        self.frames += 1

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise RuntimeError("ffmpeg encode failed")


def mux(video_path, wav_path, out_path):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path), "-i", str(wav_path),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                    "-movflags", "+faststart", str(out_path)], check=True)


def thumbnail(video_path, out_jpg, at_seconds):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at_seconds:.2f}", "-i", str(video_path),
                    "-frames:v", "1", "-q:v", "2", str(out_jpg)], check=True)


def probe(video_path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                          "-of", "json", str(video_path)], capture_output=True, text=True, check=True).stdout
    import json
    return json.loads(out)


def contact_sheet(video_path, out_png, n=8, cols=4, width=270):
    """Grid of frames for quick visual QA."""
    info = probe(video_path)
    dur = float(info["format"]["duration"])
    rows = (n + cols - 1) // cols
    fps = n / max(dur, 0.1)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path), "-vf",
                    f"fps={fps:.5f},scale={width}:-1,tile={cols}x{rows}", "-frames:v", "1", str(out_png)], check=True)
    return Path(out_png)
