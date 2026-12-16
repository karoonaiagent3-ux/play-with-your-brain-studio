"""Optional AI layer (Gemini API free tier, if the owner adds GEMINI_API_KEY).
Without a key the studio runs fully on its rule-based designers and QC."""
import base64
import io
import json
import os
import re
import requests

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def enabled():
    return bool(os.environ.get("GEMINI_API_KEY"))


def _ask(parts):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    r = requests.post(url, params={"key": os.environ["GEMINI_API_KEY"]}, timeout=60,
                      json={"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json"}})
    r.raise_for_status()
    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(txt)


def polish_script(spec, segs):
    """Rewrite hook/rules lines in natural spoken English, keeping meaning and the answer intact."""
    if not enabled():
        return None
    try:
        lines = {s.id: s.say for s in segs if s.id in ("hook", "rules", "replay")}
        out = _ask([{"text": (
            "You are the script director of a YouTube Shorts brain-puzzle channel. Rewrite these voice lines to sound "
            "natural, short and playful for a global English audience. Keep the same instruction and meaning, never "
            "reveal the answer, no statistics or medical claims, max 14 words each, keep *asterisk* highlights on "
            "1-2 key words. Return JSON with the same keys.\n" + json.dumps(lines))}])
        for s in segs:
            if s.id in out and isinstance(out[s.id], str) and 3 < len(out[s.id]) < 120 and not re.search(r"\d+\s?%", out[s.id]):
                s.say = out[s.id]
        return segs
    except Exception:
        return None


def review(spec, segs, meta, info):
    """Independent QC opinion on frames + script. Returns {pass, issues}."""
    parts = [{"text": (
        "You are a strict QC reviewer for a vertical brain-puzzle video. Check: is the puzzle answer correct and "
        "fair, is the English natural, is anything misleading, unsafe, or a medical/statistical claim, is on-screen "
        "text readable on a phone. Return JSON {\"pass\": bool, \"issues\": [short strings]}.\n"
        f"Puzzle spec: {json.dumps(spec.get('structure'))} solution: {spec.get('solution')}\n"
        f"Script: {json.dumps([s.say for s in segs])}\nTitle: {meta['yt_title']}")}]
    for k in ("hook", "answer"):
        im = info["thumbs"].get(k)
        if im:
            b = io.BytesIO(); im.resize((360, 640)).save(b, "JPEG", quality=80)
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
    return _ask(parts)
