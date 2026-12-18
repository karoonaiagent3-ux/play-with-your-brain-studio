"""Showrunner: plans the day (3 different mechanisms), drives Designer -> Script ->
Producer -> QC, retries failed clips with NEW designs, and never pads the day with repeats."""
import os
import hashlib
import json
import random
import shutil
from datetime import datetime, date as Date, timedelta
from . import config as cfg, store, render, qc, ai
from .mechanisms import ALL
from . import services

HASHTAGS = "#opticalillusion #illusion #braintest #eyetest #puzzle #shorts"


def plan_mechanisms(day, registry, rng):
    last_used = {m: "0000" for m in ALL}
    for r in registry:
        if r["mech"] in last_used:   # retired mechanisms stay in the registry but are no longer planned
            last_used[r["mech"]] = max(last_used[r["mech"]], r["date"])
    yesterday = (Date.fromisoformat(day) - timedelta(days=1)).isoformat()
    names = list(ALL)
    rng.shuffle(names)
    names.sort(key=lambda m: (last_used[m] >= yesterday, last_used[m]))
    return names


def build_meta(mech, spec, segs, rng):
    m = mech.meta(spec, rng)
    extra = ""
    if spec["structure"]["mech"] in ("adaptation", "bistable", "stillmotion"):
        extra = "\nNote: contains steady moving patterns. Look away if it makes you uncomfortable."
    yt_desc = (f"{m['caption']}\n\n{cfg.TAGLINE} New brain puzzles every day on {cfg.BRAND}.\n"
               f"Voiceover: text-to-speech. Graphics and music: original, made for this channel.{extra}\n\n{HASHTAGS}")
    fb_cap = f"{m['caption']} {cfg.TAGLINE}\n\n{HASHTAGS.replace(' #shorts', ' #reels')}"
    meta = {"yt_title": m["title"][:95], "yt_description": yt_desc, "yt_tags": m["tags"] + ["optical illusion", "brain games"],
            "fb_caption": fb_cap}
    version = hashlib.sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()[:16]
    return meta, version


sha256 = store.sha256


def produce(day=None, n_clips=cfg.CLIPS_PER_DAY, upload=True):
    day = day or datetime.now(cfg.TZ).date().isoformat()
    existing = store.load_batch(day)
    if existing:
        store.log("produce.skip", date=day, reason="batch already exists", batch=existing["batch_id"])
        return existing
    svc = services.get()
    reg = store.registry()
    rng = random.Random(f"pwyb-{day}")
    batch_id = f"B{day.replace('-', '')}-{hashlib.sha1(day.encode()).hexdigest()[:4].upper()}"
    order = plan_mechanisms(day, reg, rng)
    store.log("showrunner.plan", date=day, batch=batch_id, order=order[:5])
    work = cfg.WORK / batch_id
    work.mkdir(parents=True, exist_ok=True)
    folder = svc["drive"].folder() if upload else None
    clips, today_fps, used_mechs = [], set(), set()
    reg_fps = {r["fingerprint"] for r in reg}
    voice = cfg.VOICES[0]
    for n in range(1, n_clips + 1):
        done = None
        candidates = [m for m in order if m not in used_mechs]
        for attempt in range(3):
            if not candidates:
                break
            mname = candidates[0] if attempt < 2 else (candidates[1] if len(candidates) > 1 else candidates[0])
            mech = ALL[mname]
            spec = mech.design(rng, reg_fps | today_fps)
            if not spec:
                store.log("designer.exhausted", mech=mname)
                candidates.remove(mname); continue
            segs = mech.script(spec, rng)
            segs = ai.polish_script(spec, segs) or segs
            meta, mver = build_meta(mech, spec, segs, rng)
            clip_id = f"{batch_id}-{n}"
            out = work / f"{clip_id}.mp4"
            info = render.render(mech, spec, segs, voice, out, work / f"r{n}", random.Random(f"{clip_id}-{attempt}"))
            report = qc.review(out, spec, segs, meta, mech, info, reg, today_fps, ai=ai.review if ai.enabled() else None)
            store.log("qc.result", clip=clip_id, attempt=attempt + 1, mech=mname, passed=report["pass"],
                      issues=report["issues"], warnings=report["warnings"])
            if report["pass"]:
                done = (mech, spec, segs, meta, mver, info, report, out, clip_id)
                break
        if not done:
            store.log("showrunner.clip_missing", slot=n, reason="no design passed QC after retries")
            continue
        mech, spec, segs, meta, mver, info, report, out, clip_id = done
        used_mechs.add(mech.name); today_fps.add(spec["fingerprint"])
        digest = sha256(out)
        up = svc["drive"].upload(out, f"{clip_id}.mp4", folder, {"batch": batch_id, "clip": clip_id, "pwyb": "1"}) if upload else {}
        slot = cfg.SLOTS[n - 1]
        slot_dt = datetime.combine(Date.fromisoformat(day), slot, cfg.TZ)
        clip = {
            "n": n, "clip_id": clip_id, "mech": mech.name, "family": mech.family,
            "structure": spec["structure"], "fingerprint": spec["fingerprint"], "solution": spec.get("solution"),
            "observe": spec.get("observe"), "hook": segs[0].say.replace("*", ""),
            "reveal": next((s.say for s in segs if s.id == "answer"), "").replace("*", ""),
            "script": [{"id": s.id, "say": s.say, "state": s.state} for s in segs], "timeline": info["timeline"],
            "duration": round(info["duration"], 2), "voice": voice, "meta": meta, "meta_version": mver,
            "sha256": digest, "size_mb": report["checks"]["format"]["size_mb"], "qc": report,
            "drive_file_id": up.get("id"), "preview_link": up.get("webViewLink"),
            "slot_local": slot.strftime("%H:%M"), "slot_utc": store.iso(slot_dt),
            "approval": "PENDING",
            **({"asap": True, "slot_local": "ราว 30 นาทีหลังอนุมัติ"} if os.environ.get("ASAP", "").lower() == "true" else {}),
            "platforms": {p: {"state": "PENDING", "attempts": 0, "idem_key": f"{day}:{clip_id}:{p}"}
                          for p in ("youtube", "facebook")},
        }
        clips.append(clip)
        store.add_registry({"date": day, "batch": batch_id, "clip_id": clip_id, "mech": mech.name,
                            "fingerprint": spec["fingerprint"], "structure": spec["structure"],
                            "layout": spec["structure"].get("layout") or spec["structure"].get("grid"),
                            "solution": spec.get("solution"), "reveal": clip["reveal"], "hook": clip["hook"],
                            "image_hash": report["checks"]["image_hash"], "title": meta["yt_title"]})
        store.log("clip.ready", clip=clip_id, mech=mech.name, duration=clip["duration"], sha=digest[:12],
                  drive=bool(up))
    batch = {"batch_id": batch_id, "date": day, "weekday": Date.fromisoformat(day).weekday(),
             "status": "PRODUCED", "produced_at": store.iso(store.now_utc()), "dry_run": cfg.DRY_RUN,
             "clips": clips, "decisions": [], "processed_msgs": [], "alerts": []}
    store.save_batch(batch)
    store.log("produce.done", batch=batch_id, clips=len(clips), wanted=n_clips)
    return batch
