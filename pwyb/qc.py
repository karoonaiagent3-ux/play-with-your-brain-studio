"""QC & Originality Reviewer. Runs separately from the producer and only reads the
finished MP4 + the structured spec/script. Fails loudly instead of fixing things itself."""
import json
import re
import subprocess
import numpy as np
from PIL import Image
from . import config as cfg

BANNED = [r"\bcure", r"\bheal", r"improve your eyesight", r"\bscientists?\b", r"\bstud(y|ies) show", r"\d+\s?%",
          r"\bonly \d+ (in|out of)", r"\bgenius\b", r"\bIQ\b", r"\b99\b", r"\beveryone\b", r"\bnobody\b",
          r"subscribe or", r"tiktok", r"instagram"]
RIGHTS = {
    "voice": "Kokoro-82M TTS (Apache-2.0 model weights, commercial use allowed) - hexgrad/Kokoro-82M; kokoro-onnx (MIT)",
    "font": "Inter (SIL Open Font License 1.1) - assets/fonts/Inter-LICENSE.txt",
    "music_sfx": "Procedurally synthesised in pwyb/audio.py (original, no samples)",
    "graphics": "Procedurally drawn in pwyb/mechanisms (original code)",
    "logo": "Owner-approved brand file Play_With_Your_Brain_Arcade_Neon_Profile.png",
}


def ffprobe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def loudness(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    txt = r.stderr
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
    P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", txt)
    return (float(I[-1]) if I else None), (float(P[-1]) if P else None)


def frames_gray(path, w=108, h=192):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    arr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)
    return arr


def audio_samples(path, duration=None):
    """Decoded stereo averaged to mono in numpy (ffmpeg's -ac 1 adds +3 dB and fakes clipping).
    Trimmed to the container duration so encoder padding is not mistaken for a gap."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path)] + (["-t", f"{duration:.3f}"] if duration else []) + \
          ["-ar", "48000", "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2)
    return a.mean(axis=1)


def flash_check(frames, fps=30):
    """WCAG-style general-flash check: count luminance reversals > 10% of range over a
    large area. Fails if more than 3 flashes in any 1-second window."""
    lum = (0.2126 * frames[..., 0] + 0.7152 * frames[..., 1] + 0.0722 * frames[..., 2]) / 255.0
    # mean over 4x4 tiles so localized big changes count
    T, H, W = lum.shape
    tiles = lum[:, :H // 4 * 4, :W // 4 * 4].reshape(T, 4, H // 4, 4, W // 4).mean(axis=(2, 4)).reshape(T, -1)
    d = np.diff(tiles, axis=0)
    worst = 0
    for k in range(tiles.shape[1]):
        dd = d[:, k]
        ev = [(i, np.sign(v)) for i, v in enumerate(dd) if abs(v) > 0.10]
        rev = [ev[j][0] for j in range(1, len(ev)) if ev[j][1] != ev[j - 1][1]]
        for i in range(len(rev)):
            n = sum(1 for r in rev if rev[i] <= r < rev[i] + fps)
            worst = max(worst, n // 2)
    return worst


def dhash(img, size=8):
    g = img.convert("L").resize((size + 1, size), Image.LANCZOS)
    a = np.asarray(g, np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return "".join("1" if b else "0" for b in bits)


def hamming(a, b):
    return sum(x != y for x, y in zip(a, b))


def review(mp4, spec, segs, meta, mech, render_info, registry, today_fps, ai=None):
    issues, warnings, checks = [], [], {}
    p = ffprobe(mp4)
    v = next(s for s in p["streams"] if s["codec_type"] == "video")
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
    dur = float(p["format"]["duration"])
    fps = eval(v["r_frame_rate"])
    checks["format"] = {"w": v["width"], "h": v["height"], "fps": fps, "vcodec": v["codec_name"],
                        "acodec": a["codec_name"] if a else None, "ar": a.get("sample_rate") if a else None,
                        "duration": round(dur, 2), "size_mb": round(int(p["format"]["size"]) / 1e6, 1)}
    if (v["width"], v["height"]) != (1080, 1920): issues.append("resolution is not 1080x1920")
    if abs(fps - 30) > 0.01: issues.append("frame rate is not 30 fps")
    if v["codec_name"] != "h264" or not a or a["codec_name"] != "aac": issues.append("codec must be H.264 + AAC")
    if a and int(a.get("sample_rate", 0)) != 48000: issues.append("audio must be 48 kHz")
    if not (cfg.MIN_SEC <= dur <= cfg.MAX_SEC): issues.append(f"duration {dur:.1f}s outside 40-55s")
    I, peak = loudness(mp4)
    checks["loudness"] = {"integrated_lufs": I, "true_peak_dbfs": peak}
    if I is None or not (-16.5 <= I <= -11.5): issues.append(f"loudness {I} LUFS outside -16..-12")
    if peak is not None and peak > -0.9: issues.append(f"peak {peak} dBFS too hot (risk of distortion)")
    au = audio_samples(mp4, dur)
    clip_ratio = float(np.mean(np.abs(au) > 0.995))
    checks["clipping_ratio"] = clip_ratio
    if clip_ratio > 1e-4: issues.append("audio clipping detected")
    st = render_info["audio"]
    ratio_db = 20 * np.log10((st["voice_rms"] + 1e-9) / (st["bed_rms"] * 0.28 + 1e-9))  # bed is ducked ~-11dB under voice
    checks["voice_over_music_db"] = round(float(ratio_db), 1)
    if ratio_db < 10: issues.append("voice not clearly above music")
    fr = frames_gray(mp4)
    flashes = flash_check(fr)
    checks["max_flashes_per_sec"] = flashes
    if flashes > 3: issues.append(f"flashing: {flashes} flashes/sec (limit 3)")
    seam = float(np.mean(np.abs(fr[-1] - fr[0])))
    checks["loop_seam_video_diff"] = round(seam, 2)
    if seam > 8: issues.append(f"loop seam visible (frame diff {seam:.1f})")
    # click test at the loop point: the jump from last sample to first sample, compared with
    # the largest normal sample-to-sample steps in the clip
    jump = float(abs(au[0] - au[-1]))
    typical = float(np.percentile(np.abs(np.diff(au)), 99.9)) + 1e-6
    checks["loop_seam_audio_jump"] = {"abs": round(jump, 4), "vs_p99_9_step": round(jump / typical, 2)}
    if jump > 0.05 and jump > 3 * typical: issues.append("audio click at the loop point")
    tl = render_info["timeline"]
    if tl[-1]["say"] and tl[-1]["end"] - tl[-1]["start"] < 1.0:
        issues.append("voice too close to loop point")
    # answer / logic
    issues += [f"puzzle: {x}" for x in mech.verify(spec)]
    # language & claims
    allt = " ".join([s.say for s in segs] + [meta["yt_title"], meta["fb_caption"], meta["yt_description"]])
    for rx in BANNED:
        if re.search(rx, allt, re.I):
            issues.append(f"wording not allowed: /{rx}/")
    if len(meta["yt_title"]) > 100: issues.append("YouTube title > 100 chars")
    if not re.search(r"[a-zA-Z]", meta["fb_caption"]): issues.append("caption missing")
    if re.search(r"[\u0E00-\u0E7F]", allt): issues.append("viewer-facing text must be English (Thai found)")
    # originality
    fp = spec["fingerprint"]
    reg_fps = {r["fingerprint"] for r in registry}
    if fp in reg_fps or fp in today_fps: issues.append("duplicate puzzle structure (registry)")
    hook_img = render_info["thumbs"].get("hook")
    h = dhash(hook_img) if hook_img else ""
    checks["image_hash"] = h
    same = [r for r in registry if r.get("mech") == spec["structure"]["mech"] and r.get("image_hash")]
    near = [r["clip_id"] for r in same if hamming(r["image_hash"], h) <= 4]
    if near: warnings.append(f"looks visually close to {near[:2]} (structure differs)")
    hooks = {r.get("hook", "").lower() for r in registry[-60:]}
    if segs[0].say.lower() in hooks: warnings.append("hook line was used in the last 60 clips")
    checks["rights"] = RIGHTS
    if ai:
        try:
            verdict = ai(spec, segs, meta, render_info)
            checks["ai_review"] = verdict
            if verdict and not verdict.get("pass", True):
                issues += [f"AI review: {x}" for x in verdict.get("issues", [])[:3]]
        except Exception as e:
            checks["ai_review"] = {"skipped": str(e)[:100]}
    else:
        checks["ai_review"] = {"skipped": "no GEMINI_API_KEY configured; rule-based QC only"}
    return {"pass": not issues, "issues": issues, "warnings": warnings, "checks": checks}
