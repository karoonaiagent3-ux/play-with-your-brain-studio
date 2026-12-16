"""Thai approval email + Thai alerts (viewer-facing content stays English)."""
import html
from email.message import EmailMessage
from email.utils import make_msgid, formatdate
from . import config as cfg

DAY_TH = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]


def build_approval(batch, sender, thumbs):
    """thumbs: {clip_n: jpeg_bytes}"""
    msg = EmailMessage()
    msg["Subject"] = f"[{cfg.BRAND}] อนุมัติคลิปประจำวัน {batch['date']} | Batch {batch['batch_id']}"
    msg["From"] = sender
    msg["To"] = cfg.APPROVER_EMAIL
    msg["Date"] = formatdate(localtime=False)
    msg["X-PWYB-Bot"] = "approval-request"
    domain = sender.split("@")[-1] if "@" in sender else "pwyb.local"
    msg["Message-ID"] = make_msgid("pwyb", domain=domain)
    ok = [c for c in batch["clips"]]
    text = [f"Batch {batch['batch_id']} ({batch['date']}) มี {len(ok)} คลิปพร้อมตรวจ", ""]
    cards, cids = [], {}
    for c in batch["clips"]:
        cid = make_msgid("thumb")
        cids[c["n"]] = cid
        qc = "ผ่าน" if c["qc"]["pass"] else "ไม่ผ่าน: " + "; ".join(c["qc"]["issues"][:3])
        warn = "".join(f"<li>{html.escape(w)}</li>" for w in c["qc"].get("warnings", [])[:4])
        plats = []
        for p, st in c["platforms"].items():
            plats.append(f"{'YouTube Shorts' if p == 'youtube' else 'Facebook Reels'}: "
                         + ("จะตั้งเวลาโพสต์" if st["state"] == "PENDING" else f"{st['state']} ({st.get('note', '')})"))
        link = c.get("preview_link") or "(ไม่มีลิงก์)"
        cards.append(f"""
<tr><td style="padding:14px 0;border-top:1px solid #ddd;vertical-align:top;width:180px">
<img src="cid:{cid[1:-1]}" width="170" style="border-radius:10px"></td>
<td style="padding:14px 10px;border-top:1px solid #ddd;vertical-align:top;font-size:14px;line-height:1.5">
<b style="font-size:17px">คลิปที่ {c['n']}</b> &nbsp; <a href="{html.escape(link)}">▶ ดูตัวอย่าง (ส่วนตัว)</a><br>
<b>ชื่อคลิป (YouTube):</b> {html.escape(c['meta']['yt_title'])}<br>
<b>ความยาว:</b> {c['duration']:.1f} วินาที &nbsp; <b>กลไก:</b> {html.escape(c['family'])}<br>
<b>Hook บรรทัดแรก:</b> “{html.escape(c['hook'])}”<br>
<b>แคปชัน (Facebook):</b> {html.escape(c['meta']['fb_caption'][:300])}<br>
<b>เวลาโพสต์:</b> {c['slot_local']} น. (เวลาไทย) &nbsp; <b>แพลตฟอร์ม:</b> {html.escape(' | '.join(plats))}<br>
<b>QC:</b> {html.escape(qc)}{f'<ul style="margin:4px 0">{warn}</ul>' if warn else ''}
<span style="color:#888;font-size:12px">checksum {c['sha256'][:12]} · meta v{c['meta_version'][:8]}</span>
</td></tr>""")
        text += [f"คลิปที่ {c['n']}: {c['meta']['yt_title']}", f"  ดูตัวอย่าง: {link}",
                 f"  ความยาว {c['duration']:.1f} วิ | Hook: {c['hook']}", f"  แคปชัน: {c['meta']['fb_caption'][:200]}",
                 f"  เวลาโพสต์ {c['slot_local']} น. ทั้ง YouTube และ Facebook | QC: {qc}", ""]
    mode = "<p style='background:#fff3cd;padding:8px;border-radius:6px'>⚠️ ตอนนี้ระบบอยู่ในโหมด <b>DRY RUN</b>: ถ้าอนุมัติ ระบบจะจำลองการอัปโหลดเท่านั้น ยังไม่โพสต์จริง</p>" if cfg.DRY_RUN else ""
    cmd_html = """
<p style="font-size:15px"><b>วิธีตอบอีเมลนี้</b> (พิมพ์ไว้บรรทัดแรกของคำตอบ):</p>
<ul style="font-size:15px;line-height:1.7">
<li><b>APPROVE</b> หรือ <b>อนุมัติ</b> = อนุมัติทุกคลิปในชุดนี้</li>
<li><b>APPROVE 1,3</b> = อนุมัติเฉพาะคลิปที่ 1 และ 3</li>
<li><b>REJECT</b> หรือ <b>ไม่อนุมัติ</b> = ระงับทั้งชุด</li>
<li><b>HOLD 2</b> = พักคลิปที่ 2 (คลิปอื่นต้องอนุมัติแยก)</li>
</ul>
<p style="font-size:13px;color:#666">ถ้าไม่ตอบ ระบบจะไม่โพสต์ · อนุมัติหลังเวลาเตรียมขั้นต่ำของรอบใด รอบนั้นจะถูกข้ามและแจ้งให้ทราบ · ระบบรับคำสั่งจากอีเมลนี้เท่านั้น</p>"""
    body = f"""<html><body style="font-family:Arial,sans-serif;color:#222;max-width:700px">
<h2 style="margin:0 0 4px">{cfg.BRAND} · คลิปประจำวัน{DAY_TH[batch['weekday']]}ที่ {batch['date']}</h2>
<p style="margin:0 0 10px;color:#555">Batch <b>{batch['batch_id']}</b> · ผลิตและตรวจแล้ว {len(ok)} คลิป</p>
{mode}{cmd_html}
<table style="border-collapse:collapse;width:100%">{''.join(cards)}</table>
<p style="font-size:12px;color:#888">ลิงก์ดูตัวอย่างเป็นไฟล์ส่วนตัวใน Google Drive ของบัญชีนี้ ไม่ได้เปิดสาธารณะ และจะถูกลบหลังโพสต์สำเร็จ</p>
</body></html>"""
    text += ["วิธีตอบ: APPROVE / อนุมัติ | APPROVE 1,3 | REJECT / ไม่อนุมัติ | HOLD 2"]
    msg.set_content("\n".join(text))
    msg.add_alternative(body, subtype="html")
    htmlpart = msg.get_payload()[1]
    for n, cid in cids.items():
        if n in thumbs:
            htmlpart.add_related(thumbs[n], "image", "jpeg", cid=cid)
    return msg


def build_alert(subject_th, lines, sender, batch=None, reply_to=None):
    msg = EmailMessage()
    tag = f" | Batch {batch['batch_id']}" if batch else ""
    msg["Subject"] = f"[{cfg.BRAND}] {subject_th}{tag}"
    msg["From"] = sender
    msg["To"] = cfg.APPROVER_EMAIL
    msg["X-PWYB-Bot"] = "alert"
    msg["Date"] = formatdate(localtime=False)
    if reply_to:
        msg["In-Reply-To"] = reply_to
        msg["References"] = reply_to
    msg.set_content("\n".join(lines))
    return msg
