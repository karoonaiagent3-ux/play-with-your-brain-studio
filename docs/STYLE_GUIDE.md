# Play With Your Brain: channel style guide (locked 2026-12-16)

The owner approved the 3 pilot clips (batch B20261217-6CB5) as the reference style for every future clip.
Producers must stay inside these rules. QC fails any clip that breaks a hard rule.

## Format (hard)
- 9:16, 1080x1920, 30 fps, H.264 + AAC. Length 40–55 s (pilots: 45 s).
- English only on screen and in voice. Brand header, logo, neon corners and the tagline "Can you trust your eyes?".
- Seamless loop: the last 0.5 s crossfades into frame 0; no sound effect on the first segment.

## Look
- Brand palette from `pwyb/config.py` (dark plum background, cream ink, blue/pink/lime/purple/orange accents).
- Fonts: Inter ExtraBold / Bold. Two-line subtitle box near the top (y≈230), key words highlighted in lime.
- Puzzle drawn large and centered in the safe zone. No fast flashing (WCAG flash count ≤ 3/s).

## Structure (as in the pilots)
1. Hook (first 1–2 s): a direct challenge, e.g. "Pick the longer line. A or B?"
2. Show the puzzle, with a lock/timer moment for the viewer to commit.
3. Reveal with a visible proof (align, fade, measure, depth reveal).
4. Short explanation of why the brain is fooled, in plain words.
5. Replay loop to the start.

## Sound (hard)
- Kokoro TTS voice `af_heart`, low-passed 8.5 kHz. Procedural music bed with ducking.
- Loudness −14 LUFS (QC window −16.5..−11.5), true peak ≤ −1 dBFS, voice ≥ 10 dB above music.

## Variety (hard)
- 3 different mechanisms per day; no repeat of yesterday's mechanisms; fingerprint registry blocks
  duplicates (recolor, rotation or small shifts are not new puzzles).
- Titles must match what actually happens in the clip. American spelling ("color").
