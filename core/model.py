"""Model building / training / loading. Keras (TensorFlow) preferred,
scikit-learn MLP as an automatic fallback so the project runs anywhere."""
import json
import numpy as np
from config import MODELS_DIR, FEATURE_DIM, SEQ_LEN
from core.features import flatten_sequence


def keras_available():
    try:
        import tensorflow  # noqa: F401
        return True
    except Exception:
        return False


class SignModel:
    """Uniform wrapper: predict_proba(x) -> (N, n_classes)."""

    def __init__(self, kind, labels, backend, model, meta=None):
        self.kind, self.labels, self.backend, self.model = kind, labels, backend, model
        self.meta = meta or {}

    def predict_proba(self, x):
        x = np.asarray(x, dtype=np.float32)
        if self.backend == "keras":
            return np.asarray(self.model(x, training=False))
        if self.kind == "dynamic":
            x = flatten_sequence(x)
        return self.model.predict_proba(x)


# ------------------------------------------------------------------ building
def _build_keras(kind, n_classes):
    from tensorflow import keras
    L = keras.layers
    if kind == "static":
        m = keras.Sequential([
            L.Input((FEATURE_DIM,)),
            L.Dense(128, activation="relu"), L.BatchNormalization(), L.Dropout(0.3),
            L.Dense(64, activation="relu"), L.Dropout(0.2),
            L.Dense(n_classes, activation="softmax")])
    else:  # 1D-CNN feature extractor + LSTM temporal model
        m = keras.Sequential([
            L.Input((SEQ_LEN, FEATURE_DIM)),
            L.Conv1D(64, 5, padding="same", activation="relu"), L.BatchNormalization(),
            L.MaxPooling1D(2),
            L.Conv1D(96, 3, padding="same", activation="relu"),
            L.LSTM(64), L.Dropout(0.3),
            L.Dense(64, activation="relu"),
            L.Dense(n_classes, activation="softmax")])
    m.compile(optimizer=keras.optimizers.Adam(1e-3),
              loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return m


def train_model(kind, Xtr, ytr, Xva, yva, labels, backend="auto", epochs=60, log=print):
    """Returns (SignModel, history_dict)."""
    if backend == "auto":
        backend = "keras" if keras_available() else "sklearn"
    log(f"[{kind}] backend = {backend}, train={len(Xtr)}, val={len(Xva)}, classes={len(labels)}")
    if backend == "keras":
        from tensorflow import keras
        m = _build_keras(kind, len(labels))
        cb = [keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True,
                                            monitor="val_loss")]
        class _Log(keras.callbacks.Callback):
            def on_epoch_end(self, ep, logs=None):
                log(f"[{kind}] epoch {ep + 1}/{epochs} "
                    f"acc={logs.get('accuracy', 0):.3f} val_acc={logs.get('val_accuracy', 0):.3f}")
        h = m.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=epochs, batch_size=32,
                  verbose=0, callbacks=cb + [_Log()])
        hist = {k: [float(v) for v in vs] for k, vs in h.history.items()}
        return SignModel(kind, labels, "keras", m), hist
    # ---- scikit-learn fallback
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    Xt = flatten_sequence(Xtr) if kind == "dynamic" else Xtr
    mlp = MLPClassifier(hidden_layer_sizes=(160, 80), activation="relu", alpha=1e-3,
                        max_iter=400, early_stopping=True, n_iter_no_change=15,
                        random_state=0)
    clf = make_pipeline(StandardScaler(), mlp)
    clf.fit(Xt, ytr)
    log(f"[{kind}] sklearn MLP trained in {mlp.n_iter_} iterations")
    hist = {"loss": [float(v) for v in mlp.loss_curve_],
            "val_accuracy": [float(v) for v in mlp.validation_scores_]}
    return SignModel(kind, labels, "sklearn", clf), hist


# --------------------------------------------------------------- persistence
def save_model(sm, val_acc):
    meta = {"kind": sm.kind, "labels": sm.labels, "backend": sm.backend,
            "val_accuracy": float(val_acc)}
    if sm.backend == "keras":
        sm.model.save(MODELS_DIR / f"{sm.kind}_model.keras")
    else:
        import joblib
        joblib.dump(sm.model, MODELS_DIR / f"{sm.kind}_model.joblib")
    (MODELS_DIR / f"{sm.kind}_meta.json").write_text(json.dumps(meta, indent=2))


def load_model(kind):
    mp = MODELS_DIR / f"{kind}_meta.json"
    if not mp.exists():
        return None
    meta = json.loads(mp.read_text())
    try:
        if meta["backend"] == "keras":
            from tensorflow import keras
            model = keras.models.load_model(MODELS_DIR / f"{kind}_model.keras")
        else:
            import joblib
            model = joblib.load(MODELS_DIR / f"{kind}_model.joblib")
    except Exception as e:                      # e.g. TF missing / version mismatch
        print(f"[warn] could not load {kind} model ({e}). Re-train from the Teach tab.")
        return None
    return SignModel(kind, meta["labels"], meta["backend"], model, meta)
