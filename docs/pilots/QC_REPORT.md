# Pilot QC report · Batch B20261217-6CB5 (DRY RUN)

Rendered on a cloud runner equivalent (no MacBook). All viewer-facing text and voice are English.

## Clip 1 · Motion aftereffect · slot 18:30
- File: `pilots/pilot1_adaptation.mp4` · 1080x1920 · 30 fps · h264/aac 48000 Hz · 45.0 s · 6.9 MB
- YouTube title: Watch the dot. Then watch the still image move
- Facebook caption: Keep your eyes on the orange dot, then tell us what you saw. This is the motion aftereffect: tired motion detectors make still things seem to move. Not recommended if moving patterns make you feel unwell. Can you trust your eyes?
- Puzzle: `{"mech": "adaptation", "pattern": "waterfall", "dir": "b", "test": "frozen"}` · answer: **The still picture seems to drift upward** · fingerprint `2b46772c11dd46d1`
- QC: **PASS** · loudness -14.1 LUFS · true peak -1.6 dBFS · clipping 0.0 · voice over music 18.4 dB · max flashes/s 0 · loop seam video diff 0.77 · loop audio jump 0.0095
- Voice: Kokoro `af_heart` · AI review: no GEMINI_API_KEY configured; rule-based QC only
- Script:
  - [0.0–2.9s] Keep your eyes on the *orange dot*.
  - [2.9–10.4s] Don't follow the motion. Just the dot.
  - [10.4–18.7s] Stay with it. Your brain is getting used to the movement.
  - [18.7–25.2s] A few more seconds.
  - [25.2–30.9s] Stop. Now look. Is it still falling?
  - [30.9–34.7s] Nothing is moving. But it seems to *drift upward*.
  - [34.7–41.6s] The cells that detect that motion got tired. When it stops, the opposite direction wins for a moment.
  - [41.6–45.0s] Watch again, and stare a little longer this time.

## Clip 2 · Figure-ground · slot 18:55
- File: `pilots/pilot2_hidden.mp4` · 1080x1920 · 30 fps · h264/aac 48000 Hz · 45.0 s · 6.9 MB
- YouTube title: Can you find the hidden letter?
- Facebook caption: Find the hidden letter and comment it before the reveal. Your brain groups similar or moving pieces into one shape. Can you trust your eyes?
- Puzzle: `{"mech": "hidden", "subtype": "hidden", "symbol": "A", "cue": "density", "texture": "dots"}` · answer: **The hidden letter is A** · fingerprint `445ea8d923213746`
- QC: **PASS** · loudness -14.1 LUFS · true peak -1.7 dBFS · clipping 0.0 · voice over music 18.6 dB · max flashes/s 0 · loop seam video diff 0.37 · loop audio jump 0.0036
- Voice: Kokoro `af_heart` · AI review: no GEMINI_API_KEY configured; rule-based QC only
- Script:
  - [0.0–3.8s] Find the hidden *letter*. It's right in front of you.
  - [3.8–11.9s] Don't zoom in. Just look.
  - [11.9–21.1s] Hint. Look for the area where it's more crowded.
  - [21.1–28.6s] Got it? Comment before the reveal.
  - [28.6–33.2s] Now watch. Only the hidden part will move.
  - [33.2–35.2s] It's the letter *A*.
  - [35.2–41.6s] Your brain groups things that look alike, or move together. That's how a shape pops out from the background.
  - [41.6–45.0s] Replay it. Now you can't unsee it.

## Clip 3 · Perceived length / size · slot 19:19
- File: `pilots/pilot3_length.mp4` · 1080x1920 · 30 fps · h264/aac 48000 Hz · 45.0 s · 2.8 MB
- YouTube title: This line test plays tricks on your eyes
- Facebook caption: Which line is longer? Comment your answer before the reveal. The fins work like depth cues. Your brain treats one line like a far corner, and stretches it. Can you trust your eyes?
- Puzzle: `{"mech": "length", "subtype": "muller_lyer", "answer": "with", "layout": "columns2"}` · answer: **B is longer** · fingerprint `fd6a9afe27a5bc01`
- QC: **PASS** · loudness -14.2 LUFS · true peak -1.8 dBFS · clipping 0.0 · voice over music 18.3 dB · max flashes/s 0 · loop seam video diff 0.35 · loop audio jump 0.0166
- Voice: Kokoro `af_heart` · AI review: no GEMINI_API_KEY configured; rule-based QC only
- Script:
  - [0.0–3.0s] Pick the longer line. A or B?
  - [3.0–10.4s] No measuring. Go with your gut.
  - [10.4–18.8s] Look at the edges. Take your time.
  - [18.8–26.3s] Got your answer? Lock it in.
  - [26.3–28.9s] Now let's take away the arrow tips.
  - [28.9–31.4s] And line them up.
  - [31.4–35.1s] It really is *B*. This time, your eyes were right.
  - [35.1–41.4s] The fins work like depth cues. Your brain treats one line like a far corner, and stretches it.
  - [41.4–45.0s] Now replay it. Can you make your eyes see it right?

## Rights
- voice: Kokoro-82M TTS (Apache-2.0 model weights, commercial use allowed) - hexgrad/Kokoro-82M; kokoro-onnx (MIT)
- font: Inter (SIL Open Font License 1.1) - assets/fonts/Inter-LICENSE.txt
- music_sfx: Procedurally synthesised in pwyb/audio.py (original, no samples)
- graphics: Procedurally drawn in pwyb/mechanisms (original code)
- logo: Owner-approved brand file Play_With_Your_Brain_Arcade_Neon_Profile.png
