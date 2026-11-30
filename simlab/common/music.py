"""Scales and pitch helpers (no heavy deps, safe to import inside Blender)."""
PENTATONIC = [0, 2, 4, 7, 9]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
LYDIAN = [0, 2, 4, 6, 7, 9, 11]
MINOR_PENT = [0, 3, 5, 7, 10]
SCALES = {"pentatonic": PENTATONIC, "major": MAJOR, "lydian": LYDIAN, "minor_pent": MINOR_PENT}


def scale_freq(step: int, root_hz: float = 220.0, scale: str = "pentatonic") -> float:
    s = SCALES[scale]
    octave, idx = divmod(step, len(s))
    return root_hz * 2 ** (octave + s[idx] / 12)
