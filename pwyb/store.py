"""Shared structured state (JSON in the repo) + append-only logs. Secrets never go here."""
import json
import re
from datetime import datetime, timezone
from . import config as cfg

BATCHES = cfg.STATE / "batches"
REGISTRY = cfg.STATE / "registry.jsonl"
LOGS = cfg.ROOT / "logs"
SECRET_PAT = re.compile(r"(ya29\.[\w\-]+|EAA[\w]+|1//[\w\-]+|access_token=[^&\s]+)")


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


EMAIL_PAT = re.compile(r"\b([A-Za-z0-9])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def mask_email(s):
    return EMAIL_PAT.sub(lambda m: f"{m.group(1)}***@{m.group(2)}", str(s))


def scrub(s):
    return mask_email(SECRET_PAT.sub("[redacted]", str(s)))


def log(event, **kw):
    LOGS.mkdir(parents=True, exist_ok=True)
    t = now_utc()
    line = {"t": iso(t), "bkk": t.astimezone(cfg.TZ).strftime("%Y-%m-%d %H:%M:%S"), "event": event,
            **{k: scrub(v) if isinstance(v, str) else (json.loads(scrub(json.dumps(v, ensure_ascii=False)))
                                                     if isinstance(v, (list, dict)) else v) for k, v in kw.items()}}
    with open(LOGS / f"{t.astimezone(cfg.TZ):%Y-%m-%d}.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(f"[{line['bkk']}] {event} " + " ".join(f"{k}={line[k]}" for k in kw if k != "body"), flush=True)


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


def save_batch(b):
    BATCHES.mkdir(parents=True, exist_ok=True)
    (BATCHES / f"{b['date']}.json").write_text(json.dumps(_clean(b), indent=2, ensure_ascii=False))


def load_batch(date):
    p = BATCHES / f"{date}.json"
    return json.loads(p.read_text()) if p.exists() else None


def all_batches():
    if not BATCHES.exists():
        return []
    return [json.loads(p.read_text()) for p in sorted(BATCHES.glob("*.json"))]


def registry():
    if not REGISTRY.exists():
        return []
    return [json.loads(l) for l in REGISTRY.read_text().splitlines() if l.strip()]


def add_registry(entry):
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    with open(REGISTRY, "a") as f:
        f.write(json.dumps(_clean(entry), ensure_ascii=False) + "\n")


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()
