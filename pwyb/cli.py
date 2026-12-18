"""Command line used by GitHub Actions:  python -m pwyb.cli <command>"""
import json
import sys
from datetime import datetime
from . import config as cfg, store, services


def verify_accounts():
    svc = services.get()
    res = {"checked_at": store.iso(store.now_utc()), "dry_run": cfg.DRY_RUN,
           "youtube_mode": svc["yt_mode"], "facebook_mode": svc["fb_mode"], "google_mail": svc["google_real"]}
    problems = []
    if svc["google_real"]:
        try:
            mailbox = svc["mail"].profile().get("emailAddress")
            res["mailbox"] = store.mask_email(mailbox)
        except Exception as e:
            problems.append(f"Gmail: {e}")
    yt = svc.get("yt_readonly")
    if yt:
        try:
            ch = yt.my_channel(); res["youtube_channel"] = ch
            exp = cfg.YOUTUBE_CHANNEL_ID
            if exp and ch and ch["id"] != exp:
                problems.append(f"YouTube channel mismatch: token is for {ch['id']} ({ch['title']}), expected {exp}")
            if ch and "playwithyourbrain" not in (ch.get("handle", "") + ch["title"]).lower().replace(" ", ""):
                problems.append(f"YouTube channel name looks different: {ch['title']} {ch.get('handle')}")
        except Exception as e:
            problems.append(f"YouTube: {e}")
    fb = svc.get("fb_readonly")
    if fb:
        try:
            pg = fb.page_info(); res["facebook_page"] = pg
            if "playwithyourbrain" not in (pg.get("link", "") + pg.get("name", "")).lower().replace(" ", ""):
                problems.append(f"Facebook page looks different: {pg.get('name')} {pg.get('link')}")
            res["facebook_token"] = fb.token_info()
            tk = res["facebook_token"]
            exp = tk.get("expires_at")
            if exp not in (None, 0):
                problems.append("Facebook page token expires: use a never-expiring Page token")
            dax = tk.get("data_access_expires_at") or 0
            if dax and dax - datetime.now().timestamp() < 14 * 86400:
                problems.append("Facebook data access expires within 14 days: open the app once in Meta and "
                                "re-generate the Page token (see docs/SETUP_TH.md)")
            if tk.get("is_valid") is False:
                problems.append("Facebook page token is no longer valid: re-generate it")
        except Exception as e:
            problems.append(f"Facebook: {e}")
    res["problems"] = problems
    if problems and svc["google_real"] and not any(p.startswith("Gmail") for p in problems):
        try:
            from . import emailer
            lines = ["ระบบตรวจบัญชีประจำวันพบปัญหา (ยังไม่มีการโพสต์ที่ได้รับผลกระทบจนกว่าจะเลยรอบเวลา):", ""]
            lines += [f"- {p}" for p in problems]
            lines += ["", "วิธีแก้อยู่ใน docs/SETUP_TH.md หัวข้อ 'ต่ออายุ token'"]
            sender = mailbox or cfg.APPROVER_EMAIL
            svc["mail"].send(emailer.build_alert("แจ้งเตือน: token/บัญชีมีปัญหา", lines, sender).as_bytes())
            res["alert_sent"] = True
        except Exception as e:
            problems.append(f"alert email failed: {store.scrub(str(e))[:200]}")
    (cfg.STATE / "accounts.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    store.log("accounts.verified", problems=problems, yt=svc["yt_mode"], fb=svc["fb_mode"])
    return res


def platform_test():
    """Proves upload permissions WITHOUT publishing: Facebook reel as DRAFT, YouTube as private,
    then both are deleted. Uses a 5-second test card."""
    import subprocess
    from .google_api import GoogleAuth, YouTube
    from .facebook import Facebook
    out = cfg.WORK / "platform_test.mp4"
    cfg.WORK.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x180624:s=1080x1920:d=5:r=30",
                    "-f", "lavfi", "-i", "sine=f=440:d=5", "-vf", "drawtext=text='PWYB API TEST':fontcolor=white:fontsize=80:x=(w-tw)/2:y=(h-th)/2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest", str(out)], check=True)
    res = {}
    fb = Facebook()
    if fb.configured:
        try:
            vid = fb.start(); fb.upload(vid, out)
            r = __import__("requests").post(f"https://graph.facebook.com/{fb.v}/{fb.page}/video_reels", data={
                "upload_phase": "finish", "video_id": vid, "video_state": "DRAFT", "description": "API test (draft)",
                "access_token": fb.token}, timeout=60).json()
            res["facebook_draft_upload"] = bool(r.get("success"))
            res["facebook_deleted"] = fb.delete(vid)
        except Exception as e:
            res["facebook_error"] = store.scrub(str(e))[:300]
    else:
        res["facebook"] = "not configured"
    ga = GoogleAuth("YOUTUBE")
    if ga.configured and cfg.ENABLE_YOUTUBE:
        try:
            yt = YouTube(ga)
            s = yt.start_upload(out, {"title": "PWYB API test", "description": "test", "categoryId": "27"},
                                {"privacyStatus": "private", "selfDeclaredMadeForKids": False})
            v = yt.send_file(s, out)
            res["youtube_private_upload"] = v.get("id") is not None
            res["youtube_deleted"] = yt.delete(v["id"])
        except Exception as e:
            res["youtube_error"] = store.scrub(str(e))[:300]
    else:
        res["youtube"] = "skipped (set ENABLE_YOUTUBE=true after the API audit is approved)"
    store.log("platform.test", **{k: str(v) for k, v in res.items()})
    return res


def youtube_public_test(n="3"):
    """Owner-requested check: upload ONE approved clip of today's batch to YouTube as public,
    then read back what YouTube did with it (unaudited API projects get locked to private)."""
    import time
    from datetime import datetime
    from .google_api import GoogleAuth, YouTube
    from . import services
    svc = services.get()
    b = store.load_batch(datetime.now(cfg.TZ).date().isoformat())
    c = next(x for x in b["clips"] if str(x["n"]) == str(n))
    st = c["platforms"]["youtube"]
    if c["approval"] != "APPROVED":
        return {"error": "clip not approved"}
    if st.get("remote_id"):
        return {"error": "already uploaded", "id": st["remote_id"]}
    path = cfg.WORK / f"{c['clip_id']}.mp4"
    cfg.WORK.mkdir(parents=True, exist_ok=True)
    svc["drive"].download(c["drive_file_id"], path)
    if store.sha256(path) != c.get("approved_sha256"):
        return {"error": "file differs from approved file"}
    yt = YouTube(GoogleAuth("YOUTUBE"))
    m = c["meta"]
    s = yt.start_upload(path, {"title": m["yt_title"], "description": m["yt_description"], "tags": m["yt_tags"],
                               "categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                        {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False})
    v = yt.send_file(s, path)
    st.update(remote_id=v["id"], url=f"https://youtube.com/shorts/{v['id']}", uploaded_at=store.iso(store.now_utc()))
    info = {}
    for _ in range(12):
        time.sleep(15)
        it = yt.video(v["id"]) or {}
        info = {"privacy": it.get("status", {}).get("privacyStatus"), "upload": it.get("status", {}).get("uploadStatus"),
                "rejection": it.get("status", {}).get("rejectionReason"), "failure": it.get("status", {}).get("failureReason"),
                "processing": it.get("processingDetails", {}).get("processingStatus")}
        if info["upload"] in ("processed", "rejected", "failed"):
            break
    st.update(state="PUBLISHED" if info.get("privacy") == "public" else "RESTRICTED", yt_check=info,
              note="" if info.get("privacy") == "public" else "YouTube ล็อกเป็น private (โปรเจกต์ยังไม่ผ่าน API audit)")
    store.save_batch(b)
    store.log("youtube.public_test", clip=c["clip_id"], video=v["id"], **{k: str(x) for k, x in info.items()})
    return {"video": v["id"], **info}


def status():
    for b in store.all_batches()[-5:]:
        print(f"{b['date']} {b['batch_id']} {b['status']}")
        for c in b["clips"]:
            print(f"  #{c['n']} {c['mech']:<11} {c['approval']:<9} " +
                  " ".join(f"{p}={st['state']}" for p, st in c["platforms"].items()) +
                  f"  qc={'pass' if c['qc']['pass'] else 'FAIL'} cleaned={bool(c.get('cleaned_at'))}")


def crash_alert(cmd, err):
    """A pipeline step crashed: email the owner once per step, day and error, in Thai."""
    import traceback
    from datetime import date as _date
    try:
        key = f"{cmd}|{_date.today().isoformat()}|{type(err).__name__}: {err}"[:300]
        f = cfg.STATE / "crash_alerts.json"
        seen = json.loads(f.read_text()) if f.exists() else []
        if key in seen:
            return
        svc = services.get()
        if not svc["google_real"]:
            return
        from . import emailer
        from .publisher import _sender
        names = {"produce": "ผลิตคลิปประจำวัน (09:10)", "send-approval": "ส่งอีเมลขออนุมัติ (11:00)",
                 "approvals": "อ่านคำตอบอนุมัติ/ตั้งเวลาโพสต์", "verify": "ตรวจโพสต์และลบไฟล์"}
        lines = [f"ขั้นตอน '{names.get(cmd, cmd)}' ทำงานล้มเหลววันนี้ ระบบอาจยังไม่โพสต์จนกว่าจะแก้", "",
                 f"ข้อผิดพลาด: {store.scrub(f'{type(err).__name__}: {err}')[:300]}", "",
                 "ไม่ต้องตอบอีเมลนี้ ผู้ดูแลระบบจะตรวจและแก้ให้"]
        svc["mail"].send(emailer.build_alert("แจ้งเตือน: ระบบโพสต์คลิปทำงานผิดพลาด", lines, _sender(svc)).as_bytes())
        f.write_text(json.dumps((seen + [key])[-50:], ensure_ascii=False, indent=1))
        store.log("crash.alert_sent", cmd=cmd)
    except Exception as e2:
        store.log("crash.alert_failed", cmd=cmd, error=store.scrub(str(e2))[:200])
        traceback.print_exc()


def main(argv=None):
    argv = argv or sys.argv[1:]
    cmd = argv[0] if argv else "status"
    try:
        return _main(argv)
    except Exception as e:
        if cmd in ("produce", "send-approval", "approvals", "verify"):
            crash_alert(cmd, e)
        raise


def _main(argv):
    cmd = argv[0] if argv else "status"
    day = argv[1] if len(argv) > 1 else None
    if cmd == "produce":
        from .showrunner import produce; produce(day)
    elif cmd == "send-approval":
        from .publisher import send_approval; send_approval(day)
    elif cmd == "approvals":
        from .publisher import run_approvals; run_approvals()
    elif cmd == "verify":
        from .publisher import verify_and_cleanup; verify_and_cleanup()
    elif cmd == "analytics":
        from .analytics import run; run()
    elif cmd == "verify-accounts":
        r = verify_accounts()
        print(json.dumps(r, indent=2, ensure_ascii=False))
        if r["problems"]:
            return 1   # failed run -> GitHub also emails the repo owner, even if Gmail itself is broken
    elif cmd == "platform-test":
        print(json.dumps(platform_test(), indent=2, ensure_ascii=False))
    elif cmd == "youtube-public-test":
        print(json.dumps(youtube_public_test(day or "3"), indent=2, ensure_ascii=False))
    elif cmd == "status":
        status()
    else:
        print("commands: produce | send-approval | approvals | verify | analytics | verify-accounts | status"); return 2


if __name__ == "__main__":
    sys.exit(main())
