"""Wires real clients or DRY-RUN fakes. Fakes keep the exact same interface and can inject
failures (PWYB_FAKE_FAIL="facebook:upload:1,youtube:send:2") for testing."""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from . import config as cfg
from .google_api import GoogleAuth, Gmail, Drive, YouTube
from .facebook import Facebook


class _Fail:
    def __init__(self):
        self.spec = {}
        for item in filter(None, os.environ.get("PWYB_FAKE_FAIL", "").split(",")):
            plat, step, n = item.split(":")
            self.spec[(plat, step)] = int(n)

    def hit(self, plat, step):
        k = (plat, step)
        if self.spec.get(k, 0) > 0:
            self.spec[k] -= 1
            raise RuntimeError(f"[fake] injected failure {plat}:{step}")


FAIL = _Fail()


class FakeMail:
    """Outbox/inbox on disk. Tests drop replies into inbox.json."""
    def __init__(self, root):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)
        self.out = self.root / "outbox"; self.out.mkdir(exist_ok=True)
        self.inbox = self.root / "inbox.json"

    def profile(self):
        return {"emailAddress": cfg.APPROVER_EMAIL}

    def send(self, raw, thread_id=None):
        n = len(list(self.out.glob("*.eml"))) + 1
        mid = f"fake{n:04d}"
        (self.out / f"{mid}.eml").write_bytes(raw)
        return {"id": mid, "thread_id": thread_id or f"thr-{mid}", "rfc_message_id": f"<{mid}@pwyb.local>"}

    def thread_messages(self, thread_id):
        if not self.inbox.exists():
            return []
        return [m for m in json.loads(self.inbox.read_text()) if m.get("thread_id") == thread_id]


class FakeDrive:
    def __init__(self, root):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)

    def folder(self, name="PlayWithYourBrain-temp"):
        return "fakefolder"

    def upload(self, path, name, folder_id, props=None):
        fid = hashlib.sha1(f"{name}{time.time()}".encode()).hexdigest()[:12]
        shutil.copy(path, self.root / f"{fid}.mp4")
        (self.root / f"{fid}.json").write_text(json.dumps({"name": name, "props": props or {}}))
        return {"id": fid, "webViewLink": f"file://{self.root / (fid + '.mp4')}"}

    def download(self, fid, dest):
        shutil.copy(self.root / f"{fid}.mp4", dest); return dest

    def delete(self, fid):
        for ext in (".mp4", ".json"):
            p = self.root / f"{fid}{ext}"
            if p.exists():
                p.unlink()
        return True

    def exists(self, fid):
        return (self.root / f"{fid}.mp4").exists()

    def list_batch(self, folder_id, batch_id):
        out = []
        for j in self.root.glob("*.json"):
            d = json.loads(j.read_text())
            if d["props"].get("batch") == batch_id:
                out.append({"id": j.stem, "name": d["name"]})
        return out


class FakeYouTube:
    def __init__(self):
        self.videos = {}

    def my_channel(self):
        return {"id": cfg.YOUTUBE_CHANNEL_ID or "UC_dryrun", "title": "Play With Your Brain (dry run)",
                "handle": "@playwithyourbrain", "url": "https://www.youtube.com/@PlayWithYourBrain"}

    def start_upload(self, path, snippet, status):
        FAIL.hit("youtube", "start")
        sid = "session-" + hashlib.sha1(f"{path}{time.time()}".encode()).hexdigest()[:8]
        self.videos[sid] = {"snippet": snippet, "status": status}
        return sid

    def send_file(self, session, path):
        FAIL.hit("youtube", "send")
        vid = "dry" + session[-8:]
        self.videos[vid] = self.videos.pop(session)
        return {"id": vid, "status": self.videos[vid]["status"]}

    def session_status(self, session, path):
        return {"done": False, "received": 0, "expired": True}

    def video(self, vid):
        v = self.videos.get(vid, {"status": {"publishAt": None}})
        return {"id": vid, "status": {"privacyStatus": "public", "uploadStatus": "processed"},
                "snippet": {"publishedAt": v["status"].get("publishAt")}}

    def set_public(self, vid):
        return True

    def delete(self, vid):
        self.videos.pop(vid, None); return True

    def analytics(self, ids, s, e):
        return {"unavailable": "dry run"}


class FakeFacebook:
    configured = True

    def __init__(self):
        self.v = {}

    def page_info(self):
        return {"id": cfg.FACEBOOK_PAGE_ID or "dryrun", "name": "Play With Your Brain (dry run)",
                "link": "https://www.facebook.com/PlayWithYourBrain/"}

    def token_info(self):
        return {"checked": False}

    def start(self):
        FAIL.hit("facebook", "start")
        vid = "fb" + hashlib.sha1(str(time.time()).encode()).hexdigest()[:8]
        self.v[vid] = {}
        return vid

    def upload(self, vid, path, offset=0):
        FAIL.hit("facebook", "upload"); return True

    def finish(self, vid, description, publish_unix=None, title=None):
        FAIL.hit("facebook", "finish")
        self.v[vid] = {"t": publish_unix}; return True

    def status(self, vid):
        return {"status": {"video_status": "ready", "publishing_phase": {"status": "complete", "publish_status": "published",
                                                                         "publish_time": self.v.get(vid, {}).get("t")}},
                "permalink_url": f"https://www.facebook.com/reel/{vid}"}

    def delete(self, vid):
        return True

    def insights(self, vid):
        return {"unavailable": "dry run"}


_cache = {}


def get():
    if _cache:
        return _cache
    ga = GoogleAuth()
    dry_root = cfg.WORK / "dryrun"
    if ga.configured and os.environ.get("PWYB_FORCE_FAKE_GOOGLE") != "1":
        _cache["mail"], _cache["drive"] = Gmail(ga), Drive(ga)
        _cache["google_real"] = True
    else:
        _cache["mail"], _cache["drive"] = FakeMail(dry_root / "mail"), FakeDrive(dry_root / "drive")
        _cache["google_real"] = False
    yta = GoogleAuth("YOUTUBE")
    real_yt = YouTube(yta) if yta.configured else None
    real_fb = Facebook()
    _cache["yt_readonly"] = real_yt
    _cache["fb_readonly"] = real_fb if real_fb.configured else None
    def mode(enabled, client):
        if cfg.DRY_RUN:
            return "dry-run"
        if not enabled:
            return "disabled"
        return "live" if client else "misconfigured"
    _cache["yt_mode"] = mode(cfg.ENABLE_YOUTUBE, real_yt)
    _cache["fb_mode"] = mode(cfg.ENABLE_FACEBOOK, _cache["fb_readonly"])
    _cache["yt"] = real_yt if _cache["yt_mode"] == "live" else FakeYouTube()
    _cache["fb"] = real_fb if _cache["fb_mode"] == "live" else FakeFacebook()
    return _cache


def reset():
    _cache.clear()
