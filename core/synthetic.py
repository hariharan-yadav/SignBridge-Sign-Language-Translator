"""Synthetic hand landmarks. Used ONLY for demo data and for the --simulate mode,
so the whole pipeline can be tested without a webcam. Not real sign language."""
import zlib
import numpy as np

_BASES = [(-0.45, -0.25), (-0.30, -0.90), (-0.05, -1.00), (0.20, -0.95), (0.42, -0.80)]
_ANG = [-50, -8, 0, 6, 14]                      # degrees from 'up'
_SEG = [(0.30, 0.28, 0.25), (0.38, 0.28, 0.24), (0.42, 0.30, 0.25), (0.40, 0.28, 0.23), (0.32, 0.22, 0.20)]


def _hand_coords(curls, rot=0.0):
    pts = np.zeros((21, 3), dtype=np.float32)
    for f in range(5):
        bx, by = _BASES[f]
        idx = 1 + 4 * f
        pts[idx, :2] = (bx, by)
        ang = np.deg2rad(_ANG[f])
        x, y = bx, by
        for j in range(3):
            ang += curls[f] * np.deg2rad(70)
            x += _SEG[f][j] * np.sin(ang)
            y += -_SEG[f][j] * np.cos(ang)
            pts[idx + 1 + j, :2] = (x, y)
    c, s = np.cos(rot), np.sin(rot)
    xy = pts[:, :2] @ np.array([[c, -s], [s, c]]).T
    pts[:, :2] = xy
    return pts


def label_params(label):
    rng = np.random.default_rng(zlib.crc32(label.encode()))
    curls = rng.choice([0.0, 0.35, 0.7, 1.0], size=5)
    if label == "_OPEN":
        curls = np.zeros(5)
    return {"curls": curls, "rot": rng.uniform(-0.3, 0.3),
            "amp": rng.uniform(0.09, 0.17), "fx": rng.choice([0.6, 1.0, 1.5]),
            "fy": rng.choice([0.0, 0.8, 1.2]), "ph": rng.uniform(0, 6.28)}


def raw_hand(label, wrist=(0.5, 0.62), aspect=4 / 3, noise=0.0, rng=None, scale=0.22):
    """(21,3) landmarks in MediaPipe-style normalised image coordinates."""
    p = label_params(label)
    c = _hand_coords(p["curls"] + (rng.normal(0, noise * 0.5, 5) if rng is not None else 0), p["rot"])
    pts = c * scale
    out = np.zeros((21, 3), dtype=np.float32)
    out[:, 0] = wrist[0] + pts[:, 0] / aspect
    out[:, 1] = wrist[1] + pts[:, 1]
    if rng is not None and noise:
        out[:, :2] += rng.normal(0, noise * 0.02, (21, 2)).astype(np.float32)
    return out


def dynamic_wrist(label, i, fps=20.0):
    p = label_params(label)
    t = i / fps
    wx = 0.5 + p["amp"] * np.sin(2 * np.pi * p["fx"] * t + p["ph"])
    wy = 0.55 + p["amp"] * 0.7 * np.sin(2 * np.pi * p["fy"] * t) if p["fy"] else 0.55
    return (float(wx), float(wy))
