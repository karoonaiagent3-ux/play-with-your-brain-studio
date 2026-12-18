"""Approval & Publishing Manager: approval email, reply handling, native scheduling on
YouTube (publishAt) and Facebook (scheduled_publish_time), verification, cleanup."""
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from . import config as cfg, store, emailer, approval, services
sha256 = store.sha256  # kept light: approvals/email jobs do not install the render stack

TERMINAL = {"PUBLISHED", "SKIPPED", "CANCELLED", "DISABLED", "FAILED_FINAL"}


def _dt(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _sender(svc):
    try:
        return svc["mail"].profile().get("emailAddress", cfg.APPROVER_EMAIL)
    except Exception:
        return cfg.APPROVER_EMAIL


def alert(batch, subject, lines, svc=None):
    svc = svc or services.get()
    key = subject + "|" + "|".join(lines)
    if key in batch.setdefault("alerts", []):
        return
    msg = emailer.build_alert(subject, lines, _sender(svc), batch, reply_to=batch.get("email", {}).get("rfc_message_id"))
    r = svc["mail"].send(msg.as_bytes(), thread_id=batch.get("email", {}).get("thread_id"))
    batch.setdefault("email", {}).setdefault("bot_ids", []).append(r["id"])
    batch["alerts"].append(key)
    store.log("alert.sent", batch=batch["batch_id"], subject=subject)


def _local_copy(svc, clip, work):
    work.mkdir(parents=True, exist_ok=True)
    p = work / f"{clip['clip_id']}.mp4"
    if not p.exists():
        svc["drive"].download(clip["drive_file_id"], p)
    return p


def _thumb(path, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
                          "-vf", "scale=270:480", "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True)
    return out.stdout


def send_approval(day=None):
    svc = services.get()
    day = day or datetime.now(cfg.TZ).date().isoformat()
    b = store.load_batch(day)
    if not b:
        store.log("approval.no_batch", date=day); return None
    if b.get("email", {}).get("id"):
        resend = os.environ.get("RESEND", "").lower() == "true"
        if resend and b.get("status") == "EMAIL_SENT" and not b.get("decisions"):
            # the first email bounced or never arrived: send a fresh request (old thread no longer counts)
            b.setdefault("old_emails", []).append(b.pop("email"))
            store.log("approval.resend", batch=b["batch_id"])
        else:
            store.log("approval.already_sent", batch=b["batch_id"]); return b
    for c in b["clips"]:
        for p, st in c["platforms"].items():
            mode = svc["yt_mode"] if p == "youtube" else svc["fb_mode"]
            if mode == "disabled":
                st.update(state="DISABLED", note="ยังไม่เปิดการโพสต์อัตโนมัติ" + (" (รอ YouTube API audit)" if p == "youtube" else ""))
            elif mode == "misconfigured":
                st.update(state="PENDING", note="สิทธิ์ API ยังไม่ครบ")
    thumbs = {}
    work = cfg.WORK / b["batch_id"]
    for c in b["clips"]:
        try:
            hook_t = min(1.5, c["timeline"][0]["end"] - 0.2)
            thumbs[c["n"]] = _thumb(_local_copy(svc, c, work), hook_t)
        except Exception as e:
            store.log("approval.thumb_fail", clip=c["clip_id"], err=str(e)[:100])
    if not b["clips"]:
        alert(b, "วันนี้ผลิตคลิปผ่าน QC ไม่ได้", ["ไม่มีคลิปที่ผ่าน QC วันนี้ ระบบจะไม่โพสต์"], svc)
        b["status"] = "EMPTY"; store.save_batch(b); return b
    msg = emailer.build_approval(b, _sender(svc), thumbs)
    r = svc["mail"].send(msg.as_bytes())
    now = store.now_utc()
    b["email"] = {"id": r["id"], "thread_id": r["thread_id"], "rfc_message_id": r.get("rfc_message_id") or msg["Message-ID"],
                  "batch_id": b["batch_id"], "sent_at": store.iso(now), "sent_ms": int(now.timestamp() * 1000),
                  "sent_bkk": now.astimezone(cfg.TZ).strftime("%H:%M:%S"), "bot_ids": [r["id"]]}
    b["status"] = "EMAIL_SENT"
    store.save_batch(b)
    late = (now.astimezone(cfg.TZ) - datetime.combine(now.astimezone(cfg.TZ).date(), cfg.APPROVAL_EMAIL_TIME, cfg.TZ)).total_seconds() / 60
    store.log("approval.sent", batch=b["batch_id"], to=cfg.APPROVER_EMAIL, minutes_after_1100=round(late, 1),
              clips=len(b["clips"]), real_mail=svc["google_real"])
    return b


def open_batches(now=None):
    now = now or store.now_utc()
    out = []
    for b in store.all_batches():
        if b.get("status") in ("EMAIL_SENT", "DECIDED") and (now - _dt(b["produced_at"])) < timedelta(hours=cfg.RETENTION_HOURS):
            out.append(b)
    return out


def check_replies(b, svc):
    if not b.get("email", {}).get("thread_id"):
        return  # approved directly by the owner (no approval email for this batch)
    msgs = svc["mail"].thread_messages(b["email"]["thread_id"])
    for m in sorted(msgs, key=lambda x: x["internal_ms"]):
        if m["id"] in b["processed_msgs"]:
            continue  # idempotent: each reply is handled once
        b["processed_msgs"].append(m["id"])
        ok, why = approval.authenticate(m, b["email"])
        if not ok:
            if why not in ("this is the request email itself", "automatic message from the bot"):
                store.log("reply.ignored", batch=b["batch_id"], msg=m["id"], reason=why)
            continue
        cmds, problems = approval.parse_commands(m["text"], len(b["clips"]))
        entry = {"msg": m["id"], "at": store.iso(datetime.fromtimestamp(m["internal_ms"] / 1000, timezone.utc)),
                 "auth": why, "commands": cmds, "problems": problems}
        b["decisions"].append(entry)
        if problems:
            store.log("reply.unclear", batch=b["batch_id"], msg=m["id"], problems=problems,
                      first_line=store.scrub(approval.new_text(m["text"]).strip().split("\n")[0][:60]))
            alert(b, "ไม่เข้าใจคำตอบอนุมัติ", ["ระบบยังไม่ทำอะไร เพราะคำตอบไม่ชัดเจน: " + "; ".join(problems),
                                               "กรุณาตอบใหม่บรรทัดแรก เช่น APPROVE / APPROVE 1,3 / REJECT / HOLD 2"], svc)
            continue
        changes = approval.apply(b, cmds, m["id"])
        entry["changes"] = changes
        b["status"] = "DECIDED"
        store.log("reply.applied", batch=b["batch_id"], msg=m["id"], changes=changes, auth=why)


def _cancel_remote(svc, c, p, st):
    try:
        if p == "youtube" and st.get("remote_id"):
            svc["yt"].delete(st["remote_id"])
        if p == "facebook" and st.get("remote_id"):
            svc["fb"].delete(st["remote_id"])
        st.update(state="CANCELLED", note="ยกเลิกตามคำสั่งเจ้าของ")
        store.log("post.cancelled", clip=c["clip_id"], platform=p)
    except Exception as e:
        st.update(error=str(e)[:200]); store.log("post.cancel_failed", clip=c["clip_id"], platform=p, err=str(e)[:200])


def _upload_youtube(svc, c, path, st, slot):
    yt = svc["yt"]
    if st.get("upload_session") and not st.get("remote_id"):
        s = yt.session_status(st["upload_session"], path)  # timeout recovery: no double upload
        if s.get("done"):
            st["remote_id"] = s["video"]["id"]
    if not st.get("remote_id"):
        snippet = {"title": c["meta"]["yt_title"], "description": c["meta"]["yt_description"],
                   "tags": c["meta"]["yt_tags"], "categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en"}
        status = {"privacyStatus": "private", "publishAt": store.iso(slot), "selfDeclaredMadeForKids": False,
                  "containsSyntheticMedia": False}
        st["upload_session"] = yt.start_upload(path, snippet, status)
        store.log("youtube.session", clip=c["clip_id"], idem=st["idem_key"])
        v = yt.send_file(st["upload_session"], path)
        st["remote_id"] = v["id"]
    st.update(state="SCHEDULED", scheduled_for=store.iso(slot), url=f"https://youtube.com/shorts/{st['remote_id']}")


def _upload_facebook(svc, c, path, st, slot):
    fb = svc["fb"]
    if st.get("remote_id"):
        s = fb.status(st["remote_id"]).get("status", {})  # resume or finish an earlier attempt
        up = s.get("uploading_phase", {}).get("status")
        if up != "complete" and s.get("video_status") not in ("ready", "processing"):
            fb.upload(st["remote_id"], path, offset=int(s.get("uploading_phase", {}).get("bytes_transfered", 0) or 0))
    else:
        st["remote_id"] = fb.start()
        store.log("facebook.session", clip=c["clip_id"], idem=st["idem_key"])
        fb.upload(st["remote_id"], path)
    wait = (slot - store.now_utc()).total_seconds()
    if wait > 11 * 60:
        fb.finish(st["remote_id"], c["meta"]["fb_caption"], publish_unix=slot.timestamp())
    else:
        # too close for Facebook scheduling (needs >10 min): hold until the slot, then publish now
        import time
        time.sleep(max(0, wait))
        fb.finish(st["remote_id"], c["meta"]["fb_caption"])
    st.update(state="SCHEDULED", scheduled_for=store.iso(slot))


def schedule_approved(b, svc, now):
    work = cfg.WORK / b["batch_id"]
    late = []
    for c in b["clips"]:
        if c.get("asap") and c["approval"] == "APPROVED" and not c.get("slot_fixed"):
            # one-off test batch: owner-given times (asap_slots) or about 30 min after the approval is read
            given = (b.get("asap_slots") or [None] * 3)[c["n"] - 1]
            s = _dt(given) if given else (now + timedelta(minutes=cfg.MIN_LEAD_MINUTES + 10 + 5 * (c["n"] - 1))).replace(second=0, microsecond=0)
            c.update(slot_utc=store.iso(s), slot_local=s.astimezone(cfg.TZ).strftime("%H:%M"), slot_fixed=True)
        slot = _dt(c["slot_utc"])
        for p, st in c["platforms"].items():
            if c["approval"] in ("REJECTED", "HELD"):
                if st["state"] == "SCHEDULED" and now < slot:
                    _cancel_remote(svc, c, p, st)
                elif st["state"] in ("PENDING", "FAILED"):
                    st.update(state="SKIPPED" if c["approval"] == "REJECTED" else "PENDING",
                              note="ไม่อนุมัติ" if c["approval"] == "REJECTED" else "พักไว้")
                continue
            if c["approval"] != "APPROVED" or st["state"] not in ("PENDING", "FAILED", "UPLOADING"):
                continue
            mode = svc["yt_mode"] if p == "youtube" else svc["fb_mode"]
            if mode == "disabled":
                st.update(state="DISABLED"); continue
            if mode == "misconfigured":
                st.update(state="FAILED_FINAL", note="ยังไม่ได้ใส่สิทธิ์ API")
                late.append(f"คลิป {c['n']} {p}: ยังไม่ได้ตั้งค่าสิทธิ์ API จึงไม่โพสต์"); continue
            lead = -2 if c.get("asap") else cfg.MIN_LEAD_MINUTES  # test batch may publish right at its time
            if now > slot - timedelta(minutes=lead):
                st.update(state="SKIPPED", note="อนุมัติหรือเตรียมไม่ทันเวลานำขั้นต่ำ")
                late.append(f"คลิป {c['n']} รอบ {c['slot_local']} น. ({p}) ถูกข้าม: อนุมัติ/อัปโหลดไม่ทัน {cfg.MIN_LEAD_MINUTES} นาทีก่อนเวลา")
                continue
            try:
                path = _local_copy(svc, c, work)
                if sha256(path) != c.get("approved_sha256") or c["meta_version"] != c.get("approved_meta"):
                    st.update(state="FAILED_FINAL", note="ไฟล์หรือข้อความเปลี่ยนหลังอนุมัติ")
                    late.append(f"คลิป {c['n']}: ไฟล์ไม่ตรงกับที่อนุมัติ จึงไม่โพสต์"); continue
                st["state"] = "UPLOADING"; st["attempts"] += 1
                store.save_batch(b)  # persist idempotency info before the network call
                (_upload_youtube if p == "youtube" else _upload_facebook)(svc, c, path, st, slot)
                st["uploaded_at"] = store.iso(store.now_utc())
                st.pop("error", None)
                store.log("post.scheduled", clip=c["clip_id"], platform=p, slot_bkk=c["slot_local"],
                          remote=st.get("remote_id"), mode=mode)
            except Exception as e:
                st.update(state="FAILED", error=store.scrub(str(e))[:300])
                store.log("post.failed", clip=c["clip_id"], platform=p, attempt=st["attempts"], err=str(e)[:200])
                if st["attempts"] >= cfg.MAX_RETRIES:
                    st["state"] = "FAILED_FINAL"
                    late.append(f"คลิป {c['n']} {p}: อัปโหลดไม่สำเร็จ {st['attempts']} ครั้ง ({st['error'][:120]})")
            store.save_batch(b)
    if late:
        alert(b, "มีบางรอบไม่ได้โพสต์", late, svc)


def run_approvals():
    svc = services.get()
    now = store.now_utc()
    for b in open_batches(now):
        check_replies(b, svc)
        schedule_approved(b, svc, now)
        store.save_batch(b)


def verify_and_cleanup():
    svc = services.get()
    now = store.now_utc()
    for b in store.all_batches():
        if b.get("status") in ("CLOSED",):
            continue
        changed = False
        for c in b["clips"]:
            slot = _dt(c["slot_utc"])
            for p, st in c["platforms"].items():
                if st["state"] != "SCHEDULED" or now < slot + timedelta(minutes=3):
                    continue
                try:
                    if p == "youtube":
                        v = svc["yt"].video(st["remote_id"])
                        if v and v["status"].get("privacyStatus") != "public" and v["status"].get("uploadStatus") == "processed":
                            # publishAt did not flip it (or flipped late): make the approved video public now
                            if svc["yt"].set_public(st["remote_id"]):
                                store.log("youtube.made_public", clip=c["clip_id"], video=st["remote_id"])
                                v = svc["yt"].video(st["remote_id"])
                        if v and v["status"].get("privacyStatus") == "public":
                            st.update(state="PUBLISHED", published_at=v.get("snippet", {}).get("publishedAt"))
                        elif now > slot + timedelta(minutes=45):
                            st.update(state="NEEDS_CHECK", note="ยังเป็น private หลังเวลา (อาจติด API audit)")
                    else:
                        s = svc["fb"].status(st["remote_id"])
                        ph = s.get("status", {}).get("publishing_phase", {})
                        if ph.get("publish_status") == "published":
                            st.update(state="PUBLISHED", url=s.get("permalink_url"), published_at=ph.get("publish_time"))
                        elif now > slot + timedelta(minutes=45):
                            st.update(state="NEEDS_CHECK", note=f"สถานะ {ph}")
                    store.log("post.verify", clip=c["clip_id"], platform=p, state=st["state"])
                    changed = True
                except Exception as e:
                    store.log("post.verify_error", clip=c["clip_id"], platform=p, err=str(e)[:200])
            needs = [f"คลิป {c['n']} {p}: {st.get('note', '')}" for p, st in c["platforms"].items() if st["state"] == "NEEDS_CHECK"]
            if needs:
                alert(b, "ต้องตรวจสถานะโพสต์", needs, svc)
            # cleanup rules
            states = {st["state"] for st in c["platforms"].values()}
            all_published = states == {"PUBLISHED"}  # if a platform is disabled, keep the file for manual posting until retention ends
            expired = (now - _dt(b["produced_at"])) > timedelta(hours=cfg.RETENTION_HOURS)
            busy = states & {"SCHEDULED", "UPLOADING", "FAILED"}
            if not c.get("cleaned_at") and c.get("drive_file_id") and (all_published or (expired and not busy)):
                ok = svc["drive"].delete(c["drive_file_id"])
                gone = not svc["drive"].exists(c["drive_file_id"])
                c["cleaned_at"] = store.iso(now) if (ok and gone) else None
                c["preview_link"] = None if gone else c["preview_link"]
                for st in c["platforms"].values():
                    if st["state"] == "PUBLISHED":
                        st["file"] = "CLEANED"
                store.log("cleanup.clip", clip=c["clip_id"], deleted=ok, verified_gone=gone,
                          reason="published on both" if all_published else "retention expired")
                changed = True
        if b["clips"] and all(c.get("cleaned_at") for c in b["clips"]):
            b["status"] = "CLOSED"; changed = True
        if changed:
            store.save_batch(b)
    for d in cfg.WORK.glob("B*"):  # local render cache / downloaded copies on the runner
        shutil.rmtree(d, ignore_errors=True)
