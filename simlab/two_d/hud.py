"""Shared on-screen text helpers (kept minimal: hook on top, counter below)."""
import math

NAMES = [(1e33, "decillion"), (1e30, "nonillion"), (1e27, "octillion"), (1e24, "septillion"),
         (1e21, "sextillion"), (1e18, "quintillion"), (1e15, "quadrillion"), (1e12, "trillion"),
         (1e9, "billion"), (1e6, "million")]


def big(n) -> str:
    """Human-friendly big number: 65,536 / 4.29 billion / 1.80e40 (works for huge ints)."""
    if n < 1_000_000:
        return f"{int(round(n)):,}"
    lg = math.log10(n)
    for v, name in NAMES:
        k = round(math.log10(v))
        if lg >= k:
            if lg - k >= 3:
                break
            return f"{10 ** (lg - k):.3g} {name}"
    exp = int(math.floor(lg))
    return f"{10 ** (lg - exp):.2f}e{exp}"


def title(c, text, y=300, size=64):
    # wrap to two lines if long
    if len(text) > 26 and " " in text:
        words = text.split()
        best = None
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            score = max(len(a), len(b))
            if best is None or score < best[0]:
                best = (score, a, b)
        c.text(best[1], 540, y - size * 0.6, size)
        c.text(best[2], 540, y + size * 0.6, size)
    else:
        c.text(text, 540, y, size)
