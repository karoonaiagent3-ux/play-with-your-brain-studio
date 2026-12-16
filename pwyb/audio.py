"""Voice (Kokoro TTS, Apache-2.0 model) + procedural music bed and SFX. Everything here is
generated, so there are no third-party music or sample licences involved."""
import hashlib
import re
import numpy as np
from scipy.signal import resample_poly, butter, sosfiltfilt
from . import config as cfg

SR = 48000
_kokoro = None


def tts(text, voice, speed=1.0, cache_dir=None):
    """Return mono float32 @48k for `text`. Highlight markers (*) are removed."""
    global _kokoro
    clean = re.sub(r"[*]", "", text).strip()
    if not clean:
        return np.zeros(0, np.float32)
    key = hashlib.sha1(f"{voice}|{speed}|{clean}".encode()).hexdigest()[:16]
    if cache_dir:
        f = cache_dir / f"tts_{key}.npy"
        if f.exists():
            return np.load(f)
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(cfg.KOKORO_MODEL, cfg.KOKORO_VOICES)
    samples, sr = _kokoro.create(clean, voice=voice, speed=speed, lang="en-gb" if voice.startswith("b") else "en-us")
    y = resample_poly(np.asarray(samples, np.float64), SR, sr).astype(np.float32)
    # trim silence at the edges, keep 40 ms
    thr = 0.01 * np.max(np.abs(y)) if len(y) else 0
    idx = np.where(np.abs(y) > thr)[0]
    if len(idx):
        y = y[max(0, idx[0] - int(0.04 * SR)): idx[-1] + int(0.06 * SR)]
    # tame sibilance near Nyquist (prevents true-peak overs after AAC), then level by RMS
    sos = butter(6, 8500, "low", fs=SR, output="sos")
    y = sosfiltfilt(sos, y).astype(np.float32)
    rms = np.sqrt(np.mean(y[np.abs(y) > 0.01 * np.max(np.abs(y))] ** 2)) + 1e-9
    y = y * (0.16 / rms)
    pk = np.max(np.abs(y))
    if pk > 0.8:  # gentle per-line peak control
        y = np.sign(y) * np.where(np.abs(y) > 0.6, 0.6 + 0.2 * np.tanh((np.abs(y) - 0.6) / 0.2), np.abs(y))
    y = y.astype(np.float32)
    if cache_dir:
        np.save(cache_dir / f"tts_{key}.npy", y)
    return y


def _env(n, a, r):
    e = np.ones(n, np.float32)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def music_bed(total, rng):
    """Calm, curious synth bed. Rendered longer than `total` and wrapped circularly so
    the loop point is seamless."""
    tail = 4.0
    n = int((total + tail) * SR)
    out = np.zeros(n, np.float32)
    t = np.arange(n) / SR
    root = rng.choice([55.0, 58.27, 61.74, 65.41])  # A1, Bb1, B1, C2
    progs = [[0, 8, 3, 10], [0, 5, 8, 7], [0, 3, 8, 10], [0, 10, 8, 7]]
    prog = rng.choice(progs)
    minor = [0, 3, 7, 12]
    bpm = rng.uniform(88, 104)
    bar = 4 * 60 / bpm
    nb = int(np.ceil((total + tail) / bar))
    for b in range(nb):
        s0 = int(b * bar * SR)
        seg = int((bar + 0.8) * SR)
        if s0 >= n:
            break
        seg = min(seg, n - s0)
        tt = np.arange(seg) / SR
        f0 = root * 2 ** (prog[b % 4] / 12)
        pad = np.zeros(seg, np.float32)
        for k, iv in enumerate(minor[:3]):
            f = f0 * 2 ** (iv / 12) * 2
            for det in (-0.12, 0.12):
                ph = 2 * np.pi * (f + det) * tt
                pad += (np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)) * 0.05
        pad *= _env(seg, 0.6, 0.9)
        out[s0:s0 + seg] += pad
        # arpeggio plucks (8ths)
        step = bar / 8
        for j in range(8):
            p0 = s0 + int(j * step * SR)
            ln = int(0.5 * SR)
            if p0 + ln > n:
                break
            iv = [0, 7, 12, 15, 19, 15, 12, 7][j]
            f = f0 * 4 * 2 ** (iv / 12)
            tt2 = np.arange(ln) / SR
            pl = np.sin(2 * np.pi * f * tt2) * np.exp(-tt2 * 9) * 0.045
            out[p0:p0 + ln] += pl.astype(np.float32)
        # soft low pulse on beat 1
        ln = int(0.35 * SR)
        if s0 + ln < n:
            tt3 = np.arange(ln) / SR
            out[s0:s0 + ln] += (np.sin(2 * np.pi * root * tt3) * np.exp(-tt3 * 10) * 0.12).astype(np.float32)
    N = int(total * SR)
    bed = out[:N].copy()
    wrap = out[N:N + int(tail * SR)]
    bed[:len(wrap)] += wrap[:N]
    # gentle global fade-in of the very first render to avoid DC click (wrap makes it continuous)
    return bed


def sfx(kind):
    if kind == "pop":
        ln = int(0.18 * SR); tt = np.arange(ln) / SR
        f = 500 + 900 * np.exp(-tt * 25)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 22) * 0.35).astype(np.float32)
    if kind == "ding":
        ln = int(1.2 * SR); tt = np.arange(ln) / SR
        y = sum(np.sin(2 * np.pi * f * tt) * a for f, a in ((1318.5, 0.25), (1975.5, 0.12), (2637, 0.06)))
        return (y * np.exp(-tt * 4)).astype(np.float32)
    if kind == "whoosh":
        rng = np.random.default_rng(7)
        ln = int(0.9 * SR)
        noise = rng.standard_normal(ln).astype(np.float32)
        # simple moving lowpass with sweeping window
        out = np.convolve(noise, np.ones(24) / 24, mode="same")
        env = np.sin(np.linspace(0, np.pi, ln)) ** 2
        return (out * env * 0.5).astype(np.float32)
    if kind == "tick":
        ln = int(0.06 * SR); tt = np.arange(ln) / SR
        return (np.sin(2 * np.pi * 2200 * tt) * np.exp(-tt * 80) * 0.25).astype(np.float32)
    return np.zeros(1, np.float32)


def mix(total, voice_events, sfx_events, rng):
    """voice_events/sfx_events: list of (start_sec, mono array). Returns stereo float32 and stats."""
    N = int(total * SR)
    v = np.zeros(N, np.float32)
    for s, y in voice_events:
        i = int(s * SR)
        y = y[: max(0, N - i)]
        v[i:i + len(y)] += y
    fx = np.zeros(N + SR * 2, np.float32)
    for s, y in sfx_events:
        i = int(s * SR)
        fx[i:i + len(y)] += y
    fx_wrapped = fx[:N].copy()
    fx_wrapped[:SR * 2] += fx[N:N + SR * 2]
    bed = music_bed(total, rng)
    # ducking envelope from voice energy (smoothed), circular so it is seamless too
    k = int(0.15 * SR)
    def circ_smooth(x):
        pad = np.concatenate([x[-k:], x, x[:k]])
        return np.convolve(pad, np.ones(k) / k, mode="same")[k:-k]
    energy = circ_smooth(np.abs(v))
    duck = circ_smooth(1.0 - 0.72 * np.clip(energy / 0.05, 0, 1))
    m = v * 1.0 + bed * duck * 0.9 + fx_wrapped * 0.6
    m = m * 0.9
    stereo = np.stack([m, m], 1)
    # slight stereo width for the bed only
    stereo[:, 0] += bed * duck * 0.04
    stereo[:, 1] -= bed * duck * 0.04
    stats = {"voice_peak": float(np.max(np.abs(v))), "bed_rms": float(np.sqrt(np.mean(bed ** 2))),
             "voice_rms": float(np.sqrt(np.mean(v[np.abs(v) > 0.02] ** 2))) if np.any(np.abs(v) > 0.02) else 0.0}
    return np.clip(stereo, -1, 1).astype(np.float32), stats
