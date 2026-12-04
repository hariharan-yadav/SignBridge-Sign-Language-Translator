"""Deletes all recorded samples, trained models and reports."""
import sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C
from core import dataset
dataset.wipe_all()
for d in (C.MODELS_DIR, C.REPORTS_DIR):
    for p in d.glob("*"):
        p.unlink()
for f in (C.DATA_DIR / "templates.json", C.TRAIN_LOG):
    f.unlink(missing_ok=True)
print("All sample data, models and reports removed.")
