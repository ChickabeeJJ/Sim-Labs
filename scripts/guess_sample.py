"""Copy the next queued guess video to the branch guess-sample so it can be reviewed (changes no posts).
Usage: python scripts/guess_sample.py"""
import datetime as dt
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from simlab.guess_image import job
from simlab.pipeline import zernio

now = dt.datetime.now(job.TZ)
rec = min((p for p in job.load_state()["posts"] if job.day_time(p["day"]) > now), key=lambda p: p["day"])
post = zernio._req("GET", f"/posts/{rec['post_id']}")[1]
url = post.get("post", post)["mediaItems"][0]["url"]
tmp = Path(tempfile.mkdtemp())
req = urllib.request.Request(url, headers={"User-Agent": "sim-labs-bot/1.0"})
(tmp / "sample.mp4").write_bytes(urllib.request.urlopen(req, timeout=300).read())


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout.strip()


blob = git("hash-object", "-w", str(tmp / "sample.mp4"))
tree = subprocess.run(["git", "mktree"], input=f"100644 blob {blob}\tguess_day{rec['day']:04d}.mp4\n",
                      check=True, capture_output=True, text=True).stdout.strip()
commit = git("-c", "user.name=sim-labs-bot", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
             "commit-tree", tree, "-m", f"guess sample day {rec['day']}")
git("push", "-f", "origin", f"{commit}:refs/heads/guess-sample")
print("sample pushed, day", rec["day"])
