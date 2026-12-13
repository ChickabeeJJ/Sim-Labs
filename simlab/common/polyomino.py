"""Random partition of a grid into polyomino pieces + their outlines (pure python, testable)."""
import random


def partition(gw, gh, rng=None, sizes=(2, 3, 3, 4, 4, 5)):
    rng = rng or random.Random(0)
    owner = [[-1] * gw for _ in range(gh)]
    pieces = []
    cells = [(x, y) for y in range(gh) for x in range(gw)]
    rng.shuffle(cells)
    for (x, y) in cells:
        if owner[y][x] >= 0:
            continue
        pid = len(pieces)
        want = rng.choice(sizes)
        piece = [(x, y)]
        owner[y][x] = pid
        while len(piece) < want:
            frontier = [(cx + dx, cy + dy) for cx, cy in piece for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if 0 <= cx + dx < gw and 0 <= cy + dy < gh and owner[cy + dy][cx + dx] < 0]
            if not frontier:
                break
            nx, ny = rng.choice(frontier)
            owner[ny][nx] = pid
            piece.append((nx, ny))
        pieces.append(piece)
    # merge single cells into a neighbour when possible (monominoes look like filler)
    for pid, pc in enumerate(pieces):
        if len(pc) == 1:
            x, y = pc[0]
            nb = [owner[y + dy][x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if 0 <= x + dx < gw and 0 <= y + dy < gh and len(pieces[owner[y + dy][x + dx]]) < 5]
            if nb:
                q = rng.choice(nb)
                pieces[q].append((x, y))
                owner[y][x] = q
                pieces[pid] = []
    return [p for p in pieces if p]


def outline(cells):
    """Boundary polygon (CCW, cell units, corners only) of a 4-connected set of unit cells."""
    s = set(cells)
    edges = {}
    for (x, y) in s:
        if (x, y - 1) not in s:
            edges[(x, y)] = (x + 1, y)
        if (x + 1, y) not in s:
            edges[(x + 1, y)] = (x + 1, y + 1)
        if (x, y + 1) not in s:
            edges[(x + 1, y + 1)] = (x, y + 1)
        if (x - 1, y) not in s:
            edges[(x, y + 1)] = (x, y)
    start = min(edges)
    poly, cur = [start], edges[start]
    while cur != start:
        poly.append(cur)
        cur = edges[cur]
    out = []                                         # drop collinear points
    n = len(poly)
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
        if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0]):
            out.append(b)
    return out
