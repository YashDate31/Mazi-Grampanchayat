<div align="center">

<!-- Animated Cyber-Emerald Civic Hero Banner -->
<img src="docs/assets/hero-banner.svg" alt="Mazi Grampanchayat — Digital Village Governance OS" width="100%"/>

<br/>
hello

<!-- Animated Bilingual Typing Tagline -->
<a href="https://github.com/YashDate31/Mazi-Grampanchayat">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=700&size=18&duration=3200&pause=900&color=10B981&center=true&vCenter=true&multiline=false&width=780&height=42&lines=AI-Powered+Rural+Digital+Governance+OS+%E2%80%A2+%E0%A4%AE%E0%A4%BE%E0%A4%9D%E0%A5%80+%E0%A4%97%E0%A5%8D%E0%A4%B0%E0%A4%BE%E0%A4%AE%E0%A4%AA%E0%A4%82%E0%A4%9A%E0%A4%BE%E0%A4%AF%E0%A4%A4;PySide6+Desktop+%2B+React+19+PWA+%E2%80%A2+Groq+LLM+%E2%80%A2+Direct+E-Sign;HarfBuzz+Marathi+Dakhle+%E2%80%A2+Zero-Loss+Record+Room+%E2%80%A2+%E2%82%B90+Stack" alt="Animated Typing Tagline"/>
</a>

<br/>

<!-- Tech & Status Badges -->
![Python](https://img.shields.io/badge/Python-3.12-065F46?style=for-the-badge&logo=python&logoColor=FDE68A)
![PySide6](https://img.shields.io/badge/PySide6-Qt_6.7%2B-047857?style=for-the-badge&logo=qt&logoColor=white)
![React](https://img.shields.io/badge/React-19.0-0F766E?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-115E59?style=for-the-badge&logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Sync_Bridge-064E3B?style=for-the-badge&logo=fastapi&logoColor=34D399)
![Groq](https://img.shields.io/badge/Groq-openai%2Fgpt--oss--120b-D97706?style=for-the-badge&logo=lightning&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-WAL_21_Tables-1E293B?style=for-the-badge&logo=sqlite&logoColor=38BDF8)
![Budget](https://img.shields.io/badge/Operational_Cost-%E2%82%B90_Offline--First-10B981?style=for-the-badge)

<br/>

**[🚀 Quick Start](#-quick-start--launch)** • **[⚡ Architecture](#-system-architecture--live-sync)** • **[🖥️ Admin Desktop (14 Modules)](#%EF%B8%8F-official-admin-desktop-software-14-modules)** • **[📱 Villager PWA (12 Routes)](#-villager-mobile-web-pwa-12-routes)** • **[📜 9 Statutory Dakhle](#-authentic-marathi-dakhle--direct-e-sign)** • **[🗄️ Record Room](#-6-tab-zero-loss-digital-record-room-दप्तरखाना)** • **[🧪 Verification](#-verification--testing)**

</div>

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 🏛️ Overview & Mission

**Mazi Grampanchayat (माझी ग्रामपंचायत)** is an end-to-end, offline-first, bilingual (**मराठी + English**) Digital Village Governance Operating System engineered for Indian Gram Panchayats on a **₹0 budget architecture**.

> **Pilot Village:** *Gram Panchayat Awasari Khurd (`अवसरी खुर्द`), Tal. Ambegaon, Dist. Pune, Maharashtra — 412405*

It unifies **two tightly synchronized applications** over a local **FastAPI + SQLite WAL Sync Bridge** (with optional Supabase cloud sync):

<table>
<tr>
<td width="50%" valign="top">

### 🖥️ 1. Official Admin Desktop (`admin_desktop/`)
Native **Python (`PySide6 / Qt 6`)** desktop suite built for the **Sarpanch, Gram Sevak, Talathi & Village Clerks**:
- Dark-emerald glass civic sidebar with custom vector crest & butter-smooth 60fps scrolling (`smooth_scroll.py`)
- **14 integrated governance modules** covering grievances, certificates, direct E-sign, emergency contacts, finances, works, Gram Sabha & full archival record keeping
- **Qt HarfBuzz Devanagari PDF Engine** eliminating Marathi ligature/*velanti* glitches across all 9 official *Dakhle* templates
- **Groq LLM Admin AI Copilot** grounded live in SQLite data

</td>
<td width="50%" valign="top">

### 📱 2. Villager Mobile Web PWA (`villager_web/`)
Mobile-first **React 19 + Vite 6 + Tailwind CSS PWA** built for **villagers, farmers, students & senior citizens**:
- Rich civic login gateway with **Voter ID Authentication**, **Admin-verified Registration**, AND **one-tap Continue as Guest** (`Under-18 / Visitors`)
- **One-Tap Marathi/English Voice Complaint**, live ticket timelines, **Before/After photo audit**, and work quality voting
- **9 Dakhle online applications** with document proof upload + **Direct E-Sign attachment upload & signed file download**
- **Groq Gram Mitra AI** 24×7 bilingual chatbot with speech output

</td>
</tr>
</table>

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## ⚡ System Architecture & Live Sync

<!-- Custom Animated Dual-Sync & Groq Neural SVG -->
<img src="docs/assets/sync-flow.svg" alt="Live Dual Sync Bridge & Groq Neural Architecture" width="100%"/>

<details>
<summary><b>🔍 Expand Interactive Mermaid End-to-End Flow Diagram</b></summary>

```mermaid
flowchart LR
    subgraph Citizen["📱 Villager Mobile Web PWA (:5173)"]
        AUTH["Auth Gateway\n(Voter ID / Register / Guest)"]
        VOICE["🎙️ Voice Complaint\n& Photo Upload"]
        DAKHLA["📜 9 Dakhla Forms\n& E-Sign Upload"]
        MITRA["🤖 Gram Mitra AI\n(Marathi / English)"]
    end

    subgraph Bridge["⚡ Neural Sync Bridge (:8787 FastAPI)"]
        API["13 REST Endpoints\n/api/snapshot • /api/ai/*"]
        GROQ["Groq LLM Engine\nopenai/gpt-oss-120b\nDual-Key Failover"]
        SMS["📲 SMS Gateway\nTraccar Wi-Fi / Mock\nMSG91 / Fast2SMS"]
    end

    subgraph Admin["🖥️ Admin Desktop Software (PySide6)"]
        SQLITE[("SQLite WAL DB\n21 Tables + Audit Logs")]
        COPILOT["✨ Admin AI Copilot\nMarkdown → Rich HTML"]
        HARFBUZZ["🖨️ HarfBuzz PDF Engine\n9 Statutory Dakhle"]
        ESIGN["✍️ Direct E-Sign Desk\nQPdfDocument + pypdf"]
        VAULT["🗄️ 6-Tab Record Room\nदप्तरखाना + .ZIP Backup"]
    end

    AUTH & VOICE & DAKHLA <-->|"2.5s Live Sync"| API
    MITRA -->|"Direct / Proxy"| GROQ
    API <--> SQLITE
    SQLITE --> VAULT & COPILOT & HARFBUZZ & ESIGN
    Admin -->|"Scheme / Cert / E-Sign Events"| SMS
    Admin -.->|"Optional Cloud Mirror"| SUPA[("Supabase Cloud\nPostgreSQL + pgvector")]
```

</details>

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## ✨ Core Innovation Pillars

| Pillar | What Makes It Extraordinary | Tech Behind It |
| :--- | :--- | :--- |
| **🤖 Dual Groq AI Engines** | **Admin AI Copilot** + **Villager Gram Mitra AI** run on Groq `openai/gpt-oss-120b` (`reasoning_effort: low`) with automatic Key 1 → Key 2 & `gpt-oss-20b` failover, rich Markdown-to-HTML cards/tables, citizen ward lookups, and ₹0 offline fallback. | `gemini_service.py` • `copilot_drawer.py` • `aiService.ts` |
| **📜 Flawless HarfBuzz Marathi PDFs** | Replaced broken ReportLab Devanagari shaping with Qt's native HarfBuzz/DirectWrite `QPdfWriter` + `QTextDocument` so conjuncts (`ग्र`, `प्र`, `र्य`), *velanti* (`ि`), and borders render with 100% typographic precision on 1 single crisp A4 page. | `pdf_service.py` • `QPdfWriter` • `Nirmala UI` |
| **✍️ Direct-on-Attachment E-Sign** | Officials open the villager's actual uploaded **multi-page PDF**, image, or text sheet inside `DirectDocumentSignCanvas`, draw signatures/remarks directly on the page, composite vector ink via `pypdf`, and push the signed file back for download. | `doc_signing_view.py` • `QPdfDocument` • `pypdf` |
| **🗄️ Zero-Loss Digital Record Room** | A dedicated **6-sub-tab *Daptarkhana* (दप्तरखाना)** tracking all 21 SQLite tables, every photo/PDF/proof across the village, a manual **आवक-जावक** paper vault, SHA-256 verification, and 1-click **Full Disaster-Recovery `.ZIP` Backups**. | `reports_view.py` • `records_repo.py` • `SQLiteManager` |
| **🪪 Voter Auth + Guest Access** | Full Voter ID registration with Admin approval/rejection workflow alongside **1-tap Guest Mode** (`Ward 1–6`) so under-18 students & visitors without Voter IDs can access village services immediately. | `AuthPage.tsx` • `ProfilePage.tsx` • `UsersView` |
| **📲 ₹0 Android Wi-Fi SMS Alerts** | Automatically sends formatted Marathi SMS (`【ग्रामपंचायत अवसरी खुर्द】`) on Scheme creation, Certificate updates, E-sign completion, and Notices via Traccar Android Gateway over local Wi-Fi (with persistent SQLite config). | `android_gateway.py` • `sms_service.py` |

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 🖥️ Official Admin Desktop Software (14 Modules)

<div align="center">

| # | Module (`sidebar.py`) | Key Capabilities & Workflows |
| :-: | :--- | :--- |
| **01** | **🏠 Dashboard** | Live KPI cards (Complaints, Certificates, Schemes, Works, Gram Sabha), complaint donut + scheme bar + financial trend charts (`matplotlib`), quick actions & live refresh |
| **02** | **📢 Complaints** | AI Auto-Triage (`Road`, `Water Supply`, `Street Light`, `Sanitation`, `Drainage`), 14-day Ward duplicate check, SLA deadlines, timeline stage tracking, Before/After photo lightbox |
| **03** | **📜 Certificates** | Verify citizen-uploaded documents side-by-side, inspect proof thumbnails, draw digital signature, issue bilingual HarfBuzz PDF with QR & SHA-256 verification |
| **04** | **✍️ Digital E-Sign Desk** | Open uploaded multi-page PDFs/images/documents directly on canvas, sign across specific pages with Pen/Highlighter/Undo, composite overlay & notify villager |
| **05** | **🚨 Emergency Services** | Manage active Hospitals, Govt PHCs, Doctors, Police, Fire Brigade & Ambulance contacts (`24x7` / Ward tags) synced live to Villager Web |
| **06** | **🌱 Schemes (Yojana)** | Bilingual welfare scheme catalog + **instant Marathi SMS broadcast to villagers** whenever a new scheme is published |
| **07** | **💰 Financial Management** | Income/Expense ledger (FY `2026-27`), work-linked vouchers, category analytics & instant balance tracking |
| **08** | **🛠️ Works & Tenders** | Budget vs spent progress bars, site photos, citizen audit vote counters (`Verified` / `Flagged`), printable bilingual **Work QR Transparency Poster PDFs** |
| **09** | **♻️ Waste Management** | Ward-wise sanitation schedules, vehicle & worker assignments, live Pending / Completed toggles |
| **10** | **🤝 Gram Sabha** | Schedule Gram Sabha & committee meetings, agenda builder, attendance & approved resolutions archive |
| **11** | **📣 Notices & Alerts** | **AI Marathi Notice Drafter** generates formal bilingual notice + `<=160` char SMS summary with urgent flags & Ward targeting |
| **12** | **🗄️ Reports & Record Room** | **6-Sub-Tab *Daptarkhana*** (Overview & AI Brief, Master Document Vault, Office Register आवक-जावक, Certs & E-Sign Ledger, Works/Complaints/Finance, Citizens/SMS/Audit + `.ZIP` Backup) |
| **13** | **👥 Manage Users** | Admin/Staff roles **plus** Citizen Registration Verification desk (inspect optional voter photo, Voter ID, Approve or Reject with reason) |
| **14** | **⚙️ Settings** | Village profile editor, persistent SMS Adapter config (Mock / Traccar Android Gateway / MSG91 / Fast2SMS), live Utility Status toggles (Water / Electricity), Sync controls |

</div>

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 📱 Villager Mobile Web PWA (12 Routes)

- **Rich Auth & Guest Gateway ([`AuthPage.tsx`](villager_web/src/pages/AuthPage.tsx)):** Civic emerald hero banner with live village counts, Voter ID login (`Demo: MH20260001 / 1234`), self-registration with live polling until Admin approval, and **Continue as Guest** (`Ward 1–6`) for under-18 residents & visitors.
- **12 Citizen Routes (`home`, `services`, `complaints`, `schemes`, `profile`, `works`, `certificates`, `emergency`, `signing`, `notices`, `sabha`, `waste`):**
  - **Home:** Live utility status strip (Water / Electricity), SOS Emergency bar (`108` + Panchayat helpline), One-Tap Voice Complaint, Quick Service Tiles, Today's Notices, Ongoing Works, Budget Transparency card.
  - **Complaints:** Voice + multi-step complaint wizard with photo upload, SLA countdown, resolution timeline, `Confirm Fixed ✅` / `Re-open 🔄` audit & 5-star feedback.
  - **Certificates & E-Sign:** Apply across all 9 Maharashtra *Dakhle* with required document checklist & file upload, download issued QR-signed PDFs, or upload custom letters/applications for direct Sarpanch/Gramsevak/Talathi E-signature and download signed copies.
  - **Schemes & AI Eligibility:** Bilingual welfare explorer + 3-step AI eligibility matcher + 1-tap `Listen` Marathi speech synthesis (`voiceService.ts`).

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 📜 Authentic Marathi Dakhle & Direct E-Sign

Every official digital certificate generated by [`pdf_service.py`](admin_desktop/app/services/pdf_service.py) includes the Grampanchayat crest emblem, statutory Maharashtra Act citation, applicant proof photo preview, clean non-overlapping metadata grid, bilingual Marathi + English certification cards, verification QR code, drawn signature, and 16-char E-Sign SHA-256 ID on **1 crisp A4 page**:

<details>
<summary><b>📑 View All 9 Statutory Maharashtra Certificate Templates</b></summary>

1. **जन्म प्रमाणपत्र (Birth Certificate — Form 5)** — *जन्म व मृत्यू नोंदणी अधिनियम, १९६९ च्या कलम १२ / १७ अन्वये*
2. **मृत्यू प्रमाणपत्र (Death Certificate — Form 6)** — *जन्म व मृत्यू नोंदणी अधिनियम, १९६९ च्या कलम १२ / १७ अन्वये*
3. **विवाह नोंदणी प्रमाणपत्र (Marriage Certificate — Form D)** — *महाराष्ट्र विवाह मंडळांचे विनियमन आणि विवाह नोंदणी अधिनियम, १९९८ अन्वये*
4. **नमुना क्र. ८ अ (Property Tax Assessment Extract — Form 8A)** — *महाराष्ट्र ग्रामपंचायत कर व फी नियम, १९६० अंतर्गत*
5. **थकबाकी नसल्याचा दाखला (No Dues Certificate)** — *ग्रामपंचायत कर वसुली व आर्थिक अभिलेख तपासणी दाखला (FY 2026-27)*
6. **ना-हरकत प्रमाणपत्र (No Objection Certificate — NOC)** — *महाराष्ट्र ग्रामपंचायत अधिनियम कलम ५२ / मासिक सभा ठराव अन्वये*
7. **हयातीचा दाखला (Living / Life Certificate)** — *पेन्शन, निराधार योजना व बँक केवायसी पडताळणी दाखला*
8. **उत्पन्न शिफारस प्रमाणपत्र (Income Verification Recommendation)** — *तहसील कार्यालय / आपले सरकार पोर्टलसाठी स्थानिक चौकशी दाखला*
9. **रहिवासी दाखला (Residence Certificate)** — *ग्रामपंचायत अभिलेख पडताळणीसह अधिकृत कायमस्वरूपी रहिवासी दाखला*

</details>

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 🗄️ 6-Tab Zero-Loss Digital Record Room (दप्तरखाना)

Built for strict government record preservation so **not even a minor log, paper scan, or receipt can be lost**:

- **Sub-Tab 1 (`📊 Overview & Brief`):** Live counts across all SQLite tables + `📦 Full Backup (.ZIP)` (creates a crash-safe `sqlite3.Connection.backup()` database copy + all **19 CSV registers** + categorized binary attachments folder tree + **`MANIFEST_SHA256.json`**).
- **Sub-Tab 2 (`🗂️ Document & File Vault`):** Unified searchable archive of every issued certificate PDF, proof upload, E-sign original/signed file, complaint before/after photo, work site photo, citizen photo, office upload, and saved disk export — with built-in multi-page `DocumentPreviewDialog` (`QPdfDocument`) and **Save Copy**.
- **Sub-Tab 3 (`📥 Office Register / आवक-जावक`):** Log physical inward letters, outward dispatches, Govt Circulars/GRs, resolutions, receipts & memos (`panchayat_records_vault`) with file scan upload, SHA-256 fingerprint, and non-destructive Archive/Restore policy.
- **Sub-Tab 4 (`📜 Certificates & E-Sign`):** Combined filterable ledger of all certificate applications & E-sign workflows with live attachment preview, CSV & bilingual paginated Register PDF exports.
- **Sub-Tab 5 (`🏛️ Works, Complaints & Finance`):** Full switchable registers covering Complaints, **minor `complaint_timeline` officer notes**, Public Works & Tenders, Finance Ledger, Schemes, and Gram Sabha + Waste + Utilities.
- **Sub-Tab 6 (`👥 Citizens, SMS & Audit Log`):** Unified chronological **Activity Audit Trail**, Citizen Voter Approvals, Complete **SMS Dispatch Log**, Staff & Emergency Directory, and Cloud Sync Queue.

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 🗂️ Architecture & API Reference

<details>
<summary><b>📁 Complete Project Directory Structure</b></summary>

```text
Mazi-Grampanchayat/
├── README.md
├── docs/assets/
│   ├── hero-banner.svg               # Animated cyber-emerald civic hero banner
│   ├── sync-flow.svg                 # Animated neural bridge & dual-sync diagram
│   └── wave-divider.svg              # Animated gradient section divider
├── supabase/
│   ├── schema.sql                    # Optional Supabase PostgreSQL + pgvector schema
│   └── seed.sql                      # Pilot village seed data
├── admin_desktop/
│   ├── main.py                       # PySide6 app entry + FastAPI bridge thread (:8787)
│   ├── requirements.txt              # Python dependencies
│   ├── .env.example                  # Config template (Groq / Gemini / Supabase / SMS)
│   ├── app/
│   │   ├── config.py                 # AppSettings (pydantic-settings)
│   │   ├── db/
│   │   │   ├── sqlite_manager.py     # WAL-mode SQLite schema (21 tables) + hot backup
│   │   │   ├── seed_data.py          # Realistic Awasari Khurd seed data
│   │   │   ├── sync_engine.py        # Offline mutation sync queue engine
│   │   │   └── repositories/         # Analytics, Complaints, Notices, Records Vault, Scaffold, Schemes, Works
│   │   ├── i18n/translator.py        # English + Marathi runtime UI translator
│   │   ├── services/
│   │   │   ├── local_bridge.py       # FastAPI local bridge (13 endpoints, CORS enabled)
│   │   │   ├── pdf_service.py        # Qt HarfBuzz PDF engine + pypdf direct E-Sign
│   │   │   ├── auth_service.py       # Role-based official demo/cloud login
│   │   │   ├── ai/                   # Groq Dual-Key + Gemini + MockAIService
│   │   │   └── sms/                  # Traccar Android Gateway, Mock, MSG91, Fast2SMS
│   │   └── ui/
│   │       ├── main_window.py        # Shell + 3s live bridge change detector
│   │       ├── copilot_drawer.py     # Markdown-to-HTML Groq Admin Copilot
│   │       ├── components/           # Sidebar, Topbar, Charts, Crest SVG, Lightbox, SmoothScroll
│   │       └── views/                # 14 full governance views
│   └── tests/test_core.py            # End-to-end automated verification suite
└── villager_web/
    ├── package.json                  # React 19, Vite 6, Tailwind, Vitest
    ├── .env.example                  # Vite env template (VITE_GROQ_API_KEY)
    └── src/
        ├── App.tsx                   # Live 2.5s snapshot sync + 12-route state router
        ├── components/               # AppShell, GramMitraDrawer, VoiceComplaintModal, Modals
        ├── pages/                    # AuthPage (+ Guest), Home, Services, Complaints, Schemes, Emergency, DocSigning, etc.
        ├── services/                 # aiService.ts (Groq/Bridge/RAG), dataService.ts, voiceService.ts
        ├── i18n/translations.ts      # Complete Marathi + English dictionary
        └── __tests__/app.test.tsx    # React Testing Library + Vitest suite
```

</details>

<details>
<summary><b>🌐 Local Sync Bridge REST Endpoints (`http://127.0.0.1:8787`)</b></summary>

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check (`{"ok": true, "mode": "local_sqlite_bridge"}`) |
| `GET` | `/api/snapshot` | Live synced JSON snapshot (Village, Complaints + Timelines, Works, Schemes, Notices, Certificates, Finance, Waste, Gram Sabha, Utilities, Emergency, E-Sign) |
| `POST` | `/api/ai/triage` | AI complaint categorization, SLA assignment, Ward detection & summary |
| `POST` | `/api/ai/chat` | Dual-key Groq villager chatbot proxy (`Gram Mitra AI`) grounded in live SQLite data |
| `POST` | `/api/complaints` | Submit complaint from web portal directly into Admin SQLite & timeline |
| `POST` | `/api/complaints/{id}/feedback` | Submit 1–5 star citizen satisfaction rating & comment |
| `POST` | `/api/complaints/{id}/verify` | Citizen resolution audit (`Confirm Fixed` or `Re-open`) |
| `POST` | `/api/works/{id}/audit` | Record citizen quality verification or delay flag on public work |
| `POST` | `/api/certificates` | Submit Dakhla application with uploaded proof files (`base64`) |
| `POST` | `/api/sign-requests` | Submit custom document attachment for Sarpanch / Gramsevak / Talathi E-Sign |
| `POST` | `/api/citizens/register` | Submit Voter ID registration with optional photo into Admin approval queue |
| `POST` | `/api/citizens/login` | Authenticate Voter ID / Name + Password (`Pending` / `Approved` / `Rejected`) |
| `GET` | `/api/citizens/status/{voter_id}` | Poll real-time Admin registration review status |

</details>

<details>
<summary><b>🗃️ Complete 21-Table SQLite Schema (`sqlite_manager.py`)</b></summary>

1. `village_profile` — Village identity (EN/MR), Taluka, District, PIN, helpline  
2. `profiles` — Admin, Sarpanch, Gramsevak & Staff accounts  
3. `complaints` — Grievances, before/after photos, AI triage metadata, ratings  
4. `complaint_timeline` — Granular audit trail & officer action notes  
5. `works` — Public works, budgets, contractors, site photos, citizen audit votes  
6. `schemes` — Government welfare schemes & required plain-text document lists  
7. `notices` — Bilingual village broadcasts, SMS text & urgent flags  
8. `certificate_applications` — 9 Dakhla workflows, proofs, QR hash & issued PDF  
9. `financial_transactions` — Income/Expense ledger vouchers linked to FY & works  
10. `waste_schedules` — Ward sanitation collection schedules & vehicle logs  
11. `gram_sabha_meetings` — Schedules, agendas, attendance & resolutions  
12. `sms_logs` — Every SMS alert recipient, adapter, status & message body  
13. `utility_status` — Live Water Supply / Electricity status cards  
14. `citizen_accounts` — Voter ID accounts, hashed passwords, approval workflow  
15. `app_config` — Persistent key-value settings (SMS gateway URL, adapter, etc.)  
16. `emergency_services` — Hospitals, Doctors, Police, Fire & Ambulance directory  
17. `document_sign_requests` — E-Sign requests, uploaded files, inked outputs & SHA-256  
18. `panchayat_records_vault` — Manual *Aawak-Jawak* inward/outward paper & GR vault  
19. `audit_logs` — System, vault upload, export & `.zip` backup audit events  
20. `sync_queue` — Offline mutation queue for Supabase synchronization  
21. `sync_metadata` — Per-entity sync watermarks  

</details>

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 🚀 Quick Start & Launch

### Prerequisites
- **Python 3.12+** (with `pip`)
- **Node.js 20+** (with `npm`)

### 1️⃣ Configure Environment (Optional — Works ₹0 Offline Out-of-the-Box)

```powershell
# Admin Desktop (.env is git-ignored)
Copy-Item admin_desktop/.env.example admin_desktop/.env

# Villager Web PWA (.env is git-ignored)
Copy-Item villager_web/.env.example villager_web/.env
```
> Add your `GROQ_API_KEY` / `VITE_GROQ_API_KEY` inside `.env` for live Groq LLM AI, or leave blank to use the built-in ₹0 offline AI engine cleanly. Never commit `.env` files to Git.

### 2️⃣ Launch Official Admin Desktop Software + Local Bridge (`:8787`)

```powershell
cd admin_desktop
pip install -r requirements.txt
python main.py
```
- Click **"Enter Offline Demo Mode →"** on the login dialog (or pick a role: *Sarpanch*, *Gram Sevak*, *Talathi*, *Clerk*).
- Automatically starts the FastAPI Local Sync Bridge on **`http://127.0.0.1:8787`**.

### 3️⃣ Launch Villager Mobile Web PWA (`:5173`)

```powershell
cd villager_web
npm install
npx vite --port 5173 --strictPort
```
- Open **`http://localhost:5173/`** in your browser (or mobile viewport / `DevTools` device mode).
- Log in with the pre-seeded demo citizen (`Voter ID: MH20260001` | `Password: 1234`), register a new citizen account for live Admin verification, or tap **Continue as Guest**!

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

## 🧪 Verification & Testing

Run automated verification suites for both components:

```powershell
# 1. Admin Desktop Integration Suite (DB, Reports Vault, ZIP Backup, HarfBuzz PDFs, Bridge API, All 14 Views)
cd admin_desktop
python -m pytest -v tests/test_core.py

# 2. Villager Web TypeScript & Vitest Suite (Auth + Guest Mode, Complaints, Schemes, AI, Emergency, E-Sign)
cd villager_web
npx tsc --noEmit
npx vitest run
```

<img src="docs/assets/wave-divider.svg" width="100%" alt=""/>

<div align="center">

### 🌾 Built with Purpose for Digital Bharat & Rural Self-Governance
**Gram Panchayat Awasari Khurd** • *Tal. Ambegaon, Dist. Pune, Maharashtra**

[![GitHub Repo](https://img.shields.io/badge/GitHub-YashDate31%2FMazi--Grampanchayat-065F46?style=for-the-badge&logo=github)](https://github.com/YashDate31/Mazi-Grampanchayat)

</div>
