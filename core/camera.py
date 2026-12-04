"""Camera thread: capture -> track -> (recognise | record) -> annotated MJPEG frames."""
import threading
import time
from collections import deque
import cv2
import numpy as np
import config as C
from core.landmarks import HandTracker, draw_hands
from core import dataset, synthetic
from core.features import build_frame_features


class WebcamSource:
    def __init__(self, index=0):
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open camera {index}. Try --camera 1, or close other apps using it.")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.tracker = HandTracker()

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None, None, []
        frame = cv2.flip(frame, 1)               # mirror view
        feat, hands = self.tracker.process(frame)
        return frame, feat, hands


class SimSource:
    """Scripted fake hands (for testing without a webcam)."""
    SCRIPT = [("static", "A", 2.2), ("none", "", 0.6), ("static", "B", 2.2), ("none", "", 0.6),
              ("static", "C", 2.2), ("none", "", 0.6), ("static", "SPACE", 2.2), ("none", "", 0.6),
              ("dyn", "hello", 3.0), ("none", "", 0.8), ("dyn", "thank you", 3.0), ("none", "", 0.8),
              ("sos", "", 3.0), ("none", "", 1.0)]

    def __init__(self, fps=20):
        self.fps, self.i, self.rng = fps, 0, np.random.default_rng(1)
        self.t0 = time.monotonic()

    def read(self):
        time.sleep(1 / self.fps)
        self.i += 1
        total = sum(d for *_, d in self.SCRIPT)
        t = (time.monotonic() - self.t0) % total
        kind, label, local = "none", "", 0.0
        for k, l, d in self.SCRIPT:
            if t < d:
                kind, label, local = k, l, t
                break
            t -= d
        frame = np.full((480, 640, 3), 28, np.uint8)
        cv2.putText(frame, f"SIMULATED CAMERA: {kind} {label}", (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (160, 160, 160), 1)
        hands = []
        if kind == "static":
            hands = [synthetic.raw_hand(label, noise=0.2, rng=self.rng)]
        elif kind == "dyn":
            hands = [synthetic.raw_hand(label, wrist=synthetic.dynamic_wrist(label, int(local * self.fps)), noise=0.2, rng=self.rng)]
        elif kind == "sos":
            hands = [synthetic.raw_hand("_OPEN", wrist=(0.3, 0.62)), synthetic.raw_hand("_OPEN", wrist=(0.7, 0.62))]
        return frame, build_frame_features(hands, 4 / 3), hands


class CameraWorker(threading.Thread):
    def __init__(self, source, predictor):
        super().__init__(daemon=True)
        self.source, self.predictor = source, predictor
        self.lock = threading.Lock()
        self.jpeg = None
        self.fps, self.n_hands = 0.0, 0
        self.error = None
        self.rec = None                          # recording session dict
        self.rec_result = None
        self.running = True

    # ---------------------------------------------------------- recording
    def start_recording(self, label, kind, seconds, countdown=3):
        label = dataset.normalize_label(label)
        with self.lock:
            if self.rec:
                raise RuntimeError("Already recording")
            self.rec = {"label": label, "kind": kind, "seconds": float(seconds),
                        "t0": time.monotonic() + countdown, "samples": [], "window": deque(maxlen=C.SEQ_LEN),
                        "stride": 0}
            self.rec_result = None

    def stop_recording(self):
        with self.lock:
            if self.rec:
                self.rec["t0"] = min(self.rec["t0"], time.monotonic()) - self.rec["seconds"]

    def _rec_step(self, feat, now):
        r = self.rec
        if now < r["t0"] or feat is None:
            if feat is None:
                r["window"].clear()
            return
        if r["kind"] == "static":
            r["stride"] += 1
            if r["stride"] % 2 == 0:
                r["samples"].append(feat)
        else:
            r["window"].append(feat)
            r["stride"] += 1
            if len(r["window"]) == C.SEQ_LEN and r["stride"] % 3 == 0:
                r["samples"].append(np.stack(r["window"]))

    def _rec_finish(self):
        r, self.rec = self.rec, None
        if len(r["samples"]) < 5:
            self.rec_result = {"ok": False, "msg": f"Only {len(r['samples'])} usable samples. Keep your hand clearly in view and try again."}
            return
        label, total = dataset.save_samples(r["kind"], r["label"], np.stack(r["samples"]))
        self.rec_result = {"ok": True, "label": label, "added": len(r["samples"]), "total": total,
                           "msg": f"Saved {len(r['samples'])} samples for '{label}' (total {total}). Press Train."}

    def rec_status(self):
        with self.lock:
            r = self.rec
            if not r:
                return {"active": False, "result": self.rec_result}
            now = time.monotonic()
            return {"active": True, "label": r["label"], "kind": r["kind"],
                    "countdown": max(0.0, r["t0"] - now),
                    "progress": min(1.0, max(0.0, (now - r["t0"]) / r["seconds"])),
                    "samples": len(r["samples"]), "result": None}

    # --------------------------------------------------------------- loop
    def run(self):
        last = time.monotonic()
        while self.running:
            try:
                frame, feat, hands = self.source.read()
            except Exception as e:
                self.error = str(e)
                time.sleep(0.5)
                continue
            if frame is None:
                time.sleep(0.02)
                continue
            now = time.monotonic()
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / max(now - last, 1e-3))
            last = now
            self.n_hands = len(hands)
            with self.lock:
                recording = self.rec is not None
                if recording:
                    self._rec_step(feat, now)
                    if now - self.rec["t0"] >= self.rec["seconds"]:
                        self._rec_finish()
                        recording = False
            if not recording:
                self.predictor.update(feat, now)
            self._annotate(frame, hands)
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if ok:
                self.jpeg = buf.tobytes()

    def _annotate(self, frame, hands):
        draw_hands(frame, hands)
        h, w = frame.shape[:2]
        st = self.rec_status()
        if st["active"]:
            if st["countdown"] > 0:
                txt, col = f"Get ready... {st['countdown']:.0f}", (0, 200, 255)
            else:
                txt, col = f"REC '{st['label']}'  {st['samples']} samples", (60, 60, 255)
                cv2.circle(frame, (24, 30), 8, (0, 0, 255), -1)
            cv2.putText(frame, txt, (42, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.75, col, 2, cv2.LINE_AA)
            cv2.rectangle(frame, (0, h - 8), (int(w * st["progress"]), h), (60, 60, 255), -1)
        else:
            lv = self.predictor.live
            if lv.get("label"):
                cv2.rectangle(frame, (0, h - 44), (w, h), (0, 0, 0), -1)
                cv2.putText(frame, f"{lv['label']}  {lv['conf'] * 100:.0f}%", (12, h - 14),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (120, 255, 150), 2, cv2.LINE_AA)
