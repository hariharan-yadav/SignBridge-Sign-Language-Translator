"""SignBridge - real-time sign language recognition & two-way translation.
Run:  python app.py            (webcam)
      python app.py --simulate (no webcam, scripted fake hands for testing)"""
import argparse
import json
import subprocess
import sys
import time
import webbrowser
from threading import Timer
from flask import Flask, Response, jsonify, request, render_template
import config as C
from core import dataset
from core.model import load_model
from core.predictor import SignPredictor
from core.sentence import SentenceBuilder
from core.translate import Translator
from core.camera import CameraWorker, WebcamSource, SimSource

app = Flask(__name__, template_folder="web/templates", static_folder="web/static")
builder = SentenceBuilder()
translator = Translator()
predictor = SignPredictor(None, None, builder)
worker = None
train = {"proc": None, "started": 0.0, "log": None}


def reload_models():
    predictor.set_models(load_model("static"), load_model("dynamic"))


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


# --------------------------------------------------------------------- pages
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    def gen():
        while True:
            if worker and worker.jpeg:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + worker.jpeg + b"\r\n"
            time.sleep(0.04)
    return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame")


# ----------------------------------------------------------------------- API
@app.route("/api/state")
def state():
    snap = builder.snapshot()
    tr = {l: translator.translate(snap["words"], l) for l in ("en", "hi", "mr")}
    last = {l: translator.translate([snap["last_word"]], l) for l in ("en", "hi", "mr")} if snap["last_word"] else {}
    sos_txt = {l: translator.translate(["sos"], l) for l in ("en", "hi", "mr")}
    sos_txt["en"] = "Emergency! I need help"
    return jsonify({
        "fps": round(worker.fps, 1) if worker else 0, "hands": worker.n_hands if worker else 0,
        "camera_error": worker.error if worker else "no camera",
        "live": predictor.live, "trace": list(predictor.conf_trace)[-80:],
        "history": list(predictor.history)[:15],
        "sentence": snap, "translated": tr, "last_word_tr": last,
        "sos": {"active": builder.sos_active, "id": builder.sos_id, "text": sos_txt},
        "models": {"static": predictor.static.labels if predictor.static else None,
                   "dynamic": predictor.dynamic.labels if predictor.dynamic else None,
                   "backend": (predictor.static or predictor.dynamic).backend if (predictor.static or predictor.dynamic) else None},
        "rec": worker.rec_status() if worker else {"active": False},
    })


@app.route("/api/sentence", methods=["POST"])
def sentence_action():
    j = request.get_json(force=True)
    builder.action(j.get("action"), j.get("word"))
    return jsonify(ok=True)


@app.route("/api/sos/ack", methods=["POST"])
def sos_ack():
    builder.sos_active = False
    return jsonify(ok=True)


@app.route("/api/sos/log", methods=["POST"])
def sos_log():
    with open(C.SOS_LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  SOS triggered\n")
    return jsonify(ok=True)


@app.route("/api/templates")
def templates():
    return jsonify(read(C.DATA_DIR / "templates.json", {}))


@app.route("/api/to_english", methods=["POST"])
def to_english():
    j = request.get_json(force=True)
    return jsonify(words=translator.to_english(j.get("text", ""), j.get("lang", "en")))


@app.route("/api/signs")
def signs():
    return jsonify(signs=dataset.list_signs(), custom=read(C.DATA_DIR / "custom_translations.json", {}))


@app.route("/api/signs/<kind>/<label>", methods=["DELETE"])
def del_sign(kind, label):
    return jsonify(ok=dataset.delete_sign(kind, label))


@app.route("/api/record", methods=["POST"])
def record():
    j = request.get_json(force=True)
    try:
        kind = j.get("kind", "static")
        label = dataset.normalize_label(j.get("label"))
        worker.start_recording(label, kind, min(30, max(3, float(j.get("seconds", 8)))))
        if j.get("hi") or j.get("mr"):
            translator.add_custom(label, j.get("hi", ""), j.get("mr", ""))
        return jsonify(ok=True)
    except Exception as e:
        return jsonify(ok=False, msg=str(e)), 400


@app.route("/api/record/stop", methods=["POST"])
def record_stop():
    worker.stop_recording()
    return jsonify(ok=True)


@app.route("/api/train", methods=["POST"])
def start_train():
    if train["proc"] and train["proc"].poll() is None:
        return jsonify(ok=False, msg="Training already running"), 400
    train["log"] = open(C.TRAIN_LOG, "w", encoding="utf-8")
    train["proc"] = subprocess.Popen([sys.executable, "train.py"] + (["--backend", request.get_json(silent=True).get("backend", "auto")] if request.get_json(silent=True) else []),
                                     cwd=str(C.ROOT), stdout=train["log"], stderr=subprocess.STDOUT)
    train["started"] = time.time()
    return jsonify(ok=True)


@app.route("/api/train/status")
def train_status():
    p = train["proc"]
    running = bool(p and p.poll() is None)
    if p and not running and train.get("reloaded") != train["started"]:
        train["reloaded"] = train["started"]
        reload_models()
    text = C.TRAIN_LOG.read_text(encoding="utf-8", errors="ignore") if C.TRAIN_LOG.exists() else ""
    return jsonify(running=running, log=text.splitlines()[-12:], returncode=None if running or not p else p.returncode)


@app.route("/api/metrics")
def metrics():
    return jsonify(read(C.REPORTS_DIR / "metrics.json", {}))


def main():
    global worker
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--simulate", action="store_true", help="use a scripted fake camera")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    reload_models()
    src = SimSource() if a.simulate else WebcamSource(a.camera)
    worker = CameraWorker(src, predictor)
    worker.start()
    url = f"http://{a.host}:{a.port}"
    print(f"\n  SignBridge running at {url}\n")
    if not a.no_browser:
        Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host=a.host, port=a.port, threaded=True, debug=False)


if __name__ == "__main__":
    main()
