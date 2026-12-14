"""Song data + the bounce planner shared by marble_music (2D) and marble_xylophone (3D).
Pure Python/numpy (no cv2, no bpy)."""
import math

import numpy as np

G = 2400.0

SONGS = {
    "ode_to_joy": ("Ode to Joy", "Beethoven", 132, [
        (64, 1), (64, 1), (65, 1), (67, 1), (67, 1), (65, 1), (64, 1), (62, 1), (60, 1), (60, 1), (62, 1), (64, 1), (64, 1.5), (62, .5), (62, 2),
        (64, 1), (64, 1), (65, 1), (67, 1), (67, 1), (65, 1), (64, 1), (62, 1), (60, 1), (60, 1), (62, 1), (64, 1), (62, 1.5), (60, .5), (60, 2),
        (62, 1), (62, 1), (64, 1), (60, 1), (62, 1), (64, .5), (65, .5), (64, 1), (60, 1), (62, 1), (64, .5), (65, .5), (64, 1), (62, 1), (60, 1), (62, 1), (55, 2)]),
    "jingle_bells": ("Jingle Bells", "J. Pierpont", 150, [
        (64, 1), (64, 1), (64, 2), (64, 1), (64, 1), (64, 2), (64, 1), (67, 1), (60, 1.5), (62, .5), (64, 4),
        (65, 1), (65, 1), (65, 1.5), (65, .5), (65, 1), (64, 1), (64, 1), (64, .5), (64, .5), (64, 1), (62, 1), (62, 1), (64, 1), (62, 2), (67, 2),
        (64, 1), (64, 1), (64, 2), (64, 1), (64, 1), (64, 2), (64, 1), (67, 1), (60, 1.5), (62, .5), (64, 4),
        (65, 1), (65, 1), (65, 1.5), (65, .5), (65, 1), (64, 1), (64, 1), (64, .5), (64, .5), (67, 1), (67, 1), (65, 1), (62, 1), (60, 4)]),
    "fur_elise": ("Für Elise", "Beethoven", 70, [
        (76, .5), (75, .5), (76, .5), (75, .5), (76, .5), (71, .5), (74, .5), (72, .5), (69, 1.5), (60, .5), (64, .5), (69, .5), (71, 1.5),
        (64, .5), (68, .5), (71, .5), (72, 1.5), (64, .5),
        (76, .5), (75, .5), (76, .5), (75, .5), (76, .5), (71, .5), (74, .5), (72, .5), (69, 1.5), (60, .5), (64, .5), (69, .5), (71, 1.5),
        (64, .5), (72, .5), (71, .5), (69, 2)]),
    "mountain_king": ("In the Hall of the Mountain King", "Grieg", 120, [
        (59, .5), (61, .5), (62, .5), (64, .5), (66, .5), (62, .5), (66, 1), (65, .5), (61, .5), (65, 1), (64, .5), (60, .5), (64, 1),
        (59, .5), (61, .5), (62, .5), (64, .5), (66, .5), (62, .5), (66, .5), (71, .5), (69, .5), (66, .5), (62, .5), (66, .5), (69, 2)]),
    "twinkle": ("Twinkle Twinkle Little Star", "traditional", 120, [
        (60, 1), (60, 1), (67, 1), (67, 1), (69, 1), (69, 1), (67, 2), (65, 1), (65, 1), (64, 1), (64, 1), (62, 1), (62, 1), (60, 2),
        (67, 1), (67, 1), (65, 1), (65, 1), (64, 1), (64, 1), (62, 2), (67, 1), (67, 1), (65, 1), (65, 1), (64, 1), (64, 1), (62, 2),
        (60, 1), (60, 1), (67, 1), (67, 1), (69, 1), (69, 1), (67, 2), (65, 1), (65, 1), (64, 1), (64, 1), (62, 1), (62, 1), (60, 2)]),
}


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _times(P):
    name, comp, bpm, notes = SONGS[P["song"]]
    spb = 60.0 / bpm
    out, t = [], 0.9
    one = sum(b for _, b in notes) * spb
    reps = 1 if one >= 16 else (2 if one * 1.77 >= 16 else 3)
    for rep in range(reps):
        sp = spb / (1.3 ** rep)                     # every repeat plays faster
        if P["song"] == "mountain_king":
            sp = spb / (1 + 0.35 * rep)
        for k, (m, b) in enumerate(notes):
            if P["song"] == "mountain_king":           # Grieg's accelerando inside each pass too
                sp *= 0.993
            out.append((t, m))
            t += b * sp
    return out, t


def plan(P):
    """Hit points, outgoing velocities and bar angles for the whole song (deterministic)."""
    rng = np.random.default_rng(P["plan_seed"])
    hits, t_end = _times(P)
    p = np.array([540.0, 0.0])
    v = np.array([0.0, 0.0])
    t_prev = 0.0
    # first hit: fall from rest
    pts, vin, vout, bars = [], [], [], []
    dt0 = hits[0][0]
    p_hit = p + v * dt0 + np.array([0, .5 * G * dt0 * dt0])
    v_in = v + np.array([0, G * dt0])
    side = 1
    x_lo, x_hi = 170.0, 910.0
    placed = []
    for i, (t, m) in enumerate(hits):
        if i + 1 < len(hits):
            dt = hits[i + 1][0] - t
        else:
            dt = 0.6
        best = None
        for attempt in range(24):
            if (p_hit[0] + side * 120 > x_hi) or (p_hit[0] - side * 120 < x_lo and side < 0):
                side = -side
            dx = side * rng.uniform(0.6, 1.0) * min(400, 460 * dt + 90)
            if not (x_lo < p_hit[0] + dx < x_hi):
                dx = -dx
            dy = P["drift"] * dt * rng.uniform(0.7, 1.3) + 30
            v_out = np.array([dx / dt, (dy - 0.5 * G * dt * dt) / dt])
            # path must stay clear of every bar placed so far
            ts = np.linspace(0.04, dt - 0.04, 14) if dt > 0.1 else np.array([dt / 2])
            path = p_hit + v_out * ts[:, None] + np.c_[np.zeros(len(ts)), .5 * G * ts * ts]
            clear = True
            for (q, ang, _) in placed[-14:]:
                d = path - q
                tx, ty = math.cos(ang), math.sin(ang)
                along = np.clip(d[:, 0] * tx + d[:, 1] * ty, -P["bar_len"] / 2, P["bar_len"] / 2)
                dist = np.hypot(d[:, 0] - along * tx, d[:, 1] - along * ty)
                if (dist < 34).any():
                    clear = False
                    break
            if clear or attempt == 23:
                best = (dx, dy, v_out)
                break
            side = -side if attempt % 2 else side
        dx, dy, v_out = best
        n = v_out - v_in
        n /= (np.linalg.norm(n) + 1e-9)
        ang = math.atan2(n[1], n[0]) + math.pi / 2          # bar runs perpendicular to the impulse
        bar_c = p_hit - n * 20                                # ball (r=12) rests on the bar's face (half-thickness 8)
        placed.append((bar_c, ang, m))
        pts.append(p_hit.copy())
        vin.append(v_in.copy())
        vout.append(v_out.copy())
        p_next = p_hit + v_out * dt + np.array([0, .5 * G * dt * dt])
        v_in = v_out + np.array([0, G * dt])
        p_hit = p_next
        side = -side if rng.random() < 0.75 else side
    return hits, np.array(pts), np.array(vout), placed, t_end


