"""Pure-numpy feature engineering (no OpenCV / MediaPipe needed)."""
import numpy as np
from config import HAND_DIM, N_HANDS, FEATURE_DIM, SEQ_LEN

TIPS = (8, 12, 16, 20)
PIPS = (6, 10, 14, 18)


def normalize_hand(pts, aspect=1.0):
    """pts: (21,3) MediaPipe-style landmarks (x,y in 0..1). Returns 65-d vector:
    63 wrist-relative, scale-invariant coords + wrist (x,y)."""
    pts = np.asarray(pts, dtype=np.float32).copy()
    wrist_xy = pts[0, :2].copy()
    pts[:, 0] *= aspect                       # work in 'height' units
    coords = pts - pts[0]
    scale = float(np.max(np.abs(coords))) + 1e-6
    return np.concatenate([(coords / scale).reshape(-1), wrist_xy]).astype(np.float32)


def build_frame_features(hands, aspect=1.0):
    """hands: list of (21,3) arrays. Returns a (130,) vector or None if no hand."""
    if not hands:
        return None
    vecs = [normalize_hand(h, aspect) for h in hands[:N_HANDS]]
    vecs.sort(key=lambda v: v[63])            # left-to-right on the (mirrored) frame
    out = np.zeros(FEATURE_DIM, dtype=np.float32)
    for i, v in enumerate(vecs):
        out[i * HAND_DIM:(i + 1) * HAND_DIM] = v
    return out


def split_hands(vec):
    return np.asarray(vec).reshape(N_HANDS, HAND_DIM)


def hand_present(h):
    return bool(np.any(np.abs(h[:63]) > 1e-6))


def is_open_palm(h):
    """True if all five fingers of the 65-d hand vector look extended."""
    if not hand_present(h):
        return False
    c = h[:63].reshape(21, 3)[:, :2]
    d = lambda i, j: float(np.linalg.norm(c[i] - c[j]))
    for tip, pip in zip(TIPS, PIPS):
        if d(tip, 0) < d(pip, 0) * 1.15:
            return False
    return d(4, 17) > d(3, 17)                # thumb out


def motion_energy(seq):
    """seq: (T,130). Wrist travel + shape change, in ~frame-fraction units."""
    seq = np.asarray(seq)
    wr, sh = [], []
    for k in range(N_HANDS):
        base = k * HAND_DIM
        present = np.any(np.abs(seq[:, base:base + 63]) > 1e-6, axis=1)
        if present.sum() < 3:
            continue
        w = seq[present][:, base + 63:base + 65]
        wr.append(float(np.sqrt(w[:, 0].var() + w[:, 1].var())))
        sh.append(float(seq[present][:, base:base + 63].std(axis=0).mean()))
    if not wr:
        return 0.0
    return float(np.mean(wr) + 0.3 * np.mean(sh))


# ------------------------------------------------------------------ sequences
def resample_sequence(seq, T=SEQ_LEN):
    seq = np.asarray(seq, dtype=np.float32)
    if len(seq) == T:
        return seq
    src = np.linspace(0, 1, len(seq))
    dst = np.linspace(0, 1, T)
    return np.stack([np.interp(dst, src, seq[:, j]) for j in range(seq.shape[1])], 1).astype(np.float32)


def flatten_sequence(X, frames=10):
    """Used by the scikit-learn fallback: (N,30,130) -> (N, frames*130)."""
    idx = np.linspace(0, X.shape[1] - 1, frames).astype(int)
    return X[:, idx, :].reshape(len(X), -1)


# ---------------------------------------------------------------- augmentation
def _rotate(X, theta):
    """Rotate x,y of every hand. X: (..., 130); theta: (N,) or (N,1) per-sample angle."""
    shp = X.shape
    Y = X.reshape(shp[:-1] + (N_HANDS, HAND_DIM)).copy()
    c = Y[..., :63].reshape(shp[:-1] + (N_HANDS, 21, 3))
    th = np.asarray(theta, dtype=np.float32).reshape(
        (shp[0],) + (1,) * (c.ndim - 2))      # broadcast over everything but N
    cs, sn = np.cos(th), np.sin(th)
    x, y = c[..., 0].copy(), c[..., 1].copy()
    c[..., 0] = x * cs - y * sn
    c[..., 1] = x * sn + y * cs
    Y[..., :63] = c.reshape(shp[:-1] + (N_HANDS, 63))
    return Y.reshape(shp)


def _mask(X):
    Y = X.reshape(X.shape[:-1] + (N_HANDS, HAND_DIM))
    return (np.abs(Y[..., :63]).sum(-1, keepdims=True) > 1e-6).astype(np.float32)


def _noise(X, rng, sigma):
    shp = X.shape
    Y = X.reshape(shp[:-1] + (N_HANDS, HAND_DIM)).copy()
    Y[..., :63] += rng.normal(0, sigma, Y[..., :63].shape).astype(np.float32) * _mask(X)
    return Y.reshape(shp)


def augment_static(X, y, n_aug=4, seed=0):
    rng = np.random.default_rng(seed)
    Xs, ys = [X], [y]
    for _ in range(n_aug):
        th = rng.uniform(-0.25, 0.25, size=len(X)).astype(np.float32)
        Xs.append(_noise(_rotate(X, th), rng, 0.02))
        ys.append(y)
    return np.concatenate(Xs), np.concatenate(ys)


def augment_dynamic(X, y, n_aug=4, seed=0):
    rng = np.random.default_rng(seed)
    Xs, ys = [X], [y]
    for _ in range(n_aug):
        th = rng.uniform(-0.2, 0.2, size=len(X)).astype(np.float32)
        A = _noise(_rotate(X, th), rng, 0.015)
        out = np.empty_like(A)
        for i in range(len(A)):               # random time-warp
            keep = int(rng.uniform(0.75, 1.0) * SEQ_LEN)
            s = rng.integers(0, SEQ_LEN - keep + 1)
            out[i] = resample_sequence(A[i, s:s + keep], SEQ_LEN)
        Xs.append(out)
        ys.append(y)
    return np.concatenate(Xs), np.concatenate(ys)


# ------------------------------------------------------- for the animation UI
def vec_to_points(vec, nd=3):
    """130-d vector -> list of {'w':[x,y], 'p':[[x,y]*21]} (only present hands)."""
    out = []
    for h in split_hands(vec):
        if hand_present(h):
            out.append({"w": [round(float(h[63]), nd), round(float(h[64]), nd)],
                        "p": np.round(h[:63].reshape(21, 3)[:, :2], nd).tolist()})
    return out
