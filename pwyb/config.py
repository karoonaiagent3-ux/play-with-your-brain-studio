"""Central configuration. Secrets come ONLY from environment variables (GitHub Secrets)."""
import os
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
STATE = ROOT / "state"
WORK = Path(os.environ.get("PWYB_WORK", ROOT / "work"))  # temp render dir (never committed)

BRAND = "Play With Your Brain"
TAGLINE = "Can you trust your eyes?"
TZ = ZoneInfo("Asia/Bangkok")

def _approver():
    """Approver address. The repo is public, so it is not kept in plain text anywhere:
    a secret APPROVER_EMAIL wins; otherwise state/approver.enc is decoded with a key derived
    from the GOOGLE_CLIENT_ID secret (masked in logs)."""
    v = os.environ.get("APPROVER_EMAIL", "").strip()
    if v:
        return v.lower()
    import base64, hashlib
    key = os.environ.get("GOOGLE_CLIENT_ID", "")
    f = Path(__file__).resolve().parent.parent / "state" / "approver.enc"
    if not key or not f.exists():
        return "approver@example.com"  # tests / dry runs without secrets
    ct = base64.b64decode(f.read_text().strip())
    ks, i = b"", 0
    while len(ks) < len(ct):
        ks += hashlib.sha256(key.encode() + i.to_bytes(4, "big")).digest(); i += 1
    return bytes(a ^ b for a, b in zip(ct, ks)).decode().lower()


APPROVER_EMAIL = _approver()
APPROVAL_EMAIL_TIME = time(11, 0)
SLOTS = [time(18, 30), time(18, 55), time(19, 19)]  # clip 1,2,3 (Bangkok)
CLIPS_PER_DAY = 3

# Minimum lead time between "upload finished" and slot. Facebook requires >10 min for
# scheduled_publish_time; YouTube publishAt just needs to be in the future. We keep a margin.
MIN_LEAD_MINUTES = int(os.environ.get("MIN_LEAD_MINUTES", "20"))
RETENTION_HOURS = int(os.environ.get("RETENTION_HOURS", "48"))
MAX_RETRIES = 3

# DRY RUN: render, QC, email and parse for real; platform uploads are simulated.
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() != "false"
ENABLE_YOUTUBE = os.environ.get("ENABLE_YOUTUBE", "false").lower() == "true"
ENABLE_FACEBOOK = os.environ.get("ENABLE_FACEBOOK", "false").lower() == "true"
YOUTUBE_CHANNEL_ID = os.environ.get("YOUTUBE_CHANNEL_ID", "")
FACEBOOK_PAGE_ID = os.environ.get("FACEBOOK_PAGE_ID", "")
GRAPH_VERSION = os.environ.get("GRAPH_VERSION", "v25.0")

# Video
W, H, FPS = 1080, 1920, 30
MIN_SEC, MAX_SEC = 40.0, 55.0

# Brand palette (from approved logo)
C = {
    "bg": (24, 6, 36), "bg2": (40, 12, 60), "ink": (252, 245, 226),
    "blue": (0, 183, 245), "pink": (255, 20, 170), "lime": (184, 250, 0),
    "purple": (130, 56, 250), "orange": (255, 98, 0), "grey": (150, 150, 160),
}
NEON = ["blue", "pink", "lime", "purple"]

# Safe zones (px) for Shorts/Reels overlays: keep text out of bottom UI and right buttons
SAFE = {"header": (60, 110, 1020, 200), "subs": (70, 240, 1010, 450),
        "stage": (40, 470, 1040, 1390), "footer": (90, 1400, 900, 1470)}

VOICES = os.environ.get("VOICES", "af_heart,am_michael,bf_emma").split(",")
KOKORO_MODEL = os.environ.get("KOKORO_MODEL", str(ROOT / "models" / "kokoro-v1.0.onnx"))
KOKORO_VOICES = os.environ.get("KOKORO_VOICES", str(ROOT / "models" / "voices-v1.0.bin"))
FONT_XB = str(ASSETS / "fonts" / "Inter-ExtraBold.otf")
FONT_B = str(ASSETS / "fonts" / "Inter-Bold.otf")
LOGO = str(ASSETS / "logo.png")
