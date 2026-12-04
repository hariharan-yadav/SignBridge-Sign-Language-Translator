"""Creates SYNTHETIC demo data so you can smoke-test the whole pipeline without a webcam.
WARNING: these are fake hand shapes, not real signs. Run tools/reset_data.py before recording real data."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from core import synthetic, dataset
from core.features import build_frame_features

rng = np.random.default_rng(0)
A = 4 / 3
for lab in ["A", "B", "C", "D", "E", "SPACE"]:
    X = [build_frame_features([synthetic.raw_hand(lab, wrist=(rng.uniform(.35, .65), rng.uniform(.5, .7)), noise=0.3, rng=rng)], A) for _ in range(120)]
    dataset.save_samples("static", lab, np.stack(X))
for lab in ["hello", "thank you", "yes"]:
    S = []
    for _ in range(100):
        o = rng.integers(0, 200)
        S.append(np.stack([build_frame_features([synthetic.raw_hand(lab, wrist=synthetic.dynamic_wrist(lab, o + i), noise=0.3, rng=rng)], A) for i in range(30)]))
    dataset.save_samples("dynamic", lab, np.stack(S))
print("Demo data created. Now run: python train.py")
