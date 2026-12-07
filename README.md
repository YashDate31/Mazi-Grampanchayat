# Mazi Grampanchayat (माझी ग्रामपंचायत)

**Integrated Digital Gram Panchayat Management & Citizen Service Platform**  
*Pilot Village: Awasari Khurd, Tal. Ambegaon, Dist. Pune, Maharashtra*

Built on a **₹0 budget architecture** combining a native offline-first **Python (`PySide6`) Admin Desktop Software** for Panchayat officials, a shared **Supabase (`PostgreSQL + pgvector + Storage`)** backend, **Gemini Free Tier / Offline AI**, and **₹0 SMS Adapters** (ready for Pillar 2: the Marathi/English Villager Mobile Web App).

---

## Architecture Overview

| Component | Tech Stack | Status |
| :--- | :--- | :--- |
| **1. Official Admin Desktop Software** (`admin_desktop/`) | Python 3.12, `PySide6` (Qt 6 + QSS), `SQLite` offline mirror + sync queue, `matplotlib`, `ReportLab` PDF | **Complete (12 Modules)** |
| **2. Shared Cloud Schema** (`supabase/`) | Supabase Free Tier (PostgreSQL, Auth, Storage, `pgvector` embeddings, RLS) | **Ready** |
| **3. AI & SMS Layer** (`admin_desktop/app/services/`) | `google-genai` Gemini Free Tier + Offline `MockAIService` + `MockSMS` / `AndroidGatewayAdapter` | **Complete** |
| **4. Villager Mobile Web App** (`villager_web/`) | React 19 + Vite + TypeScript + Tailwind CSS (PWA), Marathi/English + Voice + Gram Mitra AI | **Complete (PWA)** |

---

## Quick Start — Admin Desktop Software (₹0 Offline Demo)

```powershell
cd admin_desktop
pip install -r requirements.txt
python main.py
```

Click **"Enter Offline Demo Mode →"** on the login dialog to test all **12 modules** immediately with realistic **Awasari Khurd** seed data (`Dashboard`, `Complaints` with AI Auto-Triage & Duplicate Detection, `Certificates`, `Schemes`, `Financial Management`, `Works & Tenders`, `Waste Management`, `Gram Sabha`, `Notices & Alerts`, `Reports` with bilingual PDF/CSV export, `Manage Users`, and `Settings`).

Switch between **English** and **मराठी** anytime from the top header bar, or open the **✨ AI Copilot** drawer to query live village data.

---

## Run Tests

```powershell
cd admin_desktop
python -m pytest -v tests/test_core.py
```
