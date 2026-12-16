"""Meta Reels Publishing API for a Facebook Page (official flow: start -> upload -> finish)."""
import os
import requests
from . import config as cfg

G = "https://graph.facebook.com"


class Facebook:
    def __init__(self):
        self.page = cfg.FACEBOOK_PAGE_ID or os.environ.get("FACEBOOK_PAGE_ID", "")
        self.token = os.environ.get("FACEBOOK_PAGE_TOKEN", "")
        self.v = cfg.GRAPH_VERSION

    @property
    def configured(self):
        return bool(self.page and self.token)

    def _g(self, path, **params):
        params["access_token"] = self.token
        r = requests.get(f"{G}/{self.v}/{path}", params=params, timeout=30)
        j = r.json()
        if "error" in j:
            raise RuntimeError(f"Graph error: {j['error'].get('message', '')[:200]}")
        return j

    def page_info(self):
        return self._g(self.page, fields="id,name,link,username,fan_count")

    def token_info(self):
        """Checks expiry of the page token (expires_at 0 = never expires). Uses the app token when
        FACEBOOK_APP_ID/SECRET are set, otherwise the page token introspects itself."""
        app = os.environ.get("FACEBOOK_APP_ID", ""); sec = os.environ.get("FACEBOOK_APP_SECRET", "")
        access = f"{app}|{sec}" if (app and sec) else self.token
        r = requests.get(f"{G}/{self.v}/debug_token", params={"input_token": self.token,
                                                             "access_token": access}, timeout=30).json()
        d = r.get("data", {})
        return {"checked": bool(d), "is_valid": d.get("is_valid"), "type": d.get("type"),
                "expires_at": d.get("expires_at"), "data_access_expires_at": d.get("data_access_expires_at"),
                "scopes": d.get("scopes", [])}

    def start(self):
        r = requests.post(f"{G}/{self.v}/{self.page}/video_reels",
                          data={"upload_phase": "start", "access_token": self.token}, timeout=60).json()
        if "video_id" not in r:
            raise RuntimeError(f"reels start failed: {str(r)[:200]}")
        return r["video_id"]

    def upload(self, video_id, path, offset=0):
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            f.seek(offset)
            r = requests.post(f"https://rupload.facebook.com/video-upload/{self.v}/{video_id}",
                              headers={"Authorization": f"OAuth {self.token}", "offset": str(offset),
                                       "file_size": str(size)}, data=f, timeout=900)
        j = r.json()
        if not j.get("success"):
            raise RuntimeError(f"reels upload failed: {str(j)[:200]}")
        return True

    def finish(self, video_id, description, publish_unix=None, title=None):
        data = {"upload_phase": "finish", "video_id": video_id, "description": description,
                "access_token": self.token}
        if title:
            data["title"] = title
        if publish_unix:
            data.update(video_state="SCHEDULED", scheduled_publish_time=str(int(publish_unix)))
        else:
            data["video_state"] = "PUBLISHED"
        r = requests.post(f"{G}/{self.v}/{self.page}/video_reels", data=data, timeout=60).json()
        if not r.get("success"):
            raise RuntimeError(f"reels finish failed: {str(r)[:200]}")
        return True

    def status(self, video_id):
        return self._g(video_id, fields="status,permalink_url,published,scheduled_publish_time,created_time")

    def delete(self, video_id):
        r = requests.delete(f"{G}/{self.v}/{video_id}", params={"access_token": self.token}, timeout=30).json()
        return bool(r.get("success"))

    def insights(self, video_id):
        try:
            j = self._g(f"{video_id}/video_insights")
            return {d["name"]: d["values"][0]["value"] for d in j.get("data", []) if d.get("values")}
        except Exception as e:  # metric names differ per API version; report as unavailable
            return {"unavailable": str(e)[:120]}
