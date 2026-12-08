"""Minimal Zernio REST client (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request

BASE = "https://zernio.com/api/v1"


class ZernioError(RuntimeError):
    pass


def _key():
    k = os.environ.get("ZERNIO_API_KEY", "").strip()
    if not k:
        raise ZernioError("ZERNIO_API_KEY is not set")
    return k


def _req(method, path, body=None, headers=None, retries=4):
    data = None if body is None else json.dumps(body).encode()
    h = {"Authorization": f"Bearer {_key()}", "Content-Type": "application/json", "User-Agent": "sim-labs-bot/1.0"}
    h.update(headers or {})
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                txt = r.read().decode() or "{}"
                return r.status, json.loads(txt)
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")
            last = f"HTTP {e.code} {path}: {txt[:800]}"
            if e.code in (409,):
                return e.code, json.loads(txt or "{}") if txt.startswith("{") else {"raw": txt}
            if e.code < 500 and e.code != 429:
                raise ZernioError(last)
        except Exception as e:  # network hiccup
            last = repr(e)
        time.sleep(4 * (attempt + 1))
    raise ZernioError(last or "request failed")


def upload(path, content_type):
    size = os.path.getsize(path)
    _, pre = _req("POST", "/media/presign", {"filename": os.path.basename(path), "contentType": content_type, "size": size})
    with open(path, "rb") as f:
        blob = f.read()
    for attempt in range(4):
        req = urllib.request.Request(pre["uploadUrl"], data=blob, method="PUT", headers={"Content-Type": content_type})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                if r.status in (200, 201, 204):
                    return pre["publicUrl"]
        except Exception as e:
            err = e
        time.sleep(5 * (attempt + 1))
    raise ZernioError(f"upload failed: {err!r}")


def schedule_post(*, slot_key, when_local_iso, timezone, video_url, thumb_url, youtube, tiktok, cfg):
    """Create one scheduled post (YouTube always, TikTok when requested)."""
    platforms = [{
        "platform": "youtube", "accountId": cfg["accounts"]["youtube"],
        "platformSpecificData": {"title": youtube["title"][:100], "visibility": cfg["youtube"]["visibility"],
                                 "madeForKids": False, "containsSyntheticMedia": False,
                                 "categoryId": cfg["youtube"]["categoryId"]},
        "customContent": youtube["description"],
    }] if youtube else []
    if not youtube and not tiktok:
        raise ZernioError("slot has no platform")
    body = {
        "content": youtube["description"] if youtube else tiktok["caption"],
        "mediaItems": [{"type": "video", "url": video_url, **({"thumbnail": thumb_url} if thumb_url else {})}],
        "platforms": platforms,
        "scheduledFor": when_local_iso,
        "timezone": timezone,
        "tags": ["sim-labs", slot_key],
    }
    if tiktok:
        platforms.append({"platform": "tiktok", "accountId": cfg["accounts"]["tiktok"], "customContent": tiktok["caption"]})
        body["tiktokSettings"] = {"privacy_level": "PUBLIC_TO_EVERYONE", "allow_comment": True, "allow_duet": True,
                                  "allow_stitch": True, "content_preview_confirmed": True,
                                  "express_consent_given": True, "video_cover_timestamp_ms": tiktok.get("cover_ms", 1000)}
    idem = hashlib.sha256(f"sim-labs:{slot_key}".encode()).hexdigest()[:32]
    status, res = _req("POST", "/posts", body, headers={"Idempotency-Key": idem})
    post = res.get("post", res)
    return {"status": status, "post_id": post.get("_id") or post.get("id"), "raw_status": post.get("status")}


def list_accounts():
    return _req("GET", "/accounts")[1]
