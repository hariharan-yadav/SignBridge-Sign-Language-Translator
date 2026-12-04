"""MediaPipe hand tracking wrapper + skeleton drawing."""
import cv2
import numpy as np
from core.features import build_frame_features

HAND_CONNECTIONS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
                    (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
                    (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


class HandTracker:
    def __init__(self, max_hands=2):
        import mediapipe as mp
        if not hasattr(mp, "solutions"):
            raise RuntimeError(
                "Your MediaPipe version has no 'solutions' API. Install the pinned one:\n"
                "    pip install mediapipe==0.10.14")
        self.hands = mp.solutions.hands.Hands(
            static_image_mode=False, max_num_hands=max_hands,
            min_detection_confidence=0.6, min_tracking_confidence=0.5)

    def process(self, frame_bgr):
        """Returns (feature_vector or None, list of (21,3) raw landmark arrays)."""
        h, w = frame_bgr.shape[:2]
        res = self.hands.process(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
        hands = []
        if res.multi_hand_landmarks:
            for hl in res.multi_hand_landmarks:
                hands.append(np.array([[p.x, p.y, p.z] for p in hl.landmark], dtype=np.float32))
        return build_frame_features(hands, aspect=w / h), hands


def draw_hands(frame, hands, color=(90, 220, 120)):
    h, w = frame.shape[:2]
    for pts in hands:
        px = [(int(p[0] * w), int(p[1] * h)) for p in pts]
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, px[a], px[b], color, 2, cv2.LINE_AA)
        for p in px:
            cv2.circle(frame, p, 4, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, p, 4, color, 1, cv2.LINE_AA)
    return frame
