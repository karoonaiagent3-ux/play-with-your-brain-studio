# คู่มือตั้งค่าครั้งเดียว · Play With Your Brain Cloud Studio

ทำครั้งเดียว ใช้เวลารวมประมาณ 40–60 นาที ทุกขั้นทำผ่านเว็บเบราว์เซอร์ (มือถือหรือคอมเครื่องไหนก็ได้) หลังตั้งค่าเสร็จ ระบบรันบน GitHub Actions ทุกวันโดยไม่ต้องเปิด MacBook

> ห้ามใส่บัตรเครดิตหรือเปิด billing ในขั้นไหนเลย ทุกบริการด้านล่างใช้ได้ในโควตาฟรี ถ้าหน้าไหนขอให้เปิด billing ให้หยุดแล้วแจ้งผม

ระบบเริ่มที่ **DRY RUN** เสมอ: ผลิตคลิปจริง ตรวจ QC จริง ส่งอีเมลจริง อ่านคำตอบจริง แต่ “จำลอง” การอัปโหลดไป Facebook/YouTube จนกว่าคุณจะเปิดเอง

---

## ขั้นที่ 1 · Google (อีเมลอนุมัติ, ที่เก็บคลิปชั่วคราว, YouTube)

ล็อกอินด้วย **อีเมลผู้อนุมัติ** (บัญชีที่จะรับอีเมลอนุมัติ)

1. เปิด https://console.cloud.google.com/projectcreate → ตั้งชื่อ `play-with-your-brain` → **Create** (ไม่ต้องผูก billing)
2. เปิด **APIs & Services → Library** แล้วกด **Enable** ทีละตัว:
   - Gmail API
   - Google Drive API
   - YouTube Data API v3
   - YouTube Analytics API
3. เปิด **Google Auth Platform** (หรือ OAuth consent screen) → **Get started**
   - App name: `Play With Your Brain Studio` · User support email: อีเมลของคุณ
   - Audience: **External** → กรอกอีเมลติดต่อ → Create
   - ไปที่แท็บ **Audience** → กด **Publish app** ให้สถานะเป็น **In production**
     (สำคัญ: ถ้าค้างที่ Testing โทเคนจะหมดอายุทุก 7 วันและระบบจะหยุด)
4. แท็บ **Clients → Create client**
   - Application type: **Web application**
   - Authorized redirect URIs: `https://developers.google.com/oauthplayground`
   - กด Create แล้ว **คัดลอก Client ID และ Client secret** เก็บไว้
5. เปิด https://developers.google.com/oauthplayground
   - กดรูปเฟือง ⚙ มุมขวาบน → ติ๊ก **Use your own OAuth credentials** → วาง Client ID / Client secret
   - ช่อง “Input your own scopes” ด้านซ้าย วางบรรทัดนี้ทั้งบรรทัด แล้วกด **Authorize APIs**:
     ```
     https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/drive.file https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly
     ```
   - เลือกบัญชี → ถ้าถามให้เลือกช่อง YouTube ให้เลือก **Play With Your Brain**
   - หน้าเตือน “Google hasn’t verified this app” → กด **Advanced → Go to Play With Your Brain Studio (unsafe)** → ติ๊กอนุญาตทุกช่อง → Continue
     (แอปนี้เป็นของคุณเอง ใช้กับบัญชีคุณเท่านั้น การเตือนนี้ปกติ)
   - กด **Exchange authorization code for tokens** → คัดลอก **Refresh token**
   - ถ้าช่อง YouTube อยู่คนละบัญชี Google กับอีเมลอนุมัติ: ทำข้อ 5 ซ้ำโดยล็อกอินบัญชีเจ้าของช่อง ใช้เฉพาะ 3 scope ของ youtube แล้วเก็บเป็น `YOUTUBE_REFRESH_TOKEN`
6. หา **Channel ID**: https://www.youtube.com/account_advanced (ขึ้นต้นด้วย `UC...`)

### ข้อจำกัดจริงของ YouTube API (ต้องทำเรื่องขอ audit)
วิดีโอที่อัปโหลดผ่าน API จากโปรเจกต์ที่ยังไม่ผ่าน audit จะถูก **ล็อกเป็น private ถาวร** (อุทธรณ์ไม่ได้)
ระบบจึงปิดการโพสต์ YouTube ไว้ (`ENABLE_YOUTUBE=false`) จนกว่าจะผ่าน
- ยื่นฟอร์ม (ฟรี): https://support.google.com/youtube/contact/yt_api_form → เลือก audit / quota extension
- อธิบายตามจริง: “Internal tool for my own channel @PlayWithYourBrain. Uploads 3 original Shorts per day after I approve each clip by email, schedules them with publishAt, reads my own channel analytics.”
- ระหว่างรอ: Facebook โพสต์อัตโนมัติได้ ส่วน YouTube ระบบจะเก็บไฟล์ใน Drive ไว้ 48 ชม. ให้คุณกดอัปโหลด/ตั้งเวลาเองจากแอป YouTube ได้

---

## ขั้นที่ 2 · Facebook Page Reels

ล็อกอิน Facebook บัญชีที่เป็นแอดมินของเพจ **Play With Your Brain**

1. เปิด https://developers.facebook.com/apps → **Create app**
   - Use case: **Manage everything on your Page** (Pages API) → ตั้งชื่อ `PWYB Publisher` → Create
2. **App settings → Basic**: ใส่ Privacy Policy URL (ใช้ข้อความใน `docs/PRIVACY.md` สร้าง Google Doc แล้ว File → Share → Publish to web) → Save
3. เปิด https://developers.facebook.com/tools/explorer
   - Meta App: เลือก `PWYB Publisher` · User or Page: **User Token**
   - Add permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `read_insights` (ถ้าเพจอยู่ใน Business portfolio เพิ่ม `business_management`)
   - กด **Generate Access Token** → เลือกเพจ Play With Your Brain → อนุญาต
4. เปิด https://developers.facebook.com/tools/debug/accesstoken → วางโทเคน → **Debug** → กด **Extend Access Token** ด้านล่าง → คัดลอกโทเคนใหม่ (อายุยาว)
5. กลับไป Graph API Explorer → วางโทเคนอายุยาวในช่อง Access Token → ช่องคำสั่งพิมพ์ `me/accounts` → **Submit**
   - หาเพจ Play With Your Brain → คัดลอก `access_token` (นี่คือ **Page token**) และ `id` (**Page ID**)
   - ตรวจที่ Access Token Debugger ว่า Page token ขึ้น **Expires: Never**
6. คัดลอก **App ID** และ **App Secret** จาก App settings → Basic (ใช้ตรวจอายุโทเคนอัตโนมัติ)
7. สลับแอปเป็น **Live** (ปุ่มด้านบนของ App Dashboard)

---

## ขั้นที่ 3 · ใส่ค่าใน GitHub (repo ของระบบ)

เปิด repo → **Settings → Secrets and variables → Actions**

**แท็บ Secrets** (กด New repository secret ทีละตัว):

| ชื่อ | ค่า |
|---|---|
| `GOOGLE_CLIENT_ID` | จากขั้น 1.4 |
| `GOOGLE_CLIENT_SECRET` | จากขั้น 1.4 |
| `GOOGLE_REFRESH_TOKEN` | จากขั้น 1.5 |
| `YOUTUBE_REFRESH_TOKEN` | (เฉพาะถ้าช่องอยู่คนละบัญชี) |
| `FACEBOOK_PAGE_TOKEN` | Page token จากขั้น 2.5 |
| `FACEBOOK_APP_ID` / `FACEBOOK_APP_SECRET` | จากขั้น 2.6 |
| `GEMINI_API_KEY` | (ไม่บังคับ) จาก https://aistudio.google.com/apikey |

**แท็บ Variables**:

| ชื่อ | ค่าเริ่มต้น |
|---|---|
| `DRY_RUN` | `true` |
| `ENABLE_FACEBOOK` | `false` |
| `ENABLE_YOUTUBE` | `false` |
| `YOUTUBE_CHANNEL_ID` | `UC...` |
| `FACEBOOK_PAGE_ID` | ตัวเลขจากขั้น 2.5 |
| `APPROVER_EMAIL` | `อีเมลผู้อนุมัติ` |

แล้วแจ้งผมว่าใส่ครบ ผมจะรันตรวจต่อ (หรือกดเองที่แท็บ **Actions**):
1. `0 check accounts and tokens` → ต้องเห็นชื่อเพจ/ช่องตรง และไม่มี problems
2. `0 test platform permissions` → Facebook อัปโหลดเป็น **draft แล้วลบทิ้ง** (ไม่มีโพสต์สาธารณะ)
3. `1 produce daily clips` → `2 send approval email` → ลองตอบ APPROVE ในอีเมล → `3 read approvals`

## ขั้นที่ 4 · เปิดโพสต์จริง
เมื่อทดสอบผ่านและคุณสั่ง: ตั้ง `DRY_RUN=false` และ `ENABLE_FACEBOOK=true`
เมื่อ YouTube audit ผ่าน: ตั้ง `ENABLE_YOUTUBE=true` แล้วรัน platform test อีกครั้ง

## งานประจำวันของคุณ
11:00 น. เปิดอีเมล → ดูตัวอย่าง → ตอบบรรทัดแรก `APPROVE` / `APPROVE 1,3` / `REJECT` / `HOLD 2`
ไม่ตอบ = ไม่โพสต์


## ต่ออายุ token (ทำให้ไม่หมดอายุ)

- **Google:** refresh token ไม่หมดอายุ ถ้าแอป OAuth อยู่ในสถานะ **In production** (ถ้าเป็น Testing จะหมดใน 7 วัน)
  ถ้าเปลี่ยนรหัสผ่าน Google, กด "ลบสิทธิ์แอป" หรือไม่ได้ใช้ token นาน 6 เดือน token จะใช้ไม่ได้ ต้องขอใหม่ใน OAuth Playground
  (อ้างอิง: https://developers.google.com/identity/protocols/oauth2#expiration)
- **Facebook:** ใช้ Page token ที่ได้จาก long-lived user token จะมี `expires_at = 0` คือไม่หมดอายุ
  (อ้างอิง: https://developers.facebook.com/docs/facebook-login/guides/access-tokens/get-long-lived)
  แต่ "data access" ของแอปมีอายุ 90 วัน ระบบจะเตือนล่วงหน้า 14 วันให้เปิดแอปใน Meta แล้วสร้าง token ใหม่
- **ระบบเฝ้าดู:** เวิร์กโฟลว์ "0 check accounts and tokens" รันทุกวัน 08:00 ถ้าพบปัญหาจะส่งอีเมลเตือน
  และรันนั้นจะขึ้นว่าล้มเหลว ซึ่ง GitHub จะส่งอีเมลแจ้งเจ้าของ repo อีกทาง (กรณี Gmail เองใช้ไม่ได้)
