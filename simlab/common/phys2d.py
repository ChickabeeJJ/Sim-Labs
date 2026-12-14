"""Python side of the C ball engine (phys2d.c): compiles it once with gcc (cached by source
hash), then World keeps growable numpy arrays the C step works on in place.

    w = World(gravity=(0, 2400))
    i = w.add(x, y, r, vx=0, vy=0, mass=1)
    w.walls = [(x0, y0, x1, y1, rad), ...]           # capsules; or set_walls(arr, vel=..., e=..., f=...)
    events = w.step(dt, substeps=8)                   # list of (ball, kind 0 wall/1 ball, other, speed)
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

_SRC = Path(__file__).with_name("phys2d.c")
_lib = None


def _load():
    global _lib
    if _lib is not None:
        return _lib
    src = _SRC.read_bytes()
    tag = hashlib.sha1(src).hexdigest()[:12]
    cache = Path(os.environ.get("SIMLAB_CCACHE", Path(tempfile.gettempdir()) / "simlab_c"))
    cache.mkdir(parents=True, exist_ok=True)
    so = cache / f"phys2d_{tag}.so"
    if not so.exists():
        tmp = so.with_suffix(f".{os.getpid()}.so")
        subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", str(tmp), str(_SRC), "-lm"], check=True)
        os.replace(tmp, so)
    lib = ctypes.CDLL(str(so))
    D = ctypes.POINTER(ctypes.c_double)
    I = ctypes.POINTER(ctypes.c_int)
    U = ctypes.POINTER(ctypes.c_ubyte)
    lib.step.restype = ctypes.c_int
    lib.step.argtypes = [ctypes.c_int, D, D, D, D, D, D, D, D, U, ctypes.c_int, D, D,
                         ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int, ctypes.c_int,
                         ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
                         ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, I, D, ctypes.c_int]
    _lib = lib
    return lib


def _p(a, t=ctypes.c_double):
    return a.ctypes.data_as(ctypes.POINTER(t))


class World:
    def __init__(self, gravity=(0.0, 2400.0), e_ball=0.35, mu_ball=0.15, damping=0.02, cap=1024):
        self.g = gravity
        self.e_ball, self.mu_ball, self.damping = e_ball, mu_ball, damping
        self.n = 0
        self._alloc(cap)
        self.set_walls(np.zeros((0, 5)))
        self.ev_min = 60.0
        self.center = (0.0, 0.0, 0.0, 1.0)            # (cx, cy, GM, softening): central attractor
        self.bounds = (-400, -2000, 1480, 2400)       # world box (px); None = unlimited

    def _alloc(self, cap):
        old = getattr(self, "x", None)
        new = {k: np.zeros(cap) for k in ("x", "y", "vx", "vy", "w", "ang", "r", "im")}
        new["active"] = np.zeros(cap, np.uint8)
        if old is not None:
            for k in new:
                new[k][: self.n] = getattr(self, k)[: self.n]
        for k, v in new.items():
            setattr(self, k, v)
        self.cap = cap

    def add(self, x, y, r, vx=0.0, vy=0.0, mass=None):
        """Add one or many balls (array args). mass None = proportional to area; 0 = pinned."""
        x, y, r, vx, vy = (np.atleast_1d(np.asarray(a, np.float64)) for a in (x, y, r, vx, vy))
        k = max(len(x), len(r))
        x, y, r, vx, vy = (np.broadcast_to(a, (k,)) for a in (x, y, r, vx, vy))
        if self.n + k > self.cap:
            self._alloc(max(self.cap * 2, self.n + k + 256))
        s = slice(self.n, self.n + k)
        self.x[s], self.y[s], self.r[s], self.vx[s], self.vy[s] = x, y, r, vx, vy
        self.w[s], self.ang[s] = 0.0, 0.0
        if mass is None:
            self.im[s] = 1.0 / np.maximum(r * r / 64.0, 1e-6)
        else:
            m = np.broadcast_to(np.asarray(mass, np.float64), (k,))
            self.im[s] = np.where(m > 0, 1.0 / np.maximum(m, 1e-9), 0.0)
        self.active[s] = 1
        ids = np.arange(self.n, self.n + k)
        self.n += k
        return ids

    def remove(self, ids):
        self.active[np.atleast_1d(ids)] = 0

    def set_walls(self, caps, vel=None, e=0.4, f=0.1):
        """caps: (m,5) x0 y0 x1 y1 rad. vel: (m,2) wall velocity. e/f: scalar or (m,)."""
        caps = np.asarray(caps, np.float64).reshape(-1, 5)
        m = len(caps)
        seg = np.zeros((m, 7))
        seg[:, :5] = caps
        if vel is not None:
            seg[:, 5:7] = np.asarray(vel, np.float64).reshape(-1, 2)
        sm = np.zeros((m, 2))
        sm[:, 0] = e
        sm[:, 1] = f
        self._seg = np.ascontiguousarray(seg)
        self._segm = np.ascontiguousarray(sm)

    @property
    def nwalls(self):
        return len(self._seg)

    def step(self, dt, substeps=8, iters=4, evmax=4096):
        lib = _load()
        ev = np.zeros(evmax * 3, np.int32)
        evs = np.zeros(evmax)
        k = lib.step(self.n, _p(self.x), _p(self.y), _p(self.vx), _p(self.vy), _p(self.w), _p(self.ang), _p(self.r), _p(self.im),
                     _p(self.active, ctypes.c_ubyte), len(self._seg), _p(self._seg), _p(self._segm),
                     float(self.g[0]), float(self.g[1]), float(dt), int(substeps), int(iters),
                     float(self.center[0]), float(self.center[1]), float(self.center[2]), float(self.center[3]),
                     float(self.e_ball), float(self.mu_ball), float(self.damping), float(self.ev_min),
                     _p(ev, ctypes.c_int), _p(evs), evmax)
        if self.bounds is not None:          # drop balls that left the world (escaped / fell off)
            x0, y0, x1, y1 = self.bounds
            a = self.active[: self.n] > 0
            out = a & ((self.x[: self.n] < x0) | (self.x[: self.n] > x1) | (self.y[: self.n] < y0) | (self.y[: self.n] > y1)
                       | ~np.isfinite(self.x[: self.n]) | ~np.isfinite(self.y[: self.n]))
            self.active[: self.n][out] = 0
        ev = ev[: 3 * k].reshape(-1, 3)
        return [(int(a), int(b), int(c), float(s)) for (a, b, c), s in zip(ev, evs[:k])]

    def alive(self):
        return np.nonzero(self.active[: self.n])[0]


def polyline_caps(pts, rad, closed=False):
    pts = np.asarray(pts, np.float64)
    if closed:
        pts = np.vstack([pts, pts[:1]])
    return np.c_[pts[:-1], pts[1:], np.full(len(pts) - 1, rad)]
