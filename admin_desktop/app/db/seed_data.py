"""Demo seed data generator for Awasari Khurd pilot village (₹0 offline ready)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import DATA_DIR
from app.db.sqlite_manager import SQLiteManager


def _iso(days_offset: int = 0, hours_offset: int = 0) -> str:
    dt = datetime.now(timezone.utc) + timedelta(days=days_offset, hours=hours_offset)
    return dt.isoformat()


def _date_str(days_offset: int = 0) -> str:
    return (datetime.now() + timedelta(days=days_offset)).strftime("%Y-%m-%d")


def _ensure_sample_photos() -> dict[str, str]:
    """Generate clean local PNG thumbnails via matplotlib so photo previews work offline."""
    photo_dir = DATA_DIR / "sample_photos"
    photo_dir.mkdir(parents=True, exist_ok=True)
    specs = {
        "streetlight": ("Street Light - Ward 3", "#1E293B", "#FACC15"),
        "water": ("Water Tap - Ward 4", "#0C4A6E", "#38BDF8"),
        "garbage": ("Sanitation - Ward 2", "#14532D", "#4ADE80"),
        "road": ("Road Repair - Ward 1", "#451A03", "#F59E0B"),
        "drainage": ("Drainage - Ward 5", "#312E81", "#818CF8"),
        "work_road": ("Road Asphalting 60%", "#065F46", "#34D399"),
        "work_tank": ("Overhead Water Tank", "#1E3A8A", "#60A5FA"),
    }
    paths: dict[str, str] = {}
    try:
        import matplotlib.pyplot as plt

        for key, (label, bg, fg) in specs.items():
            out = photo_dir / f"{key}.png"
            paths[key] = str(out)
            if out.exists():
                continue
            fig, ax = plt.subplots(figsize=(4, 2.6), dpi=100)
            fig.patch.set_facecolor(bg)
            ax.set_facecolor(bg)
            ax.axis("off")
            ax.text(0.5, 0.56, label, color="white", fontsize=13, fontweight="bold", ha="center", va="center")
            ax.text(0.5, 0.34, "Awasari Khurd • Field Photo", color=fg, fontsize=9, ha="center", va="center")
            fig.savefig(out, bbox_inches="tight", pad_inches=0.15)
            plt.close(fig)
    except Exception:
        for key in specs:
            paths[key] = ""
    return paths


def _seed_utilities(db: SQLiteManager) -> None:
    now = _iso()
    rows = [
        ("water", "Water Supply", "पाणीपुरवठा", "Normal", "Morning 7:00 - 10:00 AM normal supply", "सकाळी ७ ते १० नियमित पाणीपुरवठा सुरू", now),
        ("electricity", "Electricity", "वीज पुरवठा", "Normal", "All 6 wards 3-phase supply normal", "सर्व ६ वॉर्डमध्ये वीज पुरवठा सुरळीत", now),
        ("waste", "Waste Van", "घंटागाडी", "Maintenance", "Active in Ward 2 School Area", "वॉर्ड २ शाळा परिसरात घंटागाडी सुरू", now),
    ]
    db.executemany(
        """
        INSERT OR IGNORE INTO utility_status (id, label_en, label_mr, status, detail_en, detail_mr, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_citizen_accounts(db: SQLiteManager) -> None:
    existing = db.query_one("SELECT COUNT(*) AS cnt FROM citizen_accounts")
    if existing and int(existing["cnt"]) > 0:
        return
    import hashlib
    import secrets

    def _hash_pw(pw: str) -> str:
        salt = secrets.token_hex(8)
        digest = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 100000).hex()
        return f"pbkdf2${salt}${digest}"

    now = _iso()
    rows = [
        (
            str(uuid.uuid4()),
            "अनिल पाटील",
            "MH20260001",
            _hash_pw("1234"),
            "+91 9876543210",
            3,
            "",
            "Approved",
            "",
            "Sarpanch (Suresh Patil)",
            now,
            now,
            now,
        ),
        (
            str(uuid.uuid4()),
            "राहुल शिंदे",
            "MH20260002",
            _hash_pw("1234"),
            "+91 9822112233",
            2,
            "",
            "Approved",
            "",
            "Sarpanch (Suresh Patil)",
            now,
            now,
            now,
        ),
        (
            str(uuid.uuid4()),
            "सुनीता जाधव",
            "MH20260099",
            _hash_pw("1234"),
            "+91 9765001122",
            4,
            "",
            "Pending",
            "",
            "",
            None,
            now,
            now,
        ),
    ]
    db.executemany(
        """
        INSERT OR IGNORE INTO citizen_accounts (
            id, full_name, voter_id, password_hash, phone, ward, photo_data_url,
            approval_status, rejection_reason, reviewed_by, reviewed_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_emergency_services(db: SQLiteManager) -> None:
    existing = db.query_one("SELECT COUNT(*) AS cnt FROM emergency_services")
    if existing and int(existing["cnt"]) > 0:
        return
    now = _iso()
    rows = [
        (
            str(uuid.uuid4()),
            "Primary Health Centre (Govt Hospital)",
            "प्राथमिक आरोग्य केंद्र (शासकीय रुग्णालय)",
            "Govt Hospital",
            "108",
            "+91 2133 224108",
            "Near High School, Awasari Khurd",
            1,
            "24x7",
            "Free OPD, maternity & emergency ambulance support",
            1,
            now,
            now,
        ),
        (
            str(uuid.uuid4()),
            "Manchar Rural Hospital & Trauma Care",
            "मंचर ग्रामीण रुग्णालय",
            "Hospital",
            "+91 2133 223100",
            "+91 9823011220",
            "Pune-Nashik Highway, Manchar (7 km)",
            0,
            "24x7",
            "Duty Medical Officer: Dr. Kulkarni",
            1,
            now,
            now,
        ),
        (
            str(uuid.uuid4()),
            "Dr. Deshmukh On-Call Village Clinic",
            "डॉ. देशमुख आपत्कालीन वैद्यकीय सेवा",
            "Doctor",
            "+91 9822554411",
            "+91 2133 224222",
            "Main Bazaar Road, Ward 2",
            2,
            "7:00 AM - 10:30 PM (On-call night)",
            "Primary care, snake-bite first aid & senior citizen visits",
            1,
            now,
            now,
        ),
        (
            str(uuid.uuid4()),
            "Manchar Police Station & Gram Police",
            "मंचर पोलीस स्टेशन व पोलीस पाटील",
            "Police",
            "112",
            "+91 2133 223333",
            "Manchar Beat Chowki / Gram Police Patil",
            0,
            "24x7",
            "Emergency dispatch & night patrolling",
            1,
            now,
            now,
        ),
        (
            str(uuid.uuid4()),
            "Ambegaon Fire Brigade & Rescue",
            "आंबेगाव अग्निशमन दल",
            "Fire Brigade",
            "101",
            "+91 2133 223101",
            "MIDC / Panchayat Samiti Fire Station",
            0,
            "24x7",
            "Fire engine, water tanker & disaster rescue",
            1,
            now,
            now,
        ),
    ]
    db.executemany(
        """
        INSERT INTO emergency_services (
            id, name_en, name_mr, category, contact_number, secondary_number,
            address, ward, availability, notes, is_active, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_sign_requests(db: SQLiteManager) -> None:
    existing = db.query_one("SELECT COUNT(*) AS cnt FROM document_sign_requests")
    if existing and int(existing["cnt"]) > 0:
        return
    now = _iso(days_offset=-1)
    db.execute(
        """
        INSERT INTO document_sign_requests (
            id, request_no, citizen_name, citizen_phone, ward, document_title,
            signatory_role, citizen_notes, original_doc_name, original_doc_data_url,
            status, signed_doc_data_url, signed_by_name, official_remarks,
            signature_hash, created_at, updated_at
        ) VALUES (?, 'SIGN2026-001', 'संतोष काळे', '+91 9823445566', 4,
                  'शेतजमीन रस्ता ना-हरकत अर्ज (Farm Road NOC)', 'Sarpanch & Gram Sevak',
                  'कृपया सरपंच व ग्रामसेवक यांची डिजिटल स्वाक्षरी मिळावी.', 'farm_road_application.txt', '',
                  'Pending', '', '', '', '', ?, ?)
        """,
        (str(uuid.uuid4()), now, now),
    )


def _seed_tax_assessments(db: SQLiteManager) -> None:
    existing = db.query_one("SELECT COUNT(*) AS cnt FROM tax_assessments")
    if existing and int(existing["cnt"]) > 0:
        return
    now = _iso(days_offset=-10)
    rows = [
        (str(uuid.uuid4()), "GP-H-101", "अनिल पाटील (Anil Patil)", "+91 9876543210", 3, 850.0, 450.0, 1300.0, "UPI4120987612", "RCPT-2026-001", "", "Paid", "2026-27", now, now, now),
        (str(uuid.uuid4()), "GP-H-102", "सुनिता पवार (Sunita Pawar)", "+91 8765432109", 4, 650.0, 450.0, 0.0, "", "", "", "Unpaid", "2026-27", None, now, now),
        (str(uuid.uuid4()), "GP-H-103", "गणेश शिंदे (Ganesh Shinde)", "+91 7878787878", 5, 1100.0, 450.0, 0.0, "", "", "", "Unpaid", "2026-27", None, now, now),
        (str(uuid.uuid4()), "GP-H-104", "Yash Vijay Date", "+91 9527266485", 1, 950.0, 450.0, 1400.0, "UPI4120991122", "RCPT-2026-002", "", "Paid", "2026-27", now, now, now),
        (str(uuid.uuid4()), "GP-H-105", "संतोष काळे (Santosh Kale)", "+91 9823445566", 4, 720.0, 450.0, 0.0, "", "", "", "Unpaid", "2026-27", None, now, now),
    ]
    db.executemany(
        """
        INSERT INTO tax_assessments (
            id, property_no, owner_name, owner_phone, ward, house_tax, water_tax,
            paid_amount, utr_ref, receipt_no, receipt_pdf_data_url, status,
            financial_year, paid_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def seed_if_empty(db: SQLiteManager) -> None:
    """Populate realistic Maharashtra village data on first run."""
    _seed_utilities(db)
    _seed_citizen_accounts(db)
    _seed_emergency_services(db)
    _seed_sign_requests(db)
    _seed_tax_assessments(db)
    existing = db.query_one("SELECT COUNT(*) AS cnt FROM complaints")
    if existing and int(existing["cnt"]) > 0:
        return

    photos = _ensure_sample_photos()
    now = _iso()

    # 1. Village Profile (Pilot: Awasari Khurd)
    db.execute(
        """
        INSERT OR IGNORE INTO village_profile (
            id, village_name_en, village_name_mr, taluka_en, taluka_mr,
            district_en, district_mr, pincode, total_wards, helpline_phone, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(uuid.uuid4()),
            "Awasari Khurd",
            "अवसरी खुर्द",
            "Ambegaon",
            "आंबेगाव",
            "Pune",
            "पुणे",
            "412405",
            6,
            "+91 2133 224100",
            now,
        ),
    )

    # 2. Staff / Official Profiles
    staff_rows = [
        (str(uuid.uuid4()), "Suresh Patil", "+91 9876543201", "sarpanch", "Administration", 1, "mr", 1, now, now),
        (str(uuid.uuid4()), "Priya Deshmukh", "+91 9876543202", "gram_sevak", "Administration", 2, "mr", 1, now, now),
        (str(uuid.uuid4()), "Ramesh Shinde", "+91 9876543203", "staff", "Water Dept.", 4, "mr", 1, now, now),
        (str(uuid.uuid4()), "Sunil Pawar", "+91 9876543204", "staff", "Electricity Dept.", 3, "mr", 1, now, now),
        (str(uuid.uuid4()), "Anita Kadam", "+91 9876543205", "admin", "IT & Portal", 1, "en", 1, now, now),
    ]
    db.executemany(
        """
        INSERT OR IGNORE INTO profiles (
            id, full_name, phone, role, department, ward, preferred_lang, is_active, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        staff_rows,
    )

    # 3. Complaints (Aligned with ui design.pdf pages 3, 6, 15 + SLA edge cases)
    complaints = [
        (
            str(uuid.uuid4()), "#GP2026-0487", "Anil Patil", "+91 9876543210", "mr",
            3, "Main Road, near Temple, Ward 3", "Street Light",
            "Street light not working on main road",
            "मुख्य रस्त्यावर स्ट्रीट लाईट बंद आहे",
            "Main road street light near temple is off since 3 days. It gets dark at night.",
            "मुख्य रस्त्यावर असलेला स्ट्रीट लाईट मागील 3 दिवसांपासून बंद आहे. रात्री अंधार पडतो.",
            json.dumps([photos["streetlight"]] if photos["streetlight"] else []),
            "High", "Pending", "Electricity Dept.", _iso(days_offset=-1), None, "",
            "Street light outage on Ward 3 Main Road affecting night safety.",
            "वॉर्ड 3 मुख्य रस्त्यावरील स्ट्रीट लाईट बंद आहे.",
            "Keywords 'street light' & 'dark' indicate safety priority (3-day SLA).", 1, "web",
            _iso(days_offset=-4), _iso(days_offset=-4),
        ),
        (
            str(uuid.uuid4()), "#GP2026-0486", "Sunita Pawar", "+91 8765432109", "mr",
            4, "Near Primary School, Ward 4", "Water Supply",
            "Drinking water supply stopped since morning",
            "पिण्याच्या पाण्याचा पुरवठा नाही",
            "No drinking water supply near primary school area in Ward 4 since morning.",
            "शाळेजवळ वॉर्ड 4 मध्ये सकाळपासून पिण्याच्या पाण्याचा पुरवठा बंद आहे.",
            json.dumps([photos["water"]] if photos["water"] else []),
            "Urgent", "In Progress", "Water Dept.", _iso(days_offset=1), None, "",
            "Urgent drinking water disruption near Ward 4 Primary School.",
            "वॉर्ड 4 शाळेजवळ पिण्याच्या पाण्याचा पुरवठा खंडित झाला आहे.",
            "Drinking water disruption affects households & school; assigned Urgent 48h SLA.", 1, "web",
            _iso(days_offset=-1), _iso(hours_offset=-5),
        ),
        (
            str(uuid.uuid4()), "#GP2026-0485", "Akash More", "+91 9321654780", "mr",
            2, "Market Area, Ward 2", "Sanitation",
            "Garbage not collected for last 2 days",
            "कचरा वेळेवर उचलला जात नाही",
            "Garbage van has not collected waste from Market Area in Ward 2.",
            "बाजारपेठ वॉर्ड 2 मध्ये मागील 2 दिवसांपासून कचरा उचलला गेला नाही.",
            json.dumps([photos["garbage"]] if photos["garbage"] else []),
            "Medium", "Resolved", "Sanitation Worker", _iso(days_offset=2), _iso(hours_offset=-3),
            "Garbage cleared by Ward 2 sanitation team.",
            "Market area waste collection delay resolved.",
            "बाजारपेठ वॉर्ड 2 मधील कचरा उचलण्याची तक्रार निकाली काढली.",
            "Sanitation pickup delay matched to Sanitation Worker.", 1, "sms",
            _iso(days_offset=-3), _iso(hours_offset=-3),
        ),
        (
            str(uuid.uuid4()), "#GP2026-0484", "Meena Patil", "+91 9012345678", "en",
            1, "In front of Gram Panchayat, Ward 1", "Road",
            "Potholes road repair required near school",
            "रस्त्याची दुरुस्ती आवश्यक",
            "Deep potholes on main road in front of Gram Panchayat office causing vehicle issues.",
            "ग्रामपंचायतसमोर मुख्य रस्त्यावर मोठे खड्डे पडले आहेत.",
            json.dumps([photos["road"]] if photos["road"] else []),
            "High", "Pending", "Road Dept.", _iso(days_offset=-2), None, "",
            "Deep potholes on Ward 1 Main Road near Gram Panchayat.",
            "वॉर्ड 1 मधील रस्त्यावरील खड्ड्यांची तातडीने दुरुस्ती आवश्यक.",
            "Road hazard near public office; overdue SLA flagged.", 1, "web",
            _iso(days_offset=-7), _iso(days_offset=-7),
        ),
        (
            str(uuid.uuid4()), "#GP2026-0483", "Ganesh Shinde", "+91 7878787878", "mr",
            5, "Near Mandir, Ward 5", "Drainage",
            "Drainage choked and overflowing",
            "गटार तुंबले आहे",
            "Drainage line choked near temple in Ward 5; wastewater overflowing onto road.",
            "मंदिराजवळ वॉर्ड 5 मध्ये गटार तुंबून पाणी रस्त्यावर येत आहे.",
            json.dumps([photos["drainage"]] if photos["drainage"] else []),
            "High", "In Progress", "Gram Sevak", _iso(days_offset=2), None, "",
            "Choked drainage causing overflow near Ward 5 temple.",
            "वॉर्ड 5 मंदिराजवळ गटार तुंबल्यामुळे पाणी साचत आहे.",
            "Hygiene & monsoon risk; assigned 3-day SLA.", 1, "web",
            _iso(days_offset=-2), _iso(days_offset=-1),
        ),
        (
            str(uuid.uuid4()), "#GP2026-0482", "Prakash Kale", "+91 9898989898", "mr",
            3, "Shivaji Chowk, Ward 3", "Environment",
            "Dangerous leaning tree branch trimming needed",
            "धोकादायक झाडाची फांदी छाटणे आवश्यक",
            "Old tree branch leaning over electric wire near house.",
            "घराजवळील झाडाची फांदी वीज तारांवर झुकली आहे.",
            "[]", "Medium", "Pending", "Forestry Dept.", _iso(days_offset=3), None, "",
            "Tree branch near power line requires preventive trimming.",
            "वीज तारांजवळील धोकादायक फांदी छाटण्याची आवश्यकता.",
            "Preventive hazard.", 1, "admin",
            _iso(days_offset=-2), _iso(days_offset=-2),
        ),
        (
            str(uuid.uuid4()), "#GP2026-0481", "Vaishali Deshmukh", "+91 9090909090", "mr",
            2, "Bazar Peth, Ward 2", "Animal Control",
            "Stray dogs issue in market area",
            "बाजारपेठेत मोकाट कुत्र्यांचा त्रास",
            "Stray animals causing disturbance near vegetable market.",
            "भाजी मंडई परिसरात मोकाट जनावरे व कुत्र्यांचा त्रास होत आहे.",
            "[]", "Low", "Resolved", "Animal Control", _iso(days_offset=5), _iso(days_offset=-1),
            "Animal control drive completed in Ward 2.",
            "Stray animal complaint resolved in Ward 2.",
            "वॉर्ड 2 बाजारपेठेतील मोकाट जनावरांची समस्या सोडवली.",
            "Routine animal control request.", 1, "web",
            _iso(days_offset=-6), _iso(days_offset=-1),
        ),
    ]
    db.executemany(
        """
        INSERT INTO complaints (
            id, ticket_number, citizen_name, citizen_phone, citizen_preferred_lang,
            ward, location_text, category, title, title_mr, description, description_mr,
            photo_urls_json, priority, status, assigned_department, sla_deadline,
            resolved_at, resolution_notes, ai_summary_en, ai_summary_mr, ai_reasoning,
            is_ai_triaged, source_channel, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        complaints,
    )

    # Timeline entries for first complaint (#GP2026-0487)
    c0_id = complaints[0][0]
    db.executemany(
        """
        INSERT INTO complaint_timeline (
            id, complaint_id, status, stage_title_en, stage_title_mr, note, actor_name, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (str(uuid.uuid4()), c0_id, "Pending", "Complaint Registered", "तक्रार नोंदवली",
             "Registered via Villager Portal", "Anil Patil", _iso(days_offset=-4)),
            (str(uuid.uuid4()), c0_id, "Pending", "Forwarded to Electricity Dept.", "विभागाकडे पाठवली",
             "Auto-triaged to Electricity Dept.", "AI Triage", _iso(days_offset=-4, hours_offset=1)),
        ],
    )

    # 4. Works & Tenders
    works = [
        (str(uuid.uuid4()), "WRK-2026-01", "Road Construction & Asphalting", "गावातील मुख्य रस्त्याचे डांबरीकरण",
         "Main Road, Market Area", 3, "Rural Development", "Sahyadri Infra Pvt Ltd",
         2500000.0, 1500000.0, "2026-27", _date_str(-45), _date_str(45), None, 60, "In Progress",
         json.dumps([photos["work_road"]] if photos["work_road"] else []), now, now),
        (str(uuid.uuid4()), "WRK-2026-02", "Drainage Improvement", "प्राथमिक शाळेजवळ गटार सुधारणा",
         "Near Primary School", 2, "Water Supply", "Ambegaon Civil Works",
         1500000.0, 1480000.0, "2026-27", _date_str(-60), _date_str(-5), _date_str(-6), 100, "Completed",
         "[]", now, now),
        (str(uuid.uuid4()), "WRK-2026-03", "LED Street Light Installation", "मंदिर रोड एलईडी पथदिवे बसवणे",
         "Temple Road", 5, "Electricity Dept.", "MahaUrja Contractors",
         850000.0, 620000.0, "2026-27", _date_str(-30), _date_str(15), None, 75, "In Progress",
         "[]", now, now),
        (str(uuid.uuid4()), "WRK-2026-04", "Community Hall Renovation", "ग्रामपंचायत सभागृह नूतनीकरण",
         "Gram Panchayat Building", 1, "Rural Development", "Patil Builders",
         1200000.0, 480000.0, "2026-27", _date_str(-50), _date_str(25), None, 40, "In Progress",
         "[]", now, now),
        (str(uuid.uuid4()), "WRK-2026-05", "Overhead Water Tank Repair", "पाण्याची टाकी दुरुस्ती",
         "Overhead Tank, Ward 4", 4, "Water Supply", "JalShakti Engineering",
         600000.0, 180000.0, "2026-27", _date_str(-40), _date_str(-4), None, 20, "Delayed",
         json.dumps([photos["work_tank"]] if photos["work_tank"] else []), now, now),
        (str(uuid.uuid4()), "WRK-2026-06", "Village Park & Anganwadi Compound", "अंगणवाडी व उद्यान विकास काम",
         "Near Anganwadi", 3, "Rural Development", "GreenScape Pune",
         1800000.0, 900000.0, "2026-27", _date_str(-20), _date_str(40), None, 50, "In Progress",
         "[]", now, now),
    ]
    db.executemany(
        """
        INSERT INTO works (
            id, work_code, title_en, title_mr, location_text, ward, department,
            contractor_name, estimated_cost, amount_spent, financial_year,
            start_date, expected_end_date, actual_end_date, progress_percent,
            status, photo_urls_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        works,
    )

    # 5. Government Schemes (Plain-text doc checklists only — privacy rule)
    schemes = [
        (str(uuid.uuid4()), "PM Awas Yojana (Gramin)", "प्रधानमंत्री आवास योजना (ग्रामीण)",
         "Housing", "Rural Development",
         "Financial assistance for pucca house construction for needy rural families.",
         "ग्रामीण भागातील गरजू कुटुंबांसाठी पक्के घर बांधण्यासाठी आर्थिक मदत.",
         "BPL / Homeless / Kutcha house families listed in SECC survey.",
         "BPL कुटुंब / गरजू कुटुंब ज्यांचे स्वतःचे पक्के घर नाही.",
         json.dumps(["housing", "bpl", "rural"]), "₹1.20 Lakh subsidy",
         json.dumps(["Aadhaar Card (Copy)", "7/12 Extract or Property Card", "Residence Certificate", "Bank Passbook"]),
         json.dumps(["आधार कार्ड प्रत", "7/12 उतारा", "रहिवास प्रमाणपत्र", "बँक पासबुक"]),
         "https://pmayg.nic.in", 245, 1, now, now),
        (str(uuid.uuid4()), "PM Kisan Samman Nidhi", "प्रधानमंत्री किसान सन्मान निधी",
         "Farmer", "Agriculture",
         "Annual income support of ₹6,000 in three equal installments to landholding farmers.",
         "शेतकऱ्यांना दरवर्षी ₹6,000 आर्थिक सहाय्य तीन हप्त्यांत दिले जाते.",
         "Small & marginal landholding farmer families.",
         "लघु व सीमांत जमीन धारक शेतकरी कुटुंब.",
         json.dumps(["farmer", "landholder", "agriculture"]), "₹6,000 / year",
         json.dumps(["Aadhaar Card (Copy)", "7/12 & 8A Land Extract", "Bank Account Passbook", "Active Mobile Number"]),
         json.dumps(["आधार कार्ड प्रत", "7/12 व 8अ उतारा", "बँक खाते पासबुक", "मोबाईल नंबर"]),
         "https://pmkisan.gov.in", 310, 1, now, now),
        (str(uuid.uuid4()), "Kusum Solar Pump Yojana", "कुसुम सौर पंप योजना",
         "Energy", "Agriculture & Energy",
         "60% to 90% subsidy on solar-powered agricultural water pumps for farmers.",
         "शेतकऱ्यांसाठी सौर ऊर्जेवर चालणारे पंप उपलब्ध करण्याची योजना.",
         "Farmers with cultivable agricultural land and water source.",
         "शेतीसाठी पाण्याचा स्रोत असलेले जमीन धारक शेतकरी.",
         json.dumps(["farmer", "solar", "irrigation"]), "60% to 90% subsidy",
         json.dumps(["Aadhaar Card (Copy)", "7/12 Extract", "Electricity Bill (if any)", "Bank Details"]),
         json.dumps(["आधार कार्ड प्रत", "7/12 उतारा", "वीज बिल", "बँक तपशील"]),
         "https://mahaurja.com", 94, 1, now, now),
        (str(uuid.uuid4()), "Jal Jeevan Mission", "जल जीवन मिशन",
         "Water", "Water Supply",
         "Functional household tap connection (Har Ghar Jal) for every rural home.",
         "प्रत्येक ग्रामीण घराला नळाद्वारे शुद्ध पिण्याचे पाणी पुरवठा योजना.",
         "All rural households in Gram Panchayat limits.",
         "ग्रामपंचायत हद्दीतील सर्व ग्रामीण कुटुंबे.",
         json.dumps(["water", "household", "all"]), "Tap Connection Grant",
         json.dumps(["House Tax Receipt", "Residence Proof"]),
         json.dumps(["घरपट्टी पावती", "रहिवास पुरावा"]),
         "https://jaljeevanmission.gov.in", 112, 1, now, now),
        (str(uuid.uuid4()), "MahaDBT Post-Matric Scholarship", "महाडीबीटी शिष्यवृत्ती योजना",
         "Student", "Education",
         "Tuition fee & maintenance scholarship for rural students pursuing higher education.",
         "उच्च शिक्षण घेणाऱ्या ग्रामीण विद्यार्थ्यांसाठी शिक्षण शुल्क व निर्वाह भत्ता.",
         "Students from eligible categories with >75% attendance.",
         "पात्र प्रवर्गातील 75% पेक्षा जास्त उपस्थिती असलेले विद्यार्थी.",
         json.dumps(["student", "education", "scholarship"]), "Up to ₹25,000 / year",
         json.dumps(["Bonafide Certificate", "Income Certificate", "Previous Marksheet", "Bank Passbook"]),
         json.dumps(["बोनाफाईड प्रमाणपत्र", "उत्पन्नाचा दाखला", "मागील गुणपत्रिका", "बँक पासबुक"]),
         "https://mahadbt.maharashtra.gov.in", 89, 1, now, now),
    ]
    db.executemany(
        """
        INSERT INTO schemes (
            id, name_en, name_mr, category, department, description_en, description_mr,
            eligibility_en, eligibility_mr, eligibility_tags_json, benefit_amount_text,
            required_documents_en_json, required_documents_mr_json, application_url,
            applications_count, is_active, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        schemes,
    )

    # 6. Notices & Alerts
    notices = [
        (str(uuid.uuid4()), "Water Supply Maintenance Shutdown", "पाणीपुरवठा दुरुस्ती सूचना",
         "Due to main pipeline valve repair, water supply in Ward 3 & 4 will remain closed tomorrow from 8:00 AM to 12:00 PM.",
         "मुख्य पाणीपुरवठा पाईपलाईन दुरुस्ती कामामुळे उद्या सकाळी 8 ते दुपारी 12 वा. पर्यंत वॉर्ड 3 व 4 मधील पाणीपुरवठा बंद राहील.",
         "सूचना (अवसरी खुर्द): पाईपलाईन दुरुस्तीमुळे उद्या सकाळी 8 ते 12 वॉर्ड 3 व 4 पाणीपुरवठा बंद राहील.",
         "Notice (Awasari Kh): Water supply in Ward 3 & 4 closed tomorrow 8AM-12PM for pipe repair.",
         "Water Supply", "Ward 3 & 4", "Both", "Sent", 1, None, _iso(hours_offset=-6), now, now),
        (str(uuid.uuid4()), "Gram Sabha Meeting Announcement", "विशेष ग्रामसभा सूचना",
         "All villagers are invited to attend the Gram Sabha on 15th of this month at 11:00 AM at Gram Panchayat Hall.",
         "सर्व ग्रामस्थांना कळविण्यात येते की दि. 15 रोजी सकाळी 11 वाजता ग्रामपंचायत कार्यालयात विशेष ग्रामसभेचे आयोजन केले आहे.",
         "सूचना (अवसरी खुर्द): दि. 15 रोजी सकाळी 11 वा. ग्रामपंचायत कार्यालयात ग्रामसभा आयोजित केली आहे.",
         "Notice (Awasari Kh): Gram Sabha meeting on 15th at 11:00 AM at GP Hall. All citizens invited.",
         "Gram Sabha", "All Villagers", "SMS", "Sent", 0, None, _iso(days_offset=-1), now, now),
        (str(uuid.uuid4()), "Property & Water Tax Collection Camp", "घरपट्टी व पाणीपट्टी कर भरणा शिबिर",
         "Pay annual house and water tax before month-end to avail 5% rebate at Panchayat office.",
         "महिन्याअखेरपर्यंत घरपट्टी व पाणीपट्टी भरल्यास 5% सवलत लागू राहील. नागरिकांनी लाभ घ्यावा.",
         "अवसरी खुर्द ग्रा.पं.: महिन्याअखेरपर्यंत घरपट्टी व पाणीपट्टी भरल्यास 5% सवलत मिळेल.",
         "Awasari Kh GP: Pay house/water tax before month-end for 5% rebate.",
         "Tax", "All Villagers", "WhatsApp", "Scheduled", 0, _iso(days_offset=2), None, now, now),
    ]
    db.executemany(
        """
        INSERT INTO notices (
            id, title_en, title_mr, body_en, body_mr, sms_text_mr, sms_text_en,
            category, target_audience, channel, status, is_urgent, scheduled_at, sent_at,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        notices,
    )

    # 7. Scaffolded Module Seed Data (Certificates, Finance, Waste, Gram Sabha, SMS Logs)
    certs = [
        (str(uuid.uuid4()), "BC2026-046", "Rahul Shinde", "+91 9822112233", 2, "Birth Certificate",
         json.dumps(["Hospital Birth Slip", "Parents Aadhaar Copy"]), "Pending", _iso(days_offset=5), "Awaiting verification", now, now),
        (str(uuid.uuid4()), "DC2026-039", "Priya Deshmukh", "+91 9822112244", 1, "Domicile Certificate",
         json.dumps(["Ration Card Copy", "Electricity Bill"]), "Approved", _iso(days_offset=2), "Signed by Gram Sevak", now, now),
        (str(uuid.uuid4()), "MC2026-018", "Jivan Jadhav", "+91 9822112255", 4, "Marriage Certificate",
         json.dumps(["Wedding Card", "Witness Signatures"]), "Under Review", _iso(days_offset=3), "Witness check pending", now, now),
        (str(uuid.uuid4()), "IC2026-017", "Savita Pawar", "+91 9822112266", 3, "Income Certificate",
         json.dumps(["Talathi Report", "Salary/Farm Slip"]), "Approved", _iso(days_offset=1), "Issued", now, now),
    ]
    db.executemany(
        """
        INSERT INTO certificate_applications (
            id, application_no, applicant_name, applicant_phone, ward, certificate_type,
            submitted_doc_checklist_json, status, sla_deadline, remarks, applied_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        certs,
    )

    finance = [
        (str(uuid.uuid4()), "2026-27", "income", "15th Finance Commission", "15th Finance Commission Grant (Q1-Q2)", "15 वा वित्त आयोग निधी", 3200000.0, _date_str(-90), None, "FC15-2026-01", now, now),
        (str(uuid.uuid4()), "2026-27", "income", "State Grant & Local Tax", "House & Water Tax + State Grant", "घरपट्टी व राज्य अनुदान", 1800000.0, _date_str(-40), None, "GP-REV-2026-08", now, now),
        (str(uuid.uuid4()), "2026-27", "expense", "Road & Infrastructure", "Ward 3 Road Asphalting Milestone 1", "वॉर्ड 3 रस्ता डांबरीकरण", 1500000.0, _date_str(-25), works[0][0], "VOUCH-104", now, now),
        (str(uuid.uuid4()), "2026-27", "expense", "Water Supply", "Drainage & Water Pipeline Repairs", "पाणीपुरवठा व गटार दुरुस्ती", 950000.0, _date_str(-15), works[1][0], "VOUCH-112", now, now),
        (str(uuid.uuid4()), "2026-27", "expense", "Sanitation", "Solid Waste & Street Light Maintenance", "स्वच्छता व पथदिवे देखभाल", 800000.0, _date_str(-7), works[2][0], "VOUCH-119", now, now),
    ]
    db.executemany(
        """
        INSERT INTO financial_transactions (
            id, financial_year, tx_type, category, title, title_mr, amount, tx_date,
            work_id, reference_no, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        finance,
    )

    waste = [
        (str(uuid.uuid4()), 1, "Main Road, Market", "7:00 AM - 9:00 AM", "Ramesh", "MH-14-GP-101", "Completed", _date_str(0), now),
        (str(uuid.uuid4()), 2, "School Area", "7:30 AM - 9:30 AM", "Suresh", "MH-14-GP-101", "In Progress", _date_str(0), now),
        (str(uuid.uuid4()), 3, "Temple Road", "9:00 AM - 11:00 AM", "Mahesh", "MH-14-GP-102", "Pending", _date_str(0), now),
        (str(uuid.uuid4()), 4, "Housing Society", "9:30 AM - 11:30 AM", "Ganesh", "MH-14-GP-102", "Completed", _date_str(0), now),
        (str(uuid.uuid4()), 5, "Outskirts & Mandir", "11:00 AM - 1:00 PM", "Prakash", "MH-14-GP-103", "Pending", _date_str(0), now),
    ]
    db.executemany(
        """
        INSERT INTO waste_schedules (
            id, ward, area_name, collection_time, assigned_worker, vehicle_number, status, schedule_date, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        waste,
    )

    sabha = [
        (str(uuid.uuid4()), "Gram Sabha Meeting - Budget & Works Review", "ग्रामसभा बैठक - विकासकामे व निधी आढावा",
         "Gram Sabha", _iso(days_offset=7), "Gram Panchayat Hall, Awasari Khurd",
         json.dumps(["Development works review", "New scheme planning (PM Awas & Solar)", "Ward 4 Water Tank repair budget"]),
         "", 0, 0, now, now),
        (str(uuid.uuid4()), "Past Gram Sabha - Monsoon Readiness", "मागील ग्रामसभा - पावसाळा पूर्वतयारी",
         "Gram Sabha", _iso(days_offset=-45), "Gram Panchayat Hall, Awasari Khurd",
         json.dumps(["Drainage cleaning drive", "Street light LED replacement", "Public suggestions"]),
         "Approved ₹8.50 Lakh for LED street lights and drainage desilting across Wards 1-6.", 142, 1, now, now),
    ]
    db.executemany(
        """
        INSERT INTO gram_sabha_meetings (
            id, title_en, title_mr, meeting_type, meeting_date, venue, agenda_items_json,
            resolutions_summary, attendance_count, is_past, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        sabha,
    )

    db.execute(
        """
        INSERT INTO sms_logs (
            id, direction, phone_number, message_body, event_type, adapter_used, delivery_status, created_at
        ) VALUES (?, 'outbound', ?, ?, 'notice_broadcast', 'mock', 'sent', ?)
        """,
        (
            str(uuid.uuid4()),
            "+91 9876543210",
            "सूचना (अवसरी खुर्द): पाईपलाईन दुरुस्तीमुळे उद्या सकाळी 8 ते 12 वॉर्ड 3 व 4 पाणीपुरवठा बंद राहील.",
            _iso(hours_offset=-6),
        ),
    )
