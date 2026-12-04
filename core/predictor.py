"""Turns a stream of per-frame features into committed signs."""
import time
from collections import deque
import numpy as np
import config as C
from core.features import motion_energy, split_hands, is_open_palm, hand_present


class SignPredictor:
    def __init__(self, static_model, dynamic_model, builder):
        self.static, self.dynamic, self.builder = static_model, dynamic_model, builder
        self.history = deque(maxlen=60)           # committed events
        self.event_id = 0
        self.conf_trace = deque(maxlen=120)
        self.reset_buffers()
        self.live = {"label": None, "conf": 0.0, "source": None, "moving": False}

    def set_models(self, static_model, dynamic_model):
        self.static, self.dynamic = static_model, dynamic_model
        self.reset_buffers()

    def reset_buffers(self):
        self.votes = deque(maxlen=C.VOTE_WINDOW)
        self.seq = deque(maxlen=C.SEQ_LEN)
        self.dyn_votes = deque(maxlen=3)
        self.hold_label, self.hold_start = None, 0.0
        self.last_commit_label, self.last_commit_t = None, 0.0
        self.released = True
        self.frame_i = 0
        self.dyn_last_t = 0.0
        self.sos_start = None
        self.sos_fired = False

    # ------------------------------------------------------------------
    def _commit(self, label, conf, source, now):
        self.builder.add_label(label)
        self.event_id += 1
        self.history.appendleft({"id": self.event_id, "label": label, "conf": round(float(conf), 2),
                                 "source": source, "t": time.strftime("%H:%M:%S")})
        self.last_commit_label, self.last_commit_t = label, now
        self.hold_label, self.hold_start = None, now
        self.released = False

    def update(self, feat, now=None):
        now = time.monotonic() if now is None else now
        self.frame_i += 1
        live = {"label": None, "conf": 0.0, "source": None, "moving": False}

        if feat is None:                           # hand left the screen
            self.seq.clear(); self.votes.clear()
            self.hold_label = None
            self.released = True
            self.sos_start, self.sos_fired = None, False
            self.live = live
            self.conf_trace.append(0.0)
            return live

        # ---- built-in SOS: both palms open, held
        hands = split_hands(feat)
        if all(hand_present(h) and is_open_palm(h) for h in hands):
            self.sos_start = self.sos_start or now
            live.update(label="SOS?", conf=min(1.0, (now - self.sos_start) / C.SOS_HOLD_SECONDS), source="rule")
            if not self.sos_fired and now - self.sos_start >= C.SOS_HOLD_SECONDS:
                self.sos_fired = True
                self._commit("SOS", 1.0, "rule", now)
            self.live = live
            return live
        self.sos_start, self.sos_fired = None, False

        self.seq.append(feat)
        moving = False
        if len(self.seq) == C.SEQ_LEN and self.dynamic is not None:
            moving = motion_energy(np.stack(self.seq)) > C.MOTION_THRESH
        live["moving"] = moving

        # ---- dynamic path
        if moving:
            self.votes.clear(); self.hold_label = None
            if self.frame_i % C.DYN_STRIDE == 0:
                self.dyn_votes.append(self.dynamic.predict_proba(np.stack(self.seq)[None])[0])
                avg = np.mean(self.dyn_votes, axis=0)
                i = int(avg.argmax())
                lab, conf = self.dynamic.labels[i], float(avg[i])
                live.update(label=lab, conf=conf, source="dynamic", moving=True)
                self._trace(conf)
                agree = len(self.dyn_votes) == 3 and all(int(v.argmax()) == i for v in self.dyn_votes)
                if conf >= C.DYN_CONF and agree and now - self.dyn_last_t > C.DYN_COOLDOWN:
                    self.dyn_last_t = now
                    self._commit(lab, conf, "dynamic", now)
                    self.seq.clear(); self.dyn_votes.clear()
                self.live = live
            else:
                live = dict(self.live) if self.live.get("source") == "dynamic" else live
                live["moving"] = True
                self.live = live
            return self.live

        # ---- a hand that is travelling is not a static letter
        if len(self.seq) >= 8 and motion_energy(np.stack(list(self.seq)[-8:])) > C.QUICK_MOTION:
            self.votes.clear(); self.hold_label = None
            live["moving"] = True
            self.live = live
            return live

        # ---- static path
        if self.static is None:
            self.live = live
            return live
        p = self.static.predict_proba(feat[None])[0]
        self.votes.append(p)
        avg = np.mean(self.votes, axis=0)
        i = int(avg.argmax())
        lab, conf = self.static.labels[i], float(avg[i])
        live.update(label=lab, conf=conf, source="static")
        self._trace(conf)
        if conf >= C.STATIC_CONF and len(self.votes) >= 3:
            if lab != self.hold_label:
                self.hold_label, self.hold_start = lab, now
            held = now - self.hold_start
            live["hold"] = min(1.0, held / C.HOLD_SECONDS)
            repeat_ok = lab != self.last_commit_label or self.released or held >= C.REPEAT_SECONDS
            if held >= C.HOLD_SECONDS and repeat_ok:
                self._commit(lab, conf, "static", now)
        else:
            self.hold_label = None
        self.live = live
        return live

    def _trace(self, v):
        self.conf_trace.append(float(v))
