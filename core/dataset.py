"""Reading / writing recorded samples."""
import re
import numpy as np
from config import STATIC_DIR, DYNAMIC_DIR, CONTROL_LABELS

_DIRS = {"static": STATIC_DIR, "dynamic": DYNAMIC_DIR}


def normalize_label(label):
    label = re.sub(r"[^A-Za-z0-9 _-]", "", label or "").strip().replace("_", " ")
    label = re.sub(r"\s+", " ", label)
    if not label:
        raise ValueError("Please enter a name for the sign")
    if label.upper() in CONTROL_LABELS:
        return label.upper()
    if len(label) == 1:
        return label.upper()
    return label.lower()


def _path(kind, label):
    return _DIRS[kind] / (label.replace(" ", "_") + ".npy")


def save_samples(kind, label, arr):
    """Append new samples to an existing sign (so people can 'add more')."""
    label = normalize_label(label)
    p = _path(kind, label)
    arr = np.asarray(arr, dtype=np.float32)
    if p.exists():
        arr = np.concatenate([np.load(p), arr])
    np.save(p, arr)
    return label, len(arr)


def load_all(kind):
    X, y, labels = [], [], []
    for p in sorted(_DIRS[kind].glob("*.npy")):
        a = np.load(p)
        if len(a) == 0:
            continue
        labels.append(p.stem.replace("_", " "))
        X.append(a)
        y.extend([len(labels) - 1] * len(a))
    if not X:
        return None, None, []
    return np.concatenate(X), np.array(y), labels


def list_signs():
    out = []
    for kind, d in _DIRS.items():
        for p in sorted(d.glob("*.npy")):
            out.append({"kind": kind, "label": p.stem.replace("_", " "),
                        "samples": int(np.load(p, mmap_mode="r").shape[0])})
    return out


def delete_sign(kind, label):
    p = _path(kind, label)
    if p.exists():
        p.unlink()
        return True
    return False


def wipe_all():
    for d in _DIRS.values():
        for p in d.glob("*.npy"):
            p.unlink()
