"""Central configuration for SignBridge."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
STATIC_DIR = DATA_DIR / "static"        # one .npy per static sign   -> (N, 130)
DYNAMIC_DIR = DATA_DIR / "dynamic"      # one .npy per dynamic sign  -> (N, 30, 130)
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "web" / "static" / "reports"
TRAIN_LOG = DATA_DIR / "train.log"
SOS_LOG = DATA_DIR / "sos_log.txt"
for _d in (STATIC_DIR, DYNAMIC_DIR, MODELS_DIR, REPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---- feature layout -------------------------------------------------------
SEQ_LEN = 30            # frames per dynamic window
HAND_DIM = 65           # 21*3 normalised coords + wrist x,y
N_HANDS = 2
FEATURE_DIM = HAND_DIM * N_HANDS   # 130

# ---- recognition behaviour ------------------------------------------------
STATIC_CONF = 0.80      # min smoothed confidence to accept a static sign
VOTE_WINDOW = 8         # frames averaged for smoothing
HOLD_SECONDS = 0.7      # hold a static sign this long to "type" it
REPEAT_SECONDS = 1.6    # keep holding this long to repeat the same sign
DYN_CONF = 0.70        # averaged over the last 3 dynamic predictions
DYN_STRIDE = 4          # run the dynamic model every N frames
DYN_COOLDOWN = 1.5
MOTION_THRESH = 0.035   # motion energy above this => dynamic mode
QUICK_MOTION = 0.03     # short-window motion => don't type static letters
SOS_HOLD_SECONDS = 2.0  # both open palms held this long => SOS

CONTROL_LABELS = {"SPACE", "DELETE", "CLEAR", "SPEAK", "SOS", "IDLE"}
LANGS = {"en": "English", "hi": "हिन्दी (Hindi)", "mr": "मराठी (Marathi)"}
