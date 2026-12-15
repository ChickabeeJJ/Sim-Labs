"""Song data + the bounce planner shared by marble_music (2D) and marble_xylophone (3D).
Pure Python/numpy (no cv2, no bpy)."""
import math

import numpy as np

G = 2400.0
MAX_GAP = 1.1      # s, longest flight between two hits
MAX_RISE = 140.0   # px, highest the ball may rise above the bar it bounced off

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
    "canon": ("Canon in D", "Pachelbel", 84, [
        (78, 2), (76, 2), (74, 2), (73, 2), (71, 2), (69, 2), (71, 2), (73, 2),
        (74, 2), (73, 2), (71, 2), (69, 2), (67, 2), (66, 2), (67, 2), (64, 2),
        (62, .5), (66, .5), (69, .5), (67, .5), (66, .5), (62, .5), (66, .5), (64, .5),
        (62, .5), (59, .5), (62, .5), (69, .5), (67, .5), (71, .5), (69, .5), (67, .5)]),
    "entertainer": ("The Entertainer", "Scott Joplin", 92, [
        (62, .25), (63, .25), (64, .25), (72, .5), (64, .25), (72, .5), (64, .25), (72, 1.25),
        (72, .25), (74, .25), (75, .25), (76, .25), (72, .25), (74, .25), (76, .5), (71, .25), (74, .5), (72, 1.5),
        (62, .25), (63, .25), (64, .25), (72, .5), (64, .25), (72, .5), (64, .25), (72, 1.25),
        (69, .25), (67, .25), (66, .25), (69, .25), (72, .25), (76, .5), (74, .25), (72, .25), (69, .25), (74, 1.5)]),
    "toccata": ("Toccata and Fugue in D minor", "J. S. Bach", 60, [
        (81, .25), (79, .25), (81, 1.5), (79, .25), (77, .25), (76, .25), (74, .25), (73, 1), (74, 2),
        (69, .25), (67, .25), (69, 1.5), (67, .25), (65, .25), (64, .25), (62, .25), (61, 1), (62, 2),
        (57, .25), (55, .25), (57, 1.5), (55, .25), (53, .25), (52, .25), (50, .25), (49, 1), (50, 2)]),
    "nachtmusik": ("Eine kleine Nachtmusik", "Mozart", 120, [
        (67, 1), (62, .5), (67, 1), (62, .5), (67, .5), (62, .5), (67, .5), (71, .5), (74, 2),
        (72, 1), (69, .5), (72, 1), (69, .5), (72, .5), (69, .5), (66, .5), (69, .5), (62, 2),
        (67, .5), (67, 1.5), (71, .5), (69, .5), (67, .5), (67, .5), (66, .5), (66, 1.5),
        (69, .5), (72, .5), (66, .5), (69, .5), (67, 2)]),
    "minuet": ("Minuet in G", "Petzold (Bach notebook)", 132, [
        (74, 1), (67, .5), (69, .5), (71, .5), (72, .5), (74, 1), (67, 1), (67, 1),
        (76, 1), (72, .5), (74, .5), (76, .5), (78, .5), (79, 1), (67, 1), (67, 1),
        (72, 1), (74, .5), (72, .5), (71, .5), (69, .5), (71, 1), (72, .5), (71, .5), (69, .5), (67, .5),
        (66, 1), (67, .5), (69, .5), (71, .5), (67, .5), (69, 3)]),
    "can_can": ("Can-Can (Galop Infernal)", "Offenbach", 150, [
        (60, 1), (62, .5), (65, .5), (64, .5), (62, .5), (67, 1), (67, 1), (67, .5), (69, .5), (64, .5), (65, .5),
        (62, 1), (62, 1), (62, .5), (65, .5), (64, .5), (62, .5), (60, .5), (72, .5), (71, .5), (69, .5),
        (67, .5), (65, .5), (64, .5), (62, .5), (60, 1), (62, .5), (65, .5), (64, .5), (62, .5), (67, 1), (67, 1),
        (67, .5), (69, .5), (64, .5), (65, .5), (62, 1), (62, 1), (62, .5), (67, .5), (64, .5), (62, .5), (60, 2)]),
    "carol_bells": ("Carol of the Bells", "Leontovych", 140, [
        (70, 1), (69, .5), (70, .5), (67, 1), (70, 1), (69, .5), (70, .5), (67, 1),
        (70, 1), (69, .5), (70, .5), (67, 1), (70, 1), (69, .5), (70, .5), (67, 1),
        (74, 1), (72, .5), (74, .5), (70, 1), (74, 1), (72, .5), (74, .5), (70, 1),
        (74, 1), (72, .5), (74, .5), (70, 1), (74, 1), (72, .5), (74, .5), (70, 1),
        (70, 1), (69, .5), (70, .5), (67, 1), (70, 1), (69, .5), (70, .5), (67, 2)]),
    "alla_turca": ("Rondo alla Turca", "Mozart", 120, [
        (71, .25), (69, .25), (68, .25), (69, .25), (72, 1), (74, .25), (72, .25), (71, .25), (72, .25), (76, 1),
        (77, .25), (76, .25), (75, .25), (76, .25), (83, .25), (81, .25), (80, .25), (81, .25),
        (83, .25), (81, .25), (80, .25), (81, .25), (84, 2),
        (71, .25), (69, .25), (68, .25), (69, .25), (72, 1), (74, .25), (72, .25), (71, .25), (72, .25), (76, 1),
        (77, .25), (76, .25), (75, .25), (76, .25), (83, .25), (81, .25), (80, .25), (81, .25),
        (83, .25), (81, .25), (80, .25), (81, .25), (84, 2)]),
}


# ---------------------------------------------------------------- song bank on disk
# songs/<key>.json : {"name", "composer", "bpm", "license", "notes": [[midi, beats], ...]}
# songs/<key>.mid  : a MIDI file; its top line (highest note at each onset) becomes the melody.
# Every file found is added to SONGS, so the bi-weekly review (or anyone) can add songs by
# dropping files in songs/ - no code change needed.
SONG_DIR = __import__("pathlib").Path(__file__).resolve().parents[2] / "songs"


def _read_midi(path, max_notes=160):
    """Tiny standard-MIDI-file reader (formats 0/1): returns (bpm, [[midi, beats], ...])."""
    import struct
    data = path.read_bytes()
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    _, ntrk, div = struct.unpack(">HHH", data[8:14])
    pos, onsets, tempo = 14, {}, None
    for _ in range(ntrk):
        if data[pos:pos + 4] != b"MTrk":
            break
        ln = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        i, end, tick, run = pos + 8, pos + 8 + ln, 0, None
        while i < end:
            dv = 0
            while True:
                b_ = data[i]; i += 1
                dv = (dv << 7) | (b_ & 0x7F)
                if b_ < 0x80:
                    break
            tick += dv
            st = data[i]
            if st < 0x80:
                st = run
            else:
                i += 1
            if st == 0xFF:
                typ = data[i]; i += 1
                ml = 0
                while True:
                    b_ = data[i]; i += 1
                    ml = (ml << 7) | (b_ & 0x7F)
                    if b_ < 0x80:
                        break
                if typ == 0x51 and tempo is None:
                    tempo = int.from_bytes(data[i:i + 3], "big")
                i += ml
                continue
            if st in (0xF0, 0xF7):
                ml = 0
                while True:
                    b_ = data[i]; i += 1
                    ml = (ml << 7) | (b_ & 0x7F)
                    if b_ < 0x80:
                        break
                i += ml
                continue
            run = st
            hi = st & 0xF0
            if hi in (0xC0, 0xD0):
                i += 1
                continue
            a1, a2 = data[i], data[i + 1]
            i += 2
            if hi == 0x90 and a2 > 0 and (st & 0x0F) != 9:          # note on (not drums)
                q = round(tick / (div / 4))                         # snap to 16ths
                onsets[q] = max(onsets.get(q, 0), a1)
        pos = end
    if not onsets:
        raise ValueError("no notes")
    ks = sorted(onsets)[:max_notes + 1]
    notes = [[onsets[k], max(0.25, (ks[j + 1] - k) / 4)] for j, k in enumerate(ks[:-1])] + [[onsets[ks[-1]], 2.0]]
    notes = [[m, min(b, 4.0)] for m, b in notes]
    while min(m for m, _ in notes) < 48:                            # keep it in the bars' range
        notes = [[m + 12, b] for m, b in notes]
    while max(m for m, _ in notes) > 91:
        notes = [[m - 12, b] for m, b in notes]
    bpm = round(60_000_000 / tempo) if tempo else 120
    return bpm, notes


def _load_bank():
    if not SONG_DIR.exists():
        return
    import json as _json
    for f in sorted(SONG_DIR.iterdir()):
        try:
            if f.suffix == ".json":
                d = _json.loads(f.read_text())
                SONGS.setdefault(f.stem, (d["name"], d.get("composer", ""), float(d["bpm"]), [tuple(x) for x in d["notes"]]))
            elif f.suffix in (".mid", ".midi"):
                bpm, notes = _read_midi(f)
                SONGS.setdefault(f.stem, (f.stem.replace("_", " ").title(), "", float(bpm), [tuple(x) for x in notes]))
        except Exception as e:  # a bad file never breaks the robot
            print("song skipped:", f.name, repr(e)[:120])


_load_bank()


def is_original(key):
    return "SIM LABZ" in SONGS[key][1]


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
            # a held note longer than MAX_GAP is shortened: the bar keeps ringing, but the ball never
            # has to spend 2-3 s in the air (that forced huge, unnatural lobs high above the tower)
            t += min(b * sp, MAX_GAP)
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
            # never lob the ball more than MAX_RISE above the bar it just left
            dy = max(dy, 0.5 * G * dt * dt - math.sqrt(2 * G * MAX_RISE) * dt)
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


