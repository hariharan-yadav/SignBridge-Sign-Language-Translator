"""Train static + dynamic models from data/ and write reports.
Usage: python train.py [--backend auto|keras|sklearn] [--epochs 60]"""
import argparse
import json
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix, classification_report, accuracy_score

import config as C
from core import dataset
from core.features import augment_static, augment_dynamic, vec_to_points
from core.model import train_model, save_model


def log(msg):
    print(msg, flush=True)


def plot_history(h, kind):
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
    if "loss" in h:
        ax[0].plot(h["loss"], label="train"); 
        if "val_loss" in h: ax[0].plot(h["val_loss"], label="val")
        ax[0].set_title(f"{kind}: loss"); ax[0].legend()
    acc = h.get("val_accuracy", [])
    if "accuracy" in h: ax[1].plot(h["accuracy"], label="train")
    if acc: ax[1].plot(acc, label="val")
    ax[1].set_title(f"{kind}: accuracy"); ax[1].legend()
    fig.tight_layout(); fig.savefig(C.REPORTS_DIR / f"{kind}_curves.png", dpi=110); plt.close(fig)


def plot_cm(cm, labels, kind):
    n = len(labels)
    fig, ax = plt.subplots(figsize=(max(4, 0.55 * n + 2), max(3.5, 0.5 * n + 2)))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(n)); ax.set_yticks(range(n))
    ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=8); ax.set_yticklabels(labels, fontsize=8)
    for i in range(n):
        for j in range(n):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8,
                        color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax.set_xlabel("Predicted"); ax.set_ylabel("True"); ax.set_title(f"{kind} confusion matrix (validation)")
    fig.tight_layout(); fig.savefig(C.REPORTS_DIR / f"{kind}_confusion.png", dpi=110); plt.close(fig)


def run(kind, backend, epochs):
    X, y, labels = dataset.load_all(kind)
    if X is None or len(labels) < 2:
        log(f"[{kind}] skipped: need at least 2 recorded signs (found {len(labels)}).")
        return None
    counts = np.bincount(y)
    strat = y if counts.min() >= 2 else None
    Xtr, Xva, ytr, yva = train_test_split(X, y, test_size=0.2, random_state=42, stratify=strat)
    aug = augment_static if kind == "static" else augment_dynamic
    Xtr, ytr = aug(Xtr, ytr, n_aug=4)
    log(f"[{kind}] {len(labels)} signs: {labels}")
    sm, hist = train_model(kind, Xtr, ytr, Xva, yva, labels, backend, epochs, log)
    pred = sm.predict_proba(Xva).argmax(1)
    acc = accuracy_score(yva, pred)
    log(f"[{kind}] validation accuracy = {acc * 100:.1f}%")
    save_model(sm, acc)
    plot_history(hist, kind)
    plot_cm(confusion_matrix(yva, pred, labels=range(len(labels))), labels, kind)
    rep = classification_report(yva, pred, labels=range(len(labels)), target_names=labels,
                                output_dict=True, zero_division=0)
    return {"accuracy": acc, "labels": labels, "samples": int(len(X)), "backend": sm.backend,
            "per_class": {k: {"precision": round(v["precision"], 3), "recall": round(v["recall"], 3),
                              "f1": round(v["f1-score"], 3)} for k, v in rep.items() if k in labels}}


def build_templates():
    """Representative pose / motion per sign -> used by the Speech-to-Sign animation."""
    tpl = {}
    for kind in ("static", "dynamic"):
        X, y, labels = dataset.load_all(kind)
        if X is None:
            continue
        for i, lab in enumerate(labels):
            S = X[y == i]
            if kind == "static":
                frames = [vec_to_points(S.mean(0))]
            else:
                m = S.mean(0)
                best = S[int(np.argmin(((S - m) ** 2).sum((1, 2))))]
                frames = [vec_to_points(f) for f in best]
            tpl[lab] = {"kind": kind, "frames": frames}
    (C.DATA_DIR / "templates.json").write_text(json.dumps(tpl))
    log(f"[templates] saved animation templates for {len(tpl)} signs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="auto", choices=["auto", "keras", "sklearn"])
    ap.add_argument("--epochs", type=int, default=60)
    a = ap.parse_args()
    metrics = {}
    for k in ("static", "dynamic"):
        r = run(k, a.backend, a.epochs)
        if r:
            metrics[k] = r
    build_templates()
    (C.REPORTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2))
    if not metrics:
        log("[error] Nothing trained. Record at least 2 signs of one type first.")
        sys.exit(1)
    log("[done] training finished")
