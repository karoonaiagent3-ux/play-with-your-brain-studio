"""Minimal Google REST clients (OAuth refresh-token flow): Gmail, Drive, YouTube, YouTube Analytics.
Uses plain HTTPS so every step (upload session, retries) is visible and resumable."""
import base64
import re
import json
import os
import time
import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"


class GoogleAuth:
    def __init__(self, prefix="GOOGLE"):
        self.cid = os.environ.get("GOOGLE_CLIENT_ID", "")
        self.secret = os.environ.get("GOOGLE_CLIENT_SECRET", "")
        self.refresh = os.environ.get(f"{prefix}_REFRESH_TOKEN", "") or os.environ.get("GOOGLE_REFRESH_TOKEN", "")
        self._tok, self._exp = None, 0

    @property
    def configured(self):
        return bool(self.cid and self.secret and self.refresh)

    def token(self):
        if self._tok and time.time() < self._exp - 60:
            return self._tok
        r = requests.post(TOKEN_URL, data={"client_id": self.cid, "client_secret": self.secret,
                                           "refresh_token": self.refresh, "grant_type": "refresh_token"}, timeout=30)
        if r.status_code != 200:
            raise PermissionError(f"Google token refresh failed ({r.status_code}): {r.json().get('error', '')} "
                                  "- the refresh token may be expired or revoked; re-authorise.")
        j = r.json()
        self._tok, self._exp = j["access_token"], time.time() + j.get("expires_in", 3600)
        return self._tok

    def h(self, extra=None):
        d = {"Authorization": f"Bearer {self.token()}"}
        d.update(extra or {})
        return d


class Gmail:
    B = "https://gmail.googleapis.com/gmail/v1/users/me"

    def __init__(self, auth):
        self.a = auth

    def profile(self):
        return requests.get(f"{self.B}/profile", headers=self.a.h(), timeout=30).json()

    def send(self, raw_bytes, thread_id=None):
        body = {"raw": base64.urlsafe_b64encode(raw_bytes).decode()}
        if thread_id:
            body["threadId"] = thread_id
        r = requests.post(f"{self.B}/messages/send", headers=self.a.h(), json=body, timeout=60)
        r.raise_for_status()
        j = r.json()
        meta = requests.get(f"{self.B}/messages/{j['id']}", headers=self.a.h(),
                            params={"format": "metadata", "metadataHeaders": ["Message-ID"]}, timeout=30).json()
        hdr = {h["name"].lower(): h["value"] for h in meta.get("payload", {}).get("headers", [])}
        return {"id": j["id"], "thread_id": j["threadId"], "rfc_message_id": hdr.get("message-id", "")}

    def thread_messages(self, thread_id):
        r = requests.get(f"{self.B}/threads/{thread_id}", headers=self.a.h(), params={"format": "full"}, timeout=30)
        r.raise_for_status()
        return [self._norm(m) for m in r.json().get("messages", [])]

    def search(self, q):
        r = requests.get(f"{self.B}/messages", headers=self.a.h(), params={"q": q, "maxResults": 20}, timeout=30)
        r.raise_for_status()
        out = []
        for m in r.json().get("messages", []):
            j = requests.get(f"{self.B}/messages/{m['id']}", headers=self.a.h(), params={"format": "full"}, timeout=30).json()
            out.append(self._norm(j))
        return out

    @staticmethod
    def _norm(m):
        hdrs = {}
        for h in m.get("payload", {}).get("headers", []):
            hdrs.setdefault(h["name"].lower(), []).append(h["value"])
        def text(part):
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", "replace")
            for p in part.get("parts", []) or []:
                t = text(p)
                if t:
                    return t
            return ""
        def html(part):
            if part.get("mimeType") == "text/html" and part.get("body", {}).get("data"):
                h = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", "replace")
                h = re.sub(r"(?is)<(blockquote|style|script).*?</\1>", "\n", h)
                h = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr)>", "\n", h)
                return re.sub(r"&nbsp;", " ", re.sub(r"<[^>]+>", "", h))
            for p in part.get("parts", []) or []:
                t = html(p)
                if t:
                    return t
            return ""
        payload = m.get("payload", {})
        return {"id": m["id"], "thread_id": m.get("threadId"), "labels": m.get("labelIds", []),
                "internal_ms": int(m.get("internalDate", 0)), "headers": {k: v for k, v in hdrs.items()},
                "text": text(payload) or html(payload) or m.get("snippet", "")}


class Drive:
    B = "https://www.googleapis.com/drive/v3"
    U = "https://www.googleapis.com/upload/drive/v3"

    def __init__(self, auth):
        self.a = auth

    def folder(self, name="PlayWithYourBrain-temp"):
        q = f"name='{name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
        r = requests.get(f"{self.B}/files", headers=self.a.h(), params={"q": q, "fields": "files(id)"}, timeout=30).json()
        if r.get("files"):
            return r["files"][0]["id"]
        r = requests.post(f"{self.B}/files", headers=self.a.h(), json={"name": name, "mimeType": "application/vnd.google-apps.folder"}, timeout=30)
        r.raise_for_status()
        return r.json()["id"]

    def upload(self, path, name, folder_id, props=None):
        size = os.path.getsize(path)
        meta = {"name": name, "parents": [folder_id], "appProperties": props or {}}
        r = requests.post(f"{self.U}/files?uploadType=resumable&fields=id,webViewLink",
                          headers=self.a.h({"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}),
                          json=meta, timeout=60)
        r.raise_for_status()
        with open(path, "rb") as f:
            r2 = requests.put(r.headers["Location"], data=f, headers={"Content-Length": str(size)}, timeout=600)
        r2.raise_for_status()
        return r2.json()

    def download(self, file_id, dest):
        with requests.get(f"{self.B}/files/{file_id}", headers=self.a.h(), params={"alt": "media"}, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        return dest

    def delete(self, file_id):
        """Permanent delete (bypasses trash, so it frees quota immediately)."""
        r = requests.delete(f"{self.B}/files/{file_id}", headers=self.a.h(), timeout=30)
        return r.status_code in (204, 404)

    def exists(self, file_id):
        r = requests.get(f"{self.B}/files/{file_id}", headers=self.a.h(), params={"fields": "id,trashed"}, timeout=30)
        return r.status_code == 200 and not r.json().get("trashed")

    def list_batch(self, folder_id, batch_id):
        q = f"'{folder_id}' in parents and appProperties has {{ key='batch' and value='{batch_id}' }} and trashed=false"
        r = requests.get(f"{self.B}/files", headers=self.a.h(), params={"q": q, "fields": "files(id,name)"}, timeout=30)
        return r.json().get("files", [])


class YouTube:
    B = "https://www.googleapis.com/youtube/v3"
    U = "https://www.googleapis.com/upload/youtube/v3/videos"

    def __init__(self, auth):
        self.a = auth

    def my_channel(self):
        r = requests.get(f"{self.B}/channels", headers=self.a.h(), params={"part": "snippet,status", "mine": "true"}, timeout=30)
        r.raise_for_status()
        items = r.json().get("items", [])
        if not items:
            return None
        c = items[0]
        return {"id": c["id"], "title": c["snippet"]["title"], "handle": c["snippet"].get("customUrl", ""),
                "url": f"https://www.youtube.com/channel/{c['id']}"}

    def start_upload(self, path, snippet, status):
        size = os.path.getsize(path)
        r = requests.post(f"{self.U}?uploadType=resumable&part=snippet,status",
                          headers=self.a.h({"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}),
                          json={"snippet": snippet, "status": status}, timeout=60)
        r.raise_for_status()
        return r.headers["Location"]

    def send_file(self, session, path):
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            r = requests.put(session, data=f, headers=self.a.h({"Content-Length": str(size), "Content-Type": "video/mp4"}), timeout=900)
        r.raise_for_status()
        return r.json()

    def session_status(self, session, path):
        """After a timeout: ask the upload session what it has (avoids duplicate uploads)."""
        size = os.path.getsize(path)
        r = requests.put(session, headers=self.a.h({"Content-Range": f"bytes */{size}", "Content-Length": "0"}), timeout=60)
        if r.status_code in (200, 201):
            return {"done": True, "video": r.json()}
        if r.status_code == 308:
            rng = r.headers.get("Range", "bytes=0--1")
            return {"done": False, "received": int(rng.split("-")[-1]) + 1}
        return {"done": False, "received": 0, "expired": r.status_code == 404}

    def video(self, vid):
        r = requests.get(f"{self.B}/videos", headers=self.a.h(),
                         params={"part": "status,processingDetails,snippet", "id": vid}, timeout=30)
        r.raise_for_status()
        it = r.json().get("items", [])
        return it[0] if it else None

    def set_public(self, vid):
        r = requests.put(f"{self.B}/videos", headers=self.a.h(), params={"part": "status"}, timeout=30,
                         json={"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}})
        r.raise_for_status()
        return r.json().get("status", {}).get("privacyStatus") == "public"

    def delete(self, vid):
        return requests.delete(f"{self.B}/videos", headers=self.a.h(), params={"id": vid}, timeout=30).status_code in (204, 404)

    def analytics(self, ids, start, end):
        r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=self.a.h(), params={
            "ids": "channel==MINE", "startDate": start, "endDate": end, "dimensions": "video",
            "metrics": "views,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained",
            "filters": "video==" + ",".join(ids)}, timeout=30)
        if r.status_code != 200:
            return {"error": r.status_code}
        j = r.json()
        cols = [c["name"] for c in j.get("columnHeaders", [])]
        return {row[0]: dict(zip(cols, row)) for row in j.get("rows", [])}
