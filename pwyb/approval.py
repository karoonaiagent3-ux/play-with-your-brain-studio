"""Approval & Publishing Manager, part 1: read replies safely and turn them into commands.

Rules (from the owner's brief):
  APPROVE / อนุมัติ            -> approve every clip in this batch
  APPROVE 1,3                  -> approve clips 1 and 3 only
  REJECT / ไม่อนุมัติ           -> stop the whole batch
  HOLD 2 / พัก 2               -> hold clip 2 (others still need their own approval)
Only NEW lines written by the approver count: quoted text, signatures and automatic
mail are ignored. Anything unclear => no action (we wait for a clear reply)."""
import re
from email.utils import parseaddr
from . import config as cfg

QUOTE_START = [
    re.compile(r"^\s*On .{3,200}wrote:\s*$", re.I),
    re.compile(r"^\s*เมื่อ.{3,200}เขียนว่า\s*:?\s*$"),
    re.compile(r"^\s*-{2,}\s*Original Message\s*-{2,}", re.I),
    re.compile(r"^\s*From:\s", re.I),
    re.compile(r"^\s*จาก:\s"),
    re.compile(r"^\s*-- ?$"),
    re.compile(r"^\s*Sent from my ", re.I),
    re.compile(r"^\s*ส่งจาก"),
]
NUMS = r"((?:\s*[1-9]\s*(?:,|และ|and|&|\s)\s*)*\s*[1-9])"
CW = r"(?:\s*(?:คลิปที่|คลิป|clips?|#))?"
ALLW = r"(?:\s*(?:ALL|ทั้งหมด))?"
TAIL = r"(?:ครับ|ค่ะ|คะ|นะ|จ้า|จ้ะ|please|thanks|thank you|\W)*$"  # polite endings, punctuation, emoji
RULES = [  # order matters: REJECT/ไม่อนุมัติ must win over อนุมัติ
    ("REJECT", re.compile(r"^\s*(?:REJECT(?:ED)?|ไม่อนุมัติ)" + ALLW + CW + r"\s*" + NUMS + r"?\s*" + TAIL, re.I)),
    ("HOLD", re.compile(r"^\s*(?:HOLD|พัก)" + CW + r"\s*" + NUMS + r"\s*" + TAIL, re.I)),
    ("APPROVE", re.compile(r"^\s*(?:APPROVE[D]?|อนุมัติ)" + ALLW + CW + r"\s*" + NUMS + r"?\s*" + TAIL, re.I)),
]


def new_text(body):
    """Return only the lines above the first quote marker; drop '>' lines."""
    out = []
    body = re.sub(r"(?i)\s*(Sent from my |ส่งจาก ?(iPhone|iPad|Android|Gmail|มือถือ)).*", "", body.replace("\r\n", "\n"), flags=re.S)
    for line in body.split("\n"):
        if any(p.match(line) for p in QUOTE_START):
            break
        if line.lstrip().startswith(">"):
            continue
        out.append(line)
    return "\n".join(out).strip()


def parse_commands(body, n_clips=3):
    """-> (commands, problems). commands: list of (verb, [clip numbers]) ; [] means all clips."""
    text = new_text(body)
    cmds, problems = [], []
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for line in lines[:6]:  # commands are expected at the top
        matched = False
        for verb, rx in RULES:
            m = rx.match(line)
            if m:
                nums = [int(x) for x in re.findall(r"[1-9]", m.group(1) or "")]
                bad = [x for x in nums if x > n_clips]
                if bad:
                    problems.append(f"clip number out of range: {bad}")
                else:
                    cmds.append((verb, sorted(set(nums))))
                matched = True
                break
        if not matched and cmds:
            break  # stop at the first non-command line after commands (e.g. 'thanks')
        if not matched and not cmds and len(line) > 0:
            # a free-text first line: ignore greetings, but don't guess intent
            continue
    if not cmds and not problems:
        problems.append("no command found")
    # conflicting instructions for the same clip => ambiguous
    seen = {}
    for verb, nums in cmds:
        for c in (nums or list(range(1, n_clips + 1))):
            if c in seen and seen[c] != verb:
                problems.append(f"conflicting commands for clip {c}")
            seen[c] = verb
    return cmds, problems


def addr(v):
    return parseaddr(v or "")[1].lower()


def authenticate(msg, request, approver=None):
    """Check the reply is genuinely from the approver and belongs to this batch's email.
    msg: normalized Gmail message. request: batch['email'] dict.
    Returns (ok, reason)."""
    approver = (approver or cfg.APPROVER_EMAIL).lower()
    h = msg["headers"]
    if msg["id"] == request.get("id"):
        return False, "this is the request email itself"
    if msg.get("thread_id") != request.get("thread_id"):
        return False, "not in the approval thread"
    if msg["internal_ms"] <= request.get("sent_ms", 0):
        return False, "older than the request"
    if "x-pwyb-bot" in h or msg["id"] in request.get("bot_ids", []):
        return False, "automatic message from the bot"
    if any(v.lower().startswith(("auto-replied", "auto-generated")) for v in h.get("auto-submitted", [])):
        return False, "auto-submitted"
    sender = addr((h.get("from") or [""])[0])
    if sender != approver:
        return False, f"sender {sender or '?'} is not the approver"
    subj = (h.get("subject") or [""])[0]
    if request.get("batch_id") and request["batch_id"] not in subj:
        return False, "batch id missing from subject"
    refs = " ".join(h.get("in-reply-to", []) + h.get("references", []))
    if request.get("rfc_message_id") and request["rfc_message_id"] not in refs:
        return False, "does not reply to the request message"
    labels = msg.get("labels", [])
    if "SENT" in labels:
        # Written inside the approver's own mailbox (only that account can create SENT mail).
        return True, "sent from approver mailbox"
    auth = " ".join(h.get("authentication-results", [])).lower()
    if "dkim=pass" in auth and ("dmarc=pass" in auth or "spf=pass" in auth):
        return True, "provider-verified (DKIM/DMARC)"
    return False, "sender not verified by the mail provider"


def apply(batch, cmds, msg_id):
    """Update clip approvals. Returns list of human-readable changes."""
    changes = []
    n = len(batch["clips"])
    for verb, nums in cmds:
        targets = nums or list(range(1, n + 1))
        for c in batch["clips"]:
            if c["n"] not in targets:
                continue
            if verb == "APPROVE":
                if not c["qc"]["pass"]:
                    changes.append(f"clip {c['n']}: not approvable (QC failed)"); continue
                c["approval"] = "APPROVED"
                c["approved_sha256"] = c["sha256"]
                c["approved_meta"] = c["meta_version"]
            elif verb == "HOLD":
                c["approval"] = "HELD"
            elif verb == "REJECT":
                c["approval"] = "REJECTED"
            c["approval_msg"] = msg_id
            changes.append(f"clip {c['n']}: {c['approval']}")
    return changes
