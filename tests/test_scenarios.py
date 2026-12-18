"""DRY-RUN scenario tests for approval, scheduling, retries and cleanup.
Run:  python -m unittest tests.test_scenarios -v   (no network, no real accounts)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="pwyb-test-"))
os.environ.update(DRY_RUN="true", PWYB_FORCE_FAKE_GOOGLE="1", PWYB_WORK=str(TMP / "work"))
sys.path.insert(0, str(ROOT))
from pwyb import config as cfg, store, services, publisher, approval  # noqa: E402
from pwyb.showrunner import sha256  # noqa: E402

cfg.STATE = TMP / "state"; store.BATCHES = cfg.STATE / "batches"; store.REGISTRY = cfg.STATE / "registry.jsonl"
store.LOGS = TMP / "logs"
APPROVER = cfg.APPROVER_EMAIL
DAY = "2026-12-20"


def bkk(h, m):
    return datetime(2026, 12, 20, h, m, tzinfo=cfg.TZ).astimezone(timezone.utc)


class Clock:
    t = bkk(10, 0)


store.now_utc = lambda: Clock.t


def tiny_mp4(path, color="red"):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={color}:s=108x192:d=1", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(path)], check=True)


def make_batch(day=DAY, n=3):
    svc = services.get()
    clips = []
    bid = f"B{day.replace('-', '')}-TEST"
    for i in range(1, n + 1):
        p = TMP / f"{bid}-{i}.mp4"; tiny_mp4(p, ["red", "green", "blue"][i - 1])
        up = svc["drive"].upload(p, p.name, "f", {"batch": bid, "clip": f"{bid}-{i}"})
        slot = datetime.combine(datetime.fromisoformat(day).date(), cfg.SLOTS[i - 1], cfg.TZ)
        clips.append({"n": i, "clip_id": f"{bid}-{i}", "mech": "length", "family": "x", "hook": "Pick the longer line.",
                      "timeline": [{"end": 2}], "duration": 45, "meta": {"yt_title": f"T{i}", "yt_description": "d",
                      "yt_tags": [], "fb_caption": "c"}, "meta_version": f"m{i}", "sha256": sha256(p),
                      "qc": {"pass": True, "issues": [], "warnings": []}, "drive_file_id": up["id"],
                      "preview_link": up["webViewLink"], "slot_local": cfg.SLOTS[i - 1].strftime("%H:%M"),
                      "slot_utc": store.iso(slot), "approval": "PENDING",
                      "platforms": {pl: {"state": "PENDING", "attempts": 0, "idem_key": f"{day}:{i}:{pl}"} for pl in ("youtube", "facebook")}})
    b = {"batch_id": bid, "date": day, "weekday": 6, "status": "PRODUCED", "produced_at": store.iso(Clock.t),
         "clips": clips, "decisions": [], "processed_msgs": [], "alerts": []}
    store.save_batch(b)
    return b


def reply(b, text, sender=APPROVER, sent=True, quoted="", bot=False, mid=None, minutes=5, extra_hdr=None):
    """Append a message to the fake inbox in the batch's thread."""
    inbox = services.get()["mail"].inbox
    msgs = json.loads(inbox.read_text()) if inbox.exists() else []
    b = store.load_batch(b["date"])
    hdr = {"from": [f"Someone <{sender}>"], "subject": [f"Re: [x] Batch {b['batch_id']}"],
           "in-reply-to": [b["email"]["rfc_message_id"]], "references": [b["email"]["rfc_message_id"]]}
    if bot:
        hdr["x-pwyb-bot"] = ["alert"]
    hdr.update(extra_hdr or {})
    m = {"id": mid or f"r{len(msgs) + 1}", "thread_id": b["email"]["thread_id"], "labels": ["SENT"] if sent else ["INBOX"],
         "internal_ms": int((Clock.t + timedelta(minutes=minutes)).timestamp() * 1000), "headers": hdr,
         "text": text + ("\n\nOn Sun, Dec 20, 2026 at 11:00 AM bot wrote:\n" + quoted if quoted else "")}
    msgs.append(m)
    inbox.write_text(json.dumps(msgs))
    return m


def states(day=DAY):
    b = store.load_batch(day)
    return [(c["approval"], c["platforms"]["youtube"]["state"], c["platforms"]["facebook"]["state"]) for c in b["clips"]]


class Scenarios(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(TMP / "state", ignore_errors=True)
        shutil.rmtree(TMP / "work", ignore_errors=True)
        services.reset(); services.FAIL.spec.clear()
        Clock.t = bkk(10, 0)
        self.b = make_batch()
        Clock.t = bkk(11, 0)
        publisher.send_approval(DAY)
        Clock.t = bkk(11, 30)

    def test_01_approve_all(self):
        reply(self.b, "APPROVE")
        publisher.run_approvals()
        self.assertEqual(states(), [("APPROVED", "SCHEDULED", "SCHEDULED")] * 3)

    def test_02_partial(self):
        reply(self.b, "APPROVE 1,3")
        publisher.run_approvals()
        s = states()
        self.assertEqual(s[0], ("APPROVED", "SCHEDULED", "SCHEDULED"))
        self.assertEqual(s[1], ("PENDING", "PENDING", "PENDING"))
        self.assertEqual(s[2], ("APPROVED", "SCHEDULED", "SCHEDULED"))

    def test_03_other_sender_ignored(self):
        reply(self.b, "APPROVE", sender="attacker@example.com", sent=False,
              extra_hdr={"authentication-results": ["mx.google.com; dkim=pass; spf=pass; dmarc=pass"]})
        publisher.run_approvals()
        self.assertEqual(states(), [("PENDING", "PENDING", "PENDING")] * 3)

    def test_04_spoofed_approver_without_dkim_ignored(self):
        reply(self.b, "APPROVE", sent=False, extra_hdr={"authentication-results": ["mx.google.com; dkim=fail; spf=softfail"]})
        publisher.run_approvals()
        self.assertEqual(states()[0][0], "PENDING")

    def test_05_inbound_verified_approver_ok(self):
        reply(self.b, "อนุมัติ", sent=False, extra_hdr={"authentication-results": ["mx.google.com; dkim=pass header.i=@gmail.com; dmarc=pass"]})
        publisher.run_approvals()
        self.assertEqual(states()[0], ("APPROVED", "SCHEDULED", "SCHEDULED"))

    def test_06_duplicate_reply_processed_once(self):
        reply(self.b, "APPROVE 1")
        publisher.run_approvals(); publisher.run_approvals()
        b = store.load_batch(DAY)
        self.assertEqual(len(b["decisions"]), 1)
        self.assertEqual(b["clips"][0]["platforms"]["youtube"]["attempts"], 1)

    def test_07_quoted_text_is_not_a_command(self):
        reply(self.b, "Looks good to me", quoted="> APPROVE\n> REJECT")
        publisher.run_approvals()
        b = store.load_batch(DAY)
        self.assertEqual(states()[0][0], "PENDING")
        self.assertTrue(any("ไม่เข้าใจ" in a for a in b["alerts"]))

    def test_08_bot_message_ignored(self):
        reply(self.b, "APPROVE", bot=True)
        publisher.run_approvals()
        self.assertEqual(states()[0][0], "PENDING")

    def test_09_late_approval_skips_missed_slot(self):
        Clock.t = bkk(18, 20)  # slot 1 (18:30) is inside the 20-minute lead time
        reply(self.b, "APPROVE", minutes=0)
        publisher.run_approvals()
        s = states()
        self.assertEqual(s[0], ("APPROVED", "SKIPPED", "SKIPPED"))
        self.assertEqual(s[1], ("APPROVED", "SCHEDULED", "SCHEDULED"))
        self.assertEqual(s[2], ("APPROVED", "SCHEDULED", "SCHEDULED"))
        self.assertTrue(any("ถูกข้าม" in a for a in store.load_batch(DAY)["alerts"]))

    def test_10_one_platform_fails_then_retry(self):
        services.FAIL.spec[("facebook", "upload")] = 1
        reply(self.b, "APPROVE 2")
        publisher.run_approvals()
        c = store.load_batch(DAY)["clips"][1]
        self.assertEqual(c["platforms"]["youtube"]["state"], "SCHEDULED")
        self.assertEqual(c["platforms"]["facebook"]["state"], "FAILED")
        yt_id = c["platforms"]["youtube"]["remote_id"]
        Clock.t = bkk(11, 50)
        publisher.run_approvals()
        c = store.load_batch(DAY)["clips"][1]
        self.assertEqual(c["platforms"]["facebook"]["state"], "SCHEDULED")
        self.assertEqual(c["platforms"]["facebook"]["attempts"], 2)
        self.assertEqual(c["platforms"]["youtube"]["remote_id"], yt_id)  # YouTube not re-uploaded
        self.assertEqual(c["platforms"]["youtube"]["attempts"], 1)

    def test_11_retry_limit(self):
        services.FAIL.spec[("facebook", "start")] = 9
        reply(self.b, "APPROVE 1")
        for k in range(4):
            Clock.t = bkk(12 + k, 0)
            publisher.run_approvals()
        c = store.load_batch(DAY)["clips"][0]
        self.assertEqual(c["platforms"]["facebook"]["state"], "FAILED_FINAL")
        self.assertEqual(c["platforms"]["facebook"]["attempts"], cfg.MAX_RETRIES)
        self.assertEqual(c["platforms"]["youtube"]["state"], "SCHEDULED")

    def test_12_hold_then_approve(self):
        reply(self.b, "HOLD 2\nAPPROVE 1,3")
        publisher.run_approvals()
        self.assertEqual(states()[1][0], "HELD")
        Clock.t = bkk(13, 0)
        reply(self.b, "APPROVE 2", minutes=0)
        publisher.run_approvals()
        self.assertEqual(states()[1], ("APPROVED", "SCHEDULED", "SCHEDULED"))

    def test_13_reject_after_scheduled_cancels(self):
        reply(self.b, "APPROVE")
        publisher.run_approvals()
        Clock.t = bkk(14, 0)
        reply(self.b, "REJECT", minutes=0)
        publisher.run_approvals()
        self.assertEqual(states(), [("REJECTED", "CANCELLED", "CANCELLED")] * 3)

    def test_14_changed_file_after_approval_blocked(self):
        reply(self.b, "APPROVE 1")
        b = store.load_batch(DAY)
        b["clips"][0]["sha256"] = "x"  # simulate an edit after approval: approved checksum differs from file
        store.save_batch(b)
        reply(self.b, "APPROVE 1", minutes=6)  # approval binds to the *current* checksum 'x'
        publisher.run_approvals()
        self.assertEqual(store.load_batch(DAY)["clips"][0]["platforms"]["youtube"]["state"], "FAILED_FINAL")

    def test_15_cleanup_only_published_and_expired(self):
        other = make_batch("2026-12-21")  # another batch: must not be touched
        reply(self.b, "APPROVE 1,2")
        publisher.run_approvals()
        Clock.t = bkk(19, 40)
        publisher.verify_and_cleanup()
        b = store.load_batch(DAY)
        drive = services.get()["drive"]
        self.assertTrue(b["clips"][0]["cleaned_at"]); self.assertFalse(drive.exists(b["clips"][0]["drive_file_id"]))
        self.assertTrue(b["clips"][1]["cleaned_at"])
        self.assertFalse(b["clips"][2].get("cleaned_at"))          # not approved, within 48h: kept
        self.assertTrue(drive.exists(b["clips"][2]["drive_file_id"]))
        for c in store.load_batch("2026-12-21")["clips"]:
            self.assertTrue(drive.exists(c["drive_file_id"]))
        Clock.t = bkk(10, 0) + timedelta(hours=49)
        publisher.verify_and_cleanup()
        b = store.load_batch(DAY)
        self.assertTrue(b["clips"][2]["cleaned_at"])               # retention expired: cleaned
        self.assertEqual(b["status"], "CLOSED")

    def test_16_no_reply_no_post(self):
        Clock.t = bkk(20, 0)
        publisher.run_approvals(); publisher.verify_and_cleanup()
        self.assertEqual(states(), [("PENDING", "PENDING", "PENDING")] * 3)

    def test_17_ambiguous_conflict_waits(self):
        reply(self.b, "APPROVE 1\nREJECT 1")
        publisher.run_approvals()
        self.assertEqual(states()[0][0], "PENDING")



class TestRetiredMechanisms(unittest.TestCase):
    def test_registry_with_retired_mechanism_still_plans(self):
        import random
        from pwyb.showrunner import plan_mechanisms
        from pwyb.mechanisms import ALL, RETIRED
        reg = [{"mech": m, "date": "2026-12-17"} for m in RETIRED] + [{"mech": "length", "date": "2026-12-17"}]
        order = plan_mechanisms("2026-12-18", reg, random.Random(1))
        self.assertTrue(set(order) <= set(ALL))
        self.assertFalse(set(order) & RETIRED)
        self.assertEqual(order[-1], "length")


if __name__ == "__main__":
    unittest.main(verbosity=2)
