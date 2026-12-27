# Mazi Grampanchayat — Supabase Database, Web Deployment & Android APK Guide

This guide explains **all 20 database tables**, how to run the SQL scripts in Supabase, how to deploy the **Villager Web Portal**, how to build the **Android Mobile App (.apk)** from the exact same codebase, and how to link **Admin Desktop** to the same cloud database.

---

## 1. All 20 Supabase Tables Overview

Everything is defined cleanly in [supabase/schema.sql](supabase/schema.sql) and seeded with demo records in [supabase/seed.sql](supabase/seed.sql):

| # | Table Name | Purpose |
|---|------------|---------|
| 1 | `village_profile` | Village name (EN/MR), Taluka, District, Pincode, total wards, Helpline phone |
| 2 | `profiles` | Official Panchayat staff accounts linked optionally to Supabase Auth |
| 3 | `complaints` | Citizen complaints, voice complaints, ward, AI triage category, priority, SLA & after-photos |
| 4 | `complaint_timeline` | Step-by-step status audit log for every complaint |
| 5 | `works` | Development works, budget, contractor, % progress & Citizen Quality Audit votes (`verified_votes` / `flagged_votes`) |
| 6 | `schemes` | Govt schemes (Yojana) with eligibility tags & plain-text document checklists |
| 7 | `notices` | Official Gram Panchayat notices & urgent broadcasts (Portal / SMS / WhatsApp) |
| 8 | `certificate_applications` | Birth, Death, Residence, Income, 8A, Living certificate apps + uploaded proofs + QR signed PDF |
| 9 | `financial_transactions` | Income grants & expense ledger (15th Finance Commission, Tax collection, Road bills) |
| 10 | `waste_schedules` | Ward-wise daily Ghanta Gadi timings, assigned worker & vehicle number |
| 11 | `gram_sabha_meetings` | Upcoming & past Gram Sabha meetings, agenda items, attendance & resolutions |
| 12 | `sms_logs` | Delivery audit trail for automated Marathi SMS alerts & broadcasts |
| 13 | `utility_status` | Live village strip statuses (Water Supply, Electricity/Streetlights, Waste Van) |
| 14 | `citizen_accounts` | Villager Voter ID login & registration requests (`PBKDF2` password hash, optional photo, Pending/Approved/Rejected) |
| 15 | `emergency_services` | Hospitals, Govt Clinics, On-call Doctors, Police, Ambulance & Fire Brigade directory |
| 16 | `document_sign_requests` | Citizen uploaded documents routed to Sarpanch / Gram Sevak / Talathi E-Sign Desk |
| 17 | `panchayat_records_vault` | Official Digital Record Room (Daptarkhana) inward/outward registers & SHA-256 checksums |
| 18 | `audit_logs` | Immutable office action trail across modules |
| 19 | `tax_assessments` | House & Water Tax assessments (`Namuna 9/10`), UPI UTR claims & HarfBuzz receipt PDFs |
| 20 | `app_config` | Public runtime config (`office_upi_id`, `portal_base_url`) — never stores API secrets |

---

## 2. How to Create Tables in Supabase (Step-by-Step)

1. Go to [https://supabase.com](https://supabase.com) -> Sign in -> **New Project** (Free Tier `₹0`).
2. Wait ~2 minutes for PostgreSQL provisioning.
3. Open **SQL Editor** (left sidebar) -> **New Query**.
4. Copy the entire contents of **`supabase/schema.sql`**, paste it, and click **Run** (`Ctrl + Enter`).
   - This creates the `uuid-ossp` & `vector` extensions, custom ENUMs, all **20 tables**, `updated_at` triggers, `match_similar_complaints` pgvector RPC, and Row Level Security policies.
5. Open another **New Query**, copy the entire contents of **`supabase/seed.sql`**, paste it, and click **Run**.
   - This populates Awasari Khurd pilot village data and an approved Demo Citizen (`Voter ID: MH20260001`, `Password: 1234`).
6. Go to **Project Settings → API** and copy:
   - **Project URL** (`https://xxxx.supabase.co`)
   - **anon public key** (`eyJ...`)
7. Optional (Live updates): Go to **Database → Replication** and enable Realtime for `complaints`, `notices`, `works`, `schemes`, `certificate_applications`, `document_sign_requests`, `tax_assessments`, `emergency_services`, `utility_status`.

---

## 3. Deploy the Villager Website (Vercel / Netlify)

The Villager codebase in `villager_web/` automatically detects `VITE_SUPABASE_URL` + `VITE_SUPABASE_ANON_KEY` and skips `localhost:8787` in production.

### Option A: Vercel (Recommended Free Tier)
1. Push your repository to GitHub.
2. Go to [https://vercel.com](https://vercel.com) -> **Add New Project** -> Import `Mazi-Grampanchayat`.
3. Set **Root Directory** to `villager_web`.
4. Add **Environment Variables**:
   - `VITE_SUPABASE_URL` = your Supabase Project URL
   - `VITE_SUPABASE_ANON_KEY` = your Supabase `anon` key
   - `VITE_GROQ_API_KEY` = your Groq API key (enables Gram Mitra AI & Whisper Marathi STT in the cloud)
   - `VITE_GROQ_MODEL` = `openai/gpt-oss-120b`
5. Click **Deploy** — `villager_web/vercel.json` handles SPA routing automatically.

### Option B: Render (Free Static Site — Blueprint Included)
A ready-to-use `render.yaml` blueprint is included at the repository root.
1. Go to [https://dashboard.render.com](https://dashboard.render.com) -> **New +** -> **Static Site** (or **Blueprint**).
2. Connect your GitHub repo `YashDate31/Mazi-Grampanchayat`.
3. Configure:
   - **Root Directory:** `villager_web`
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
4. Add **Environment Variables**:
   - `VITE_SUPABASE_URL` = `https://YOUR_PROJECT.supabase.co`
   - `VITE_SUPABASE_ANON_KEY` = your Supabase **Publishable / `anon` key** (NEVER use `sb_secret_...` in frontend!)
   - `VITE_GROQ_API_KEY` = your Groq API key
   - `VITE_GROQ_MODEL` = `openai/gpt-oss-120b`
5. Go to **Redirects / Rewrites** and add: **Source:** `/*` → **Destination:** `/index.html` → **Action:** `Rewrite`.
6. Click **Create Static Site**.

### Option C: Netlify
- Base directory: `villager_web` | Build command: `npm run build` | Publish directory: `dist` (`villager_web/netlify.toml` is preconfigured).

---

## 4. Build the Native Android Mobile App (.APK)

`villager_web/` uses **Capacitor** (`capacitor.config.ts`, `appId: in.mazigrampanchayat.villager`) so the exact same React UI compiles into a native Android APK inside `villager_web/android/`:

1. Create `villager_web/.env` with your **Supabase** & **Groq** keys (same keys as above; **do NOT set `VITE_LOCAL_BRIDGE_URL`** for a cloud APK!).
2. Build & sync the web bundle into the Android project:
   ```powershell
   cd villager_web
   npm run cap:sync
   ```
3. Open in **Android Studio**:
   ```powershell
   npm run cap:open
   ```
4. In Android Studio:
   - Wait for Gradle sync to finish.
   - Click **Build → Build Bundle(s) / APK(s) → Build APK(s)** (or plug in an Android phone with USB Debugging enabled and press **Run ▶**).
   - Output APK location: `villager_web/android/app/build/outputs/apk/debug/app-debug.apk`.
   - `AndroidManifest.xml` already includes `INTERNET`, `RECORD_AUDIO` (for Marathi Whisper voice complaints), `tel:` dialer intent (Emergency calls), and `upi:` intent (GPay / PhonePe / Paytm tax payments).

---

## 5. Connect Admin Desktop Software to Supabase

1. Open `admin_desktop/.env` (copy from `admin_desktop/.env.example`) and add:
   ```ini
   APP_MODE=hybrid
   SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   SUPABASE_ANON_KEY=YOUR_SUPABASE_ANON_KEY
   GROQ_API_KEY=YOUR_GROQ_KEY
   ```
2. Launch `python main.py`. In **Settings → Integrations & Sync**, set **Portal URL** to your deployed Vercel/Netlify URL (so QR codes on generated Certificates & Tax Receipts point to your public site!).
3. Complaints, Citizen Registrations, Certificates, E-Sign requests, Works quality audits, Emergency numbers, and UPI Tax claims now sync bidirectionally across **Villager Website ↔ Android APK ↔ Admin Desktop**.
