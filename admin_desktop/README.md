# Mazi Grampanchayat — Official Admin Desktop Software (₹0 Budget Edition)

Digital governance control center for Maharashtra Gram Panchayat officials (Pilot village: **Awasari Khurd**), built with **Python 3.12 + PySide6 + SQLite Offline Sync + Supabase Free Tier + Gemini Free Tier + ₹0 SMS Adapters**.

## Quick Start (100% Free Offline Demo Mode)

```powershell
cd admin_desktop
pip install -r requirements.txt
python main.py
```

Click **"Enter Offline Demo Mode →"** on the login screen—realistic village data (complaints, overdue SLA items, public works, schemes, notices, finances, and sample photos) is automatically seeded into `data/mazi_gp_local.db`.

## Optional Free Cloud & Live Demo Connections (Still ₹0!)

Copy `.env.example` to `.env`:
1. **Supabase Free Tier**: Run `supabase/schema.sql` in your Supabase SQL Editor and add `SUPABASE_URL` + `SUPABASE_ANON_KEY`.
2. **Google Gemini Free Tier**: Add a free `GEMINI_API_KEY` from Google AI Studio (without a key, the built-in `MockAIService` runs offline at ₹0).
3. **Live SMS on College Demo Wi-Fi**: Install a free Android SMS Gateway app on your phone, connect via hotspot/Wi-Fi, set `SMS_ADAPTER=android_gateway` and `ANDROID_SMS_GATEWAY_URL`.
