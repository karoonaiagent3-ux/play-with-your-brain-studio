"""Analytics & Learning agent: pulls real metrics only (marks missing ones 'unavailable')."""
import json
from collections import defaultdict
from datetime import datetime, timedelta
from . import config as cfg, store, services


def run():
    svc = services.get()
    today = datetime.now(cfg.TZ).date()
    rows = []
    yt_ids, fb_ids = {}, {}
    for b in store.all_batches():
        if b["date"] < (today - timedelta(days=28)).isoformat():
            continue
        for c in b["clips"]:
            for p, st in c["platforms"].items():
                if st["state"] == "PUBLISHED" and st.get("remote_id"):
                    (yt_ids if p == "youtube" else fb_ids)[st["remote_id"]] = c
    yt = {}
    if yt_ids and svc.get("yt_readonly") and not cfg.DRY_RUN:
        yt = svc["yt_readonly"].analytics(list(yt_ids), (today - timedelta(days=28)).isoformat(), today.isoformat())
    for vid, c in yt_ids.items():
        m = yt.get(vid) if isinstance(yt, dict) else None
        rows.append({"platform": "youtube", "clip": c["clip_id"], "mech": c["mech"], "hook": c["hook"],
                     "metrics": m or "unavailable"})
    for vid, c in fb_ids.items():
        m = svc["fb"].insights(vid) if not cfg.DRY_RUN else {"unavailable": "dry run"}
        rows.append({"platform": "facebook", "clip": c["clip_id"], "mech": c["mech"], "hook": c["hook"], "metrics": m})
    out = cfg.STATE / "analytics"
    out.mkdir(parents=True, exist_ok=True)
    report = {"date": today.isoformat(), "rows": rows,
              "monetization": {"youtube": "unavailable via API - check YouTube Studio > Earn",
                               "facebook": "unavailable via API - check Meta Business Suite > Monetization"}}
    (out / f"{today}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    # learning notes: compare average view percentage per mechanism (YouTube) when available
    agg = defaultdict(list)
    for r in rows:
        if r["platform"] == "youtube" and isinstance(r["metrics"], dict) and "averageViewPercentage" in r["metrics"]:
            agg[r["mech"]].append(r["metrics"]["averageViewPercentage"])
    lines = [f"# Lessons {today}", ""]
    if agg:
        for mech, vals in sorted(agg.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
            lines.append(f"- {mech}: avg view % {sum(vals) / len(vals):.1f} over {len(vals)} Shorts")
        lines.append("- Next test: change ONE variable (hook wording) on the weakest mechanism.")
    else:
        lines.append("- Not enough real data yet (metrics unavailable). No conclusions drawn.")
    (cfg.STATE / "lessons.md").write_text("\n".join(lines) + "\n")
    store.log("analytics.done", rows=len(rows))
    return report
