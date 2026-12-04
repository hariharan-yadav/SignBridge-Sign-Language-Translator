# 🤟 SignBridge – Real-Time Two-Way Sign Language Recognition & Translation

Deep-learning system built for **Avishkar**. A webcam reads hand gestures (MediaPipe landmarks → neural networks), builds sentences, translates them to **English / Hindi / Marathi** and speaks them aloud. It also works in reverse: **speech → animated sign**.

## What makes it different
| Feature | Where |
|---|---|
| Two-way: Sign→Text/Speech **and** Speech→Sign animation | tabs 1 & 2 |
| **Teach-your-own-sign**: record a new sign in-app, retrain in about a minute (ISL, ASL, local signs) | tab 3 |
| Multilingual output (EN/HI/MR) + text-to-speech | language dropdown |
| Smart sentence builder: letters → words, auto-complete, auto-correct, capitalisation and punctuation | tab 1 |
| 🚨 **SOS**: hold both open palms for 2 s → full-screen alert, siren, spoken message, log file | automatic |
| Live dashboard: FPS, confidence trace, history, accuracy + confusion matrix | tab 4 |

## 1. Install (once)
Use **Python 3.10 or 3.11** (3.9–3.12 work). Open a terminal in this folder:

```bash
python -m venv venv
# Windows:        venv\Scripts\activate
# Mac / Linux:    source venv/bin/activate
pip install -r requirements.txt
```
Notes
* `mediapipe==0.10.14` is pinned on purpose: newer versions removed the API this project uses.
* If `tensorflow` fails to install, delete that line from `requirements.txt` and install the rest. The project **automatically falls back to scikit-learn** neural networks (TensorFlow/Keras is used when present).
* Use **Google Chrome or Edge** for the browser UI (speech recognition needs it).

## 2. Run
```bash
python app.py
```
The browser opens at http://127.0.0.1:5000. (Windows: double-click `run.bat`.)
Camera not found? Try `python app.py --camera 1`. No webcam at all? `python app.py --simulate` plays scripted fake hands.

## 3. Build your own dataset (≈10 minutes) – this is the key step
No public dataset is bundled, so you teach the system. Open the **Teach a Sign** tab:

1. Type a sign name, e.g. `A`, `B`, `hello`, `water`.
2. **Static** = a held pose (letters, simple words). **Dynamic** = a movement (e.g. wave for “hello”).
3. Press **● Record**. After a 3-second countdown, record for 8 s (the video shows a red bar).
   * Static: hold the pose and slowly tilt/move your hand a little and change distance.
   * Dynamic: repeat the gesture continuously.
4. Optionally type the Hindi / Marathi meaning so translation works for your custom word.
5. Record at least **2 signs** (more is better). Suggested set: letters `A B C D E`, control gestures `SPACE`, `DELETE`, `SPEAK`, and words `hello`, `thank you`, `yes`, `no`, `help`. Optional: a relaxed hand named `IDLE` (never typed, reduces false positives).
6. Record each sign 2 times (different lighting/angle/distance) for much better accuracy.
7. Press **⚙ Train model**. When the log says *done*, the model is live immediately.

Reserved names: `SPACE`, `DELETE`, `CLEAR`, `SPEAK`, `SOS`, `IDLE`. Single letters become letters of a word; longer names become whole words.

Command-line alternatives: `python train.py` (train) · `python train.py --backend sklearn` (force fallback).

## 4. Using it
* **Sign → Text/Speech:** hold a sign ~0.7 s to “type” it. Spell with letters, make the `SPACE` gesture (or click Space), pick auto-complete chips, then 🔊 Speak or make the `SPEAK` gesture. Tick *Auto-speak words* to speak each word instantly. Switch language in the header.
* **Speech → Sign:** tab 2 → 🎤 Speak (or type) → ▶ Show signs. Words are mapped to your recorded signs; unknown words are finger-spelled letter by letter. Hindi/Marathi speech is mapped back to English signs.
* **SOS:** raise both open palms (all fingers spread) for 2 seconds. Dismiss with the button. Events go to `data/sos_log.txt`.
* **Dashboard:** metrics appear after training (validation accuracy, confusion matrix, learning curves). Quote *your* numbers in the presentation.

## 5. Quick self-test without a camera (optional)
```bash
python tools/generate_demo_data.py     # creates FAKE synthetic signs
python train.py
python app.py --simulate               # watch it recognise scripted gestures
python tools/reset_data.py             # ⚠ wipe the fake data before recording real signs
```

## Project structure
```
app.py               Flask server + camera loop + REST API
train.py             training, evaluation, plots, animation templates
config.py            thresholds & paths (tune here)
core/features.py     landmark normalisation, augmentation, motion energy, SOS gesture rule
core/landmarks.py    MediaPipe hand tracking + skeleton drawing
core/model.py        MLP / 1D-CNN+LSTM (Keras) with scikit-learn fallback
core/predictor.py    smoothing, hold-to-type, static/dynamic switching
core/sentence.py     sentence builder, autocomplete, grammar smoothing
core/translate.py    offline EN↔HI↔MR dictionary translator
core/camera.py       capture thread, recording, simulated camera
web/                 dashboard UI (HTML/CSS/JS)
data/                recorded samples, translations.json, words.txt
models/ , web/static/reports/   trained models and plots
docs/PRESENTATION_OUTLINE.md    slide plan + judge Q&A
```

## How it works
Webcam frame → MediaPipe (21 landmarks × up to 2 hands) → wrist-relative, scale-invariant 130-d vector → **MLP** for static signs, **1D-CNN + LSTM** over 30-frame windows for dynamic signs → 8-frame vote smoothing + confidence threshold + hold-to-type → sentence builder → dictionary translation → browser text-to-speech.

## Troubleshooting
| Problem | Fix |
|---|---|
| `module 'mediapipe' has no attribute 'solutions'` | `pip install mediapipe==0.10.14` |
| Black video / camera error | close Zoom/Teams, try `--camera 1` |
| Wrong letters / flicker | record more samples at different angles; raise `STATIC_CONF` / `HOLD_SECONDS` in `config.py` |
| Letters get typed while moving hand | lower `QUICK_MOTION` in `config.py` |
| Dynamic word never triggers | record 12–15 s, repeat gesture at steady speed; lower `DYN_CONF` |
| No Hindi/Marathi voice | install the language voice in your OS speech settings (Marathi falls back to Hindi) |
| Speech input not working | use Chrome/Edge, allow the microphone, needs internet |

## Honest limitations (say these confidently to judges)
* Recognises isolated signs and finger-spelling, **not** full continuous sign-language grammar.
* Translation is a phrase/word dictionary (offline), not full machine translation.
* Accuracy depends on the samples you record; it is trained on your own data.
