"""Read-only: where viewers are, when views arrive, and whether both accounts are healthy.
Usage: python scripts/audience_probe.py"""
import collections
import json
import urllib.parse

from simlab.pipeline import zernio

CFG = json.load(open("config.json"))
ACC = CFG["accounts"]


def show(name, path, n=1800):
    try:
        st, r = zernio._req("GET", path, retries=1)
        print("==", name, st, json.dumps(r)[:n])
        return r
    except Exception as e:
        print("==", name, "ERR", str(e)[:250])


def main():
    yt, tt = ACC["youtube"], ACC["tiktok"]
    for n, a in ACC.items():
        show(f"health {n}", f"/accounts/{a}/health", 1500)
    for b in ("country", "deviceType"):
        show(f"yt {b}", f"/analytics/youtube/demographics?accountId={yt}&breakdown={b}")
    show("tt insights", f"/analytics/tiktok/account-insights?accountId={tt}")
    for n, a in ACC.items():
        show(f"best-time {n}", f"/analytics/best-time?accountId={a}", 5000)
    c, page = collections.Counter(), 1
    while page <= 4:
        q = {"limit": 40, "page": page, "accountId": tt, "view": "full", "source": "all"}
        _, r = zernio._req("GET", "/analytics?" + urllib.parse.urlencode(q))
        for p in r.get("posts", []):
            a = p.get("analytics") or {}
            m = a.get("audienceCountries") or {}
            items = m.items() if isinstance(m, dict) else [(x.get("country"), x.get("percentage") or x.get("value") or 0) for x in m]
            for k, v in items:
                c[k] += float(v or 0) * (a.get("views") or 0)
        if page >= r.get("pagination", {}).get("pages", 1):
            break
        page += 1
    t = sum(c.values()) or 1
    print("== tt countries by views", [(k, round(100 * v / t, 1)) for k, v in c.most_common(15)])


if __name__ == "__main__":
    main()
