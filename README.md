# Play With Your Brain · Cloud AI Studio

Daily, fully cloud-run studio for **Facebook Page Reels** and **YouTube Shorts**:
3 original English brain-puzzle clips a day → QC → one Thai approval email at 11:00 (Asia/Bangkok) →
on approval, native scheduling at **18:30 / 18:55 / 19:19** on both platforms → verification → cleanup → analytics.
Runs on GitHub Actions; the owner's MacBook can stay closed. Budget: 0 THB (free tiers only).

## Agent team (code modules, JSON hand-offs via `state/`)
| Agent | Module | Job |
|---|---|---|
| Showrunner | `pwyb/showrunner.py` | Plans 3 different mechanisms/day (least-recently-used rotation), retries failed clips with new designs, never pads with repeats |
| Illusion Designer | `pwyb/mechanisms/*.py` | 6 mechanisms (length/size, colour afterimage, figure-ground, ambiguous motion, odd-one-out, motion aftereffect). Records answer, colours, coordinates, structure fingerprint |
| Script & Voice Director | `mechanisms/*.script()`, `pwyb/audio.py`, optional `pwyb/ai.py` | English hook/rules/try/event/reveal/explain/replay beats; Kokoro TTS voice |
| Motion & Sound Producer | `pwyb/render.py`, `pwyb/gfx.py` | 1080×1920 30fps H.264/AAC, burned-in English subtitles in safe zones, procedural music bed (circular = seamless loop), last-0.5s crossfade into frame 0 |
| QC & Originality Reviewer | `pwyb/qc.py` | Format, 40–55s, loudness −14 LUFS, true peak, clipping, voice-over-music, WCAG flash check, loop seam (video+audio), answer logic, banned claims, English-only, registry duplicates, perceptual hash, rights manifest, optional Gemini review |
| Approval & Publishing Manager | `pwyb/publisher.py`, `pwyb/approval.py`, `pwyb/emailer.py` | Thai email, reply authentication (approver mailbox / DKIM+DMARC, thread, Message-ID, Batch ID), quoted-text stripping, checksum-bound approval, idempotent uploads, per-platform states, retries, alerts, cleanup |
| Analytics & Learning | `pwyb/analytics.py` | Real metrics only (else `unavailable`), lessons file, monetization status note |

## Schedule (GitHub Actions, times Asia/Bangkok)
| Workflow | When | What |
|---|---|---|
| 1 produce | 09:10 | render + QC 3 clips, upload privately to Drive |
| 2 approval email | 11:00 | Thai email with private preview links |
| 3 approvals | every 20 min 11:00–18:40, 19:05 | read replies, upload + natively schedule approved clips |
| 4 verify | 18:50, 19:40, 21:30, 03:00 | confirm published, alert on problems, delete temp files, analytics |
| 0 accounts / platform test | weekly / manual | channel & page identity, token expiry, draft-only permission test |

Posting time precision comes from the platforms' own schedulers (YouTube `status.publishAt`, Facebook `scheduled_publish_time`), not from GitHub cron (which can start several minutes late). Email time depends on GitHub cron start delay; the log records `minutes_after_1100` for every send.

## Free-tier budget (90–93 clips/month)
| Service | Free allowance | Our use (estimate) |
|---|---|---|
| GitHub Actions (private repo) | 2,000 min/month | ~12–15 min/day render + ~25 short jobs/day ≈ 1,200–1,500 min |
| Actions cache | 10 GB | Kokoro model 0.35 GB |
| Google Drive | 15 GB | ≤ 0.3 GB at peak (files deleted after posting / 48 h) |
| Gmail API | free | ~1 send + ~25 thread reads/day |
| YouTube Data API | 10,000 units/day | 3 uploads × 1,600 + checks ≈ 5,000 |
| Meta Graph API | free; Reels 30 posts/24 h | 3 |
| Kokoro TTS (local) | free, Apache-2.0 | all voice lines |
| Gemini API (optional) | free tier | script polish + QC opinion |
No payment method is needed. Keep GitHub's Actions spending limit at $0 so nothing can be billed.

## Run locally / test
```
pip install -r requirements.txt
python -m unittest tests.test_scenarios -v     # 17 DRY-RUN scenarios, no network
DRY_RUN=true python -m pwyb.cli produce 2026-12-17
python -m pwyb.cli status
```

## Official references
- YouTube Data API videos.insert / publishAt: https://developers.google.com/youtube/v3/docs/videos/insert
- YouTube API audit (unverified projects' uploads locked private): https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits
- Meta Reels Publishing API: https://developers.facebook.com/docs/video-api/guides/reels-publishing
- Gmail API: https://developers.google.com/gmail/api · Drive API: https://developers.google.com/drive/api
- YouTube monetization policies (inauthentic / templated content): https://support.google.com/youtube/answer/1311392

Setup steps (Thai): `docs/SETUP_TH.md`
