"""Pure-python 2D impact fracture used for realistic glass/ice breaks (no Blender needed,
so it is unit-testable). A pane is cut into shards around an impact point: dense, small
shards near the hit, long radial wedges further out, like real tempered/float glass."""
import math
import random


def _clip(poly, a, b, c):
    """Keep the part of convex polygon `poly` where a*x + b*y <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp = a * p[0] + b * p[1] - c
        fq = a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if (fp < 0 < fq) or (fq < 0 < fp):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _shared(p, q, a, b, tol=1e-6):
    """Length and midpoint of the overlap of segments pq and ab if they are collinear."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy)
    if L < 1e-9:
        return 0.0, None
    ux, uy = dx / L, dy / L
    for c in (a, b):                                   # both ends on the line pq?
        if abs((c[0] - p[0]) * uy - (c[1] - p[1]) * ux) > tol:
            return 0.0, None
    ta = (a[0] - p[0]) * ux + (a[1] - p[1]) * uy
    tb = (b[0] - p[0]) * ux + (b[1] - p[1]) * uy
    lo, hi = max(0.0, min(ta, tb)), min(L, max(ta, tb))
    if hi - lo <= 1e-5:
        return 0.0, None
    t = (lo + hi) / 2
    return hi - lo, (p[0] + ux * t, p[1] + uy * t)


def radial_shards(width, height, impact, rng=None, spokes=None, ring0=0.022, growth=None):
    """Real impact-break pattern on a pane x in [-w/2, w/2], y in [0, h]:
    straight radial cracks from the hit + partial concentric cracks between them, so the
    shards are small near the impact and become long sharp wedges / triangles outwards.
    Returns [{"poly", "nbrs": {cell_index: midpoint}, "border": bool}]."""
    rng = rng or random.Random(0)
    K = spokes or rng.randint(12, 17)
    growth = growth or rng.uniform(1.38, 1.6)
    ix, iy = impact
    diag = math.hypot(width, height) * 1.5
    base = rng.uniform(0, 2 * math.pi)
    ang = sorted(base + 2 * math.pi * (k + rng.uniform(-0.32, 0.32)) / K for k in range(K))
    radii = [ring0]
    while radii[-1] < diag:
        radii.append(radii[-1] * growth * rng.uniform(0.9, 1.1))
    radii[-1] = diag
    # one point per (spoke, ring), jittered along the spoke; shared by both wedges
    pt = [[(ix + r * (jit := rng.uniform(0.93, 1.07)) * math.cos(a), iy + r * jit * math.sin(a))
           if j < len(radii) - 1 else (ix + r * math.cos(a), iy + r * math.sin(a))
           for j, r in enumerate(radii)] for a in ang]
    polys = []
    for k in range(K):
        k2 = (k + 1) % K
        keep = [0] + [j for j in range(1, len(radii) - 1)
                      if rng.random() < max(0.3, 0.95 - 0.09 * j)] + [len(radii) - 1]
        prev = None
        for j in keep:
            if prev is None:
                polys.append([impact, pt[k][j], pt[k2][j]])
            else:
                quad = [pt[k][prev], pt[k][j], pt[k2][j], pt[k2][prev]]
                if rng.random() < 0.3:                     # some quads split into sharp triangles
                    if rng.random() < 0.5:
                        polys += [[quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]]
                    else:
                        polys += [[quad[0], quad[1], quad[3]], [quad[1], quad[2], quad[3]]]
                else:
                    polys.append(quad)
            prev = j
    rect = [(-width / 2, 0.0, 1.0, 0.0, width / 2), (width / 2, 0.0, -1.0, 0.0, width / 2),
            (0.0, 0.0, 0.0, -1.0, 0.0), (0.0, height, 0.0, 1.0, height)]
    cells = []
    for poly in polys:
        # make CCW, then clip to the pane
        if sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) < 0:
            poly = poly[::-1]
        poly = _clip(poly, 1, 0, width / 2)
        poly = _clip(poly, -1, 0, width / 2) if poly else poly
        poly = _clip(poly, 0, -1, 0.0) if poly else poly
        poly = _clip(poly, 0, 1, height) if poly else poly
        if len(poly) < 3 or area(poly) < 2e-5:
            continue
        cells.append({"poly": poly, "nbrs": {}, "border": False})
    for c in cells:
        n = len(c["poly"])
        for e in range(n):
            p, q = c["poly"][e], c["poly"][(e + 1) % n]
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            if (abs(abs(m[0]) - width / 2) < 1e-7 and abs(p[0] - q[0]) < 1e-7) or \
               ((abs(m[1]) < 1e-7 or abs(m[1] - height) < 1e-7) and abs(p[1] - q[1]) < 1e-7):
                c["border"] = True
    for a in range(len(cells)):
        A = cells[a]["poly"]
        for b in range(a + 1, len(cells)):
            B = cells[b]["poly"]
            best, mid = 0.0, None
            for e in range(len(A)):
                for f in range(len(B)):
                    L, m = _shared(A[e], A[(e + 1) % len(A)], B[f], B[(f + 1) % len(B)])
                    if L > best:
                        best, mid = L, m
            if mid is not None:
                cells[a]["nbrs"][b] = mid
                cells[b]["nbrs"][a] = mid
    return cells


def area(poly):
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))) / 2


def centroid(poly):
    a = cx = cy = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        cr = x0 * y1 - x1 * y0
        a += cr
        cx += (x0 + x1) * cr
        cy += (y0 + y1) * cr
    a *= 0.5
    if abs(a) < 1e-12:
        return sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n
    return cx / (6 * a), cy / (6 * a)
