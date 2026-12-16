"""Motion & Sound Producer: timeline, frames, subtitles, audio mix and MP4 encode."""
import json
import re
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw
from . import config as cfg, audio
from .gfx import Stage, font, col, wrap, rich_line, glow, ease

W, H = cfg.W, cfg.H


def build_timeline(segs, voice, cache_dir, speed=1.0):
    lead = 0.15
    clips = [audio.tts(s.say, voice, speed, cache_dir) for s in segs]
    durs = [len(c) / audio.SR for c in clips]
    seg_len = [max(d + s.hold, s.min_dur) for d, s in zip(durs, segs)]
    total = lead + sum(seg_len) + 0.35   # tail keeps voice off the loop seam
    # fit into the 40-55 s window by stretching thinking pauses only
    target_min, target_max = cfg.MIN_SEC + 5.0, cfg.MAX_SEC - 1.0
    if total < target_min:
        idx = [i for i, s in enumerate(segs) if s.stretch] or list(range(len(segs)))
        extra = target_min - total
        for i in idx:
            seg_len[i] += extra / len(idx)
        total = target_min
    tl, t = [], lead
    for s, c, d, L in zip(segs, clips, durs, seg_len):
        tl.append({"seg": s, "start": t, "end": t + L, "voice": c, "vdur": d})
        t += L
    tl[0]["start"] = 0.0
    tl[-1]["end"] = total
    return tl, total


def _chunk_text(text, size=62, width=900):
    """Sentence-aware subtitle chunks of at most 2 lines, split evenly (no orphan words)."""
    import re as _re
    sents = [s for s in _re.split(r"(?<=[.?!])\s+", text.strip()) if s]
    pieces = []
    for s in sents:
        lines = wrap(s, size, width)
        if len(lines) <= 2:
            pieces.append(s)
            continue
        parts = [p for p in _re.split(r"(?<=,)\s+", s) if p]
        if len(parts) > 1 and all(len(wrap(p, size, width)) <= 2 for p in parts):
            pieces += parts
            continue
        words = s.split()
        k = -(-len(lines) // 2)  # number of chunks
        per = -(-len(words) // k)
        pieces += [" ".join(words[i:i + per]) for i in range(0, len(words), per)]
    chunks, cur = [], ""
    for p in pieces:
        t = (cur + " " + p).strip()
        if cur and len(wrap(t, size, width)) > 2:
            chunks.append(wrap(cur, size, width)); cur = p
        else:
            cur = t
    if cur:
        chunks.append(wrap(cur, size, width))
    return chunks


def subtitle_chunks(tl):
    """Split each spoken line into <=2-line chunks timed by character count."""
    out = []
    for e in tl:
        s = e["seg"]
        text = s.sub if s.sub is not None else s.say
        if not text:
            continue
        chunks = _chunk_text(text)
        # carry highlight state across wrapped lines
        fixed, on = [], False
        for ch in chunks:
            fl = []
            for ln in ch:
                l2 = ("*" if on else "") + ln
                if ln.count("*") % 2:
                    on = not on
                if on:
                    l2 += "*"
                fl.append(l2)
            fixed.append(fl)
        total_chars = sum(len(" ".join(c)) for c in fixed) or 1
        vstart = e["start"] + (0.15 if e is tl[0] else 0)
        vd = max(e["vdur"], 0.5)
        t = vstart
        for i, ch in enumerate(fixed):
            d = vd * len(" ".join(ch)) / total_chars
            end = t + d if i < len(fixed) - 1 else e["end"]
            out.append({"start": t if i else e["start"], "end": end, "lines": ch})
            t += d
    return out


def _write_wav(path, stereo):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(audio.SR)
        w.writeframes((np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes())


def _lufs(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-filter_complex", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


def _soft_ceiling(x, ceil=0.84, knee=0.7):
    a = np.abs(x)
    over = a > knee
    y = a.copy()
    y[over] = knee + (ceil - knee) * np.tanh((a[over] - knee) / (ceil - knee))
    return (np.sign(x) * y).astype(np.float32)


class Frames:
    def __init__(self, mech, spec, tl, total):
        self.mech, self.spec, self.tl, self.total = mech, spec, tl, total
        self.subs = subtitle_chunks(tl)
        self.bg = self._background()
        self.cache = {}
        self.sub_cache = {}
        self.frame0 = None

    def _background(self):
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H * 0.47) / H) ** 2)
        a, b = np.array(cfg.C["bg2"], np.float32), np.array(cfg.C["bg"], np.float32)
        t = np.clip(d / 0.6, 0, 1)[..., None]
        img = (a * (1 - t) + b * t)
        # subtle dot grid
        mask = ((x.astype(int) % 54 == 0) & (y.astype(int) % 54 == 0))
        img[mask] += 18
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
        dr = ImageDraw.Draw(im, "RGBA")
        # header: logo + brand
        logo = Image.open(cfg.LOGO).convert("RGBA").resize((96, 96), Image.LANCZOS)
        im.alpha_composite(logo, (80, 106))
        dr.text((192, 154), "PLAY WITH YOUR BRAIN", font=font(40), fill=col("ink"), anchor="lm")
        # stage frame (neon corners)
        x0, y0, x1, y1 = cfg.SAFE["stage"]
        for c, (px, py, sx, sy) in zip(cfg.NEON, [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]):
            dr.line([(px, py + sy * 70), (px, py), (px + sx * 70, py)], fill=col(c, 200), width=8, joint="curve")
        # footer tagline
        dr.text((W / 2 - 60, 1435), cfg.TAGLINE, font=font(34, True), fill=col("ink", 150), anchor="mm")
        return im

    def _sub_img(self, idx):
        if idx in self.sub_cache:
            return self.sub_cache[idx]
        ch = self.subs[idx]
        im = Image.new("RGBA", (W, 230), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im, "RGBA")
        n = len(ch["lines"])
        h = 82 * n + 30
        y0 = (230 - h) / 2
        maxw = max(font(62).getlength(l.replace("*", "")) for l in ch["lines"])
        dr.rounded_rectangle([W / 2 - maxw / 2 - 34, y0, W / 2 + maxw / 2 + 34, y0 + h], 34, fill=(0, 0, 0, 175))
        for i, l in enumerate(ch["lines"]):
            rich_line(dr, (W / 2, y0 + 15 + 41 + i * 82), l, 62, base="ink", hi="lime")
        self.sub_cache[idx] = im
        return im

    def seg_at(self, t):
        for i, e in enumerate(self.tl):
            if e["start"] <= t < e["end"]:
                return i, e
        return len(self.tl) - 1, self.tl[-1]

    def stage_img(self, e, t):
        s = e["seg"]
        L = e["end"] - e["start"]
        p = (t - e["start"]) / L
        key = None
        if self.mech.is_static(s.state):
            key = (s.state, s.id if s.state == "answer" and False else "")
            # answer badge animates in for 0.4s; cache only after that
            if s.state == "answer" and t - e["start"] < 0.45:
                key = None
        if key and key in self.cache:
            return self.cache[key]
        st = Stage(1000, 920)
        self.mech.draw(self.spec, st, s.state, p, t - e["start"], {"total": self.total, "t": t})
        img = glow(st.final(), 8, 0.9)
        if key:
            self.cache[key] = img
        return img

    def frame(self, t):
        i, e = self.seg_at(t)
        im = self.bg.copy()
        x0, y0, _, _ = cfg.SAFE["stage"]
        im.alpha_composite(self.stage_img(e, t), (x0, y0))
        for k, sc in enumerate(self.subs):
            if sc["start"] <= t < sc["end"]:
                sub = self._sub_img(k)
                a = ease((t - sc["start"]) / 0.12)
                if a < 1:
                    sub = sub.copy(); sub.putalpha(sub.getchannel("A").point(lambda v: int(v * a)))
                im.alpha_composite(sub, (0, 230))
                break
        return im.convert("RGB")


def render(mech, spec, segs, voice, out_mp4, work, rng):
    work.mkdir(parents=True, exist_ok=True)
    cache = work / "tts"; cache.mkdir(exist_ok=True)
    tl, total = build_timeline(segs, voice, cache)
    if total > cfg.MAX_SEC - 0.5:
        tl, total = build_timeline(segs, voice, cache, speed=1.12)
    # audio
    v_events = [(e["start"] + (0.15 if i == 0 else 0), e["voice"]) for i, e in enumerate(tl)]
    # no sound effect on the very first segment: the loop seam must stay smooth
    fx_events = [(e["start"], audio.sfx(e["seg"].sfx)) for e in tl[1:] if e["seg"].sfx]
    stereo, astats = audio.mix(total, v_events, fx_events, rng)
    wav = work / "mix.wav"
    _write_wav(wav, stereo)
    # linear loudness normalisation to -14 LUFS + soft peak ceiling (-1.5 dBFS); no dynamic
    # processing, so the loop seam and voice/music balance stay intact
    lufs = _lufs(wav)
    gain = 10 ** ((-14.0 - lufs) / 20) if lufs is not None else 1.0
    stereo = _soft_ceiling(stereo * gain, 0.79, 0.62)
    _write_wav(wav, stereo)
    astats["gain_db"] = round(20 * np.log10(gain), 2)
    # video
    fr = Frames(mech, spec, tl, total)
    nframes = int(round(total * cfg.FPS))
    xfade = int(0.5 * cfg.FPS)   # last 0.5 s crossfade into frame 0 => seamless loop
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(cfg.FPS), "-i", "-", "-i", str(wav),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-g", str(cfg.FPS * 2), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    f0 = np.asarray(fr.frame(0.0), np.float32)
    thumbs = {}
    for n in range(nframes):
        t = n / cfg.FPS
        if n == 0:
            arr = f0
        else:
            arr = np.asarray(fr.frame(t), np.float32)
            if n >= nframes - xfade:
                a = (n - (nframes - xfade) + 1) / (xfade + 1)
                arr = arr * (1 - a) + f0 * a
        out = arr.astype(np.uint8)
        proc.stdin.write(out.tobytes())
        for e in tl:
            sid = e["seg"].id
            if sid not in thumbs and t >= e["start"] + min(1.0, (e["end"] - e["start"]) * 0.6):
                thumbs[sid] = Image.fromarray(out)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    timeline = [{"id": e["seg"].id, "start": round(e["start"], 2), "end": round(e["end"], 2),
                 "say": e["seg"].say, "state": e["seg"].state} for e in tl]
    return {"duration": total, "timeline": timeline, "audio": astats, "thumbs": thumbs, "frames": nframes}


def contact_sheet(thumbs, path, ids=None):
    ids = ids or list(thumbs)[:6]
    ims = [thumbs[i].resize((270, 480)) for i in ids if i in thumbs]
    sheet = Image.new("RGB", (270 * len(ims), 480), (0, 0, 0))
    for k, im in enumerate(ims):
        sheet.paste(im, (270 * k, 0))
    sheet.save(path, quality=85)
    return path


def preview(mech, spec, segs, voice, work, out_jpg):
    """Fast visual check: one frame per segment, no encode."""
    work.mkdir(parents=True, exist_ok=True)
    cache = work / "tts"; cache.mkdir(exist_ok=True)
    tl, total = build_timeline(segs, voice, cache)
    fr = Frames(mech, spec, tl, total)
    thumbs = {}
    for e in tl:
        t = e["start"] + min(1.2, (e["end"] - e["start"]) * 0.6)
        thumbs[e["seg"].id] = fr.frame(t)
    contact_sheet(thumbs, out_jpg, list(thumbs))
    return total
