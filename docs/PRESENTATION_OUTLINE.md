# Avishkar presentation outline (10–12 slides)

1. **Title** – SignBridge: Real-Time Two-Way Sign Language Recognition & Translation (Deep Learning)
2. **Problem** – Communication barrier between deaf/hard-of-hearing people and non-signers; interpreters are costly and unavailable. (Add one statistic from WHO / Indian census.)
3. **Gap in existing projects** – most only do A–Z → text, one direction, fixed dataset, no speech, no sentences.
4. **Our solution** – six differentiators: two-way, teach-your-own-sign, multilingual + voice, sentence builder, SOS, analytics.
5. **Architecture** – Webcam → MediaPipe (21 landmarks × 2 hands) → feature normalisation → MLP (static) / 1D-CNN+LSTM (dynamic) → smoothing → sentence builder → translation → TTS. (Draw as a flow diagram.)
6. **Why landmarks instead of raw images** – lighting/background/skin-tone invariant, runs on CPU, tiny models, real-time.
7. **Deep-learning models** – MLP for letters, CNN+LSTM over 30-frame windows for moving words; augmentation (rotation, noise, time-warp).
8. **Innovation demo 1** – Teach a new sign in 20 s and retrain in under a minute (ISL / ASL / local signs).
9. **Innovation demo 2** – Speech → animated sign skeleton; Hindi/Marathi/English; SOS gesture alert.
10. **Results** – show accuracy + confusion matrix from the Dashboard (use YOUR real numbers), FPS, latency.
11. **Impact & future work** – full sentence-level translation (transformer), mobile app, 3D avatar, regional-language TTS, on-device deployment.
12. **Live demo + Q&A**.

## Likely judge questions
- *Why not a CNN on images?* Landmarks are more robust and faster; CNN on images needs a large dataset and a GPU.
- *How do you handle flicker?* Majority-vote smoothing over 8 frames + confidence threshold + hold-to-type.
- *How do you tell a letter from a moving word?* Motion-energy gate switches between the static and dynamic models.
- *Is Hindi/Marathi translation machine translation?* No – an offline phrase dictionary (extensible from the Teach tab); honest limitation: it is not grammatical MT.
- *Accuracy?* Quote your Dashboard validation accuracy; mention it is trained on your own samples.
