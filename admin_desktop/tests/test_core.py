"""Comprehensive verification tests for all 12 Mazi Grampanchayat Admin modules."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.config import AppSettings
from app.db.repositories.analytics_repo import AnalyticsRepository
from app.db.repositories.complaint_repo import ComplaintRepository
from app.db.repositories.notice_repo import NoticeRepository
from app.db.repositories.scaffold_repos import ScaffoldRepositories
from app.db.repositories.scheme_repo import SchemeRepository
from app.db.repositories.work_repo import WorkRepository
from app.db.seed_data import seed_if_empty
from app.db.sqlite_manager import SQLiteManager
from app.db.supabase_client import SupabaseGateway
from app.db.sync_engine import SyncEngine
from app.i18n.translator import Translator
from app.services.ai.gemini_service import GeminiAIService
from app.services.auth_service import AuthService
from app.services.pdf_service import PDFReportService
from app.services.sms.sms_service import SMSService
from app.ui.login_dialog import LoginDialog
from app.ui.main_window import MainWindow


def test_all_12_modules_and_ui_shell(tmp_path: Path) -> None:
    db_file = tmp_path / "test_gp.db"
    settings = AppSettings(local_db_path=db_file, gemini_api_key="", supabase_url="", supabase_anon_key="")
    db = SQLiteManager(db_file)
    seed_if_empty(db)

    comp_repo = ComplaintRepository(db)
    work_repo = WorkRepository(db)
    scheme_repo = SchemeRepository(db)
    notice_repo = NoticeRepository(db)
    analytics_repo = AnalyticsRepository(db)
    scaffold_repo = ScaffoldRepositories(db)
    cloud = SupabaseGateway(settings)
    sync_engine = SyncEngine(db, cloud)
    ai = GeminiAIService(settings, comp_repo, analytics_repo, cloud)
    sms = SMSService(settings, scaffold_repo)
    pdf = PDFReportService()

    # 1. Seed & Village Profile
    assert len(comp_repo.list_all()) == 7
    assert scaffold_repo.get_village_profile()["village_name_en"] == "Awasari Khurd"

    # 2. Complaints: AI Triage, Duplicate Check, Create, Update, Delete
    triage = ai.triage_complaint("Ward 3 madhe street light band aahe 3 divas pasun")
    assert triage.category == "Street Light"
    dups = ai.detect_duplicates("street light band near temple", ward=3)
    assert dups.has_potential_duplicate is True

    created = comp_repo.create({
        "citizen_name": "Test Villager",
        "citizen_phone": "+91 9999988888",
        "citizen_preferred_lang": "mr",
        "ward": 3,
        "location_text": "Near School",
        "category": triage.category,
        "title": "Test light off",
        "description": "Street light off",
        "assigned_department": triage.assigned_department,
        "priority": triage.priority,
        "sla_days": triage.suggested_sla_days,
    })
    comp_repo.update_status_or_assignment(created["id"], "In Progress", "Electricity Dept.", "High", "Team sent", "Suresh Patil")
    assert comp_repo.get_by_id(created["id"])["status"] == "In Progress"
    comp_repo.delete(created["id"])
    assert comp_repo.get_by_id(created["id"]) is None

    # 3. Works & Schemes CRUD
    new_w = work_repo.create({
        "title_en": "Solar Lamp Ward 6",
        "location_text": "Ward 6 Chowk",
        "ward": 6,
        "department": "Electricity Dept.",
        "estimated_cost": 250000,
        "start_date": "2026-10-01",
        "expected_end_date": "2026-12-01",
        "progress_percent": 20,
        "status": "In Progress",
    })
    work_repo.update_work(new_w["id"], {"progress_percent": 100, "status": "Completed", "amount_spent": 240000, "contractor_name": "Test", "photo_urls": []})
    assert work_repo.list_all(search="Solar Lamp")[0]["status"] == "Completed"

    sch = scheme_repo.list_all()[0]
    scheme_repo.update_scheme(sch["id"], {
        "name_en": sch["name_en"],
        "name_mr": sch["name_mr"],
        "category": sch["category"],
        "department": sch["department"],
        "benefit_amount_text": sch["benefit_amount_text"],
        "eligibility_en": sch["eligibility_en"],
        "eligibility_mr": sch["eligibility_mr"],
        "required_documents_en": sch["required_documents_en"],
    })

    # 4. Notices + AI Drafter + SMS
    draft = ai.draft_marathi_notice("water off tomorrow 8 to 12 ward 3 pipe repair", "Water Supply")
    assert len(draft.sms_text_mr) <= 160
    notice = notice_repo.create({
        "title_en": draft.title_en,
        "title_mr": draft.title_mr,
        "body_en": draft.body_en,
        "body_mr": draft.body_mr,
        "sms_text_mr": draft.sms_text_mr,
        "category": "Water Supply",
        "target_audience": "Ward 3",
        "channel": "Both",
    })
    assert notice["status"] == "Sent"

    # 5. Certificates, Finance, Waste, Gram Sabha, Users CRUD
    cert = scaffold_repo.create_certificate({
        "applicant_name": "Kiran More",
        "applicant_phone": "+91 9811122233",
        "ward": 2,
        "certificate_type": "Residence Certificate",
        "docs": ["Ration Card Copy"],
    })
    scaffold_repo.update_certificate_status(cert["id"], "Approved")
    sms_res = sms.notify_certificate_updated(cert["applicant_phone"], cert["application_no"], cert["certificate_type"], "Approved", cert["id"])
    assert sms_res.success is True

    tx = scaffold_repo.create_finance_tx({
        "tx_type": "expense",
        "category": "Water Supply",
        "title": "Pump Valve Replacement",
        "amount": 18000,
        "tx_date": "2026-10-12",
    })
    assert tx["amount"] == 18000

    waste = scaffold_repo.create_waste_schedule({
        "ward": 6,
        "area_name": "College Road",
        "collection_time": "8:00 AM - 9:30 AM",
        "assigned_worker": "Vijay",
        "vehicle_number": "MH-14-GP-105",
    })
    scaffold_repo.toggle_waste_status(waste["id"], "Completed")

    sabha = scaffold_repo.create_gram_sabha({
        "title_en": "Special Water Review Sabha",
        "meeting_date": "2026-11-15 11:00",
        "agenda": ["Water tank repair", "Solar pumps"],
    })
    scaffold_repo.complete_gram_sabha(sabha["id"], 110, "Approved tank repair.")

    usr = scaffold_repo.create_user({"full_name": "Mohan Kulkarni", "phone": "+91 9700000001", "role": "staff", "department": "Road Dept.", "ward": 1})
    scaffold_repo.toggle_user_active(usr["id"])

    # 6. Copilot & Monthly Brief PDF
    cop = ai.ask_copilot("Which ward has most pending complaints?", lang="en")
    assert cop.answer_text
    snap = analytics_repo.dashboard_snapshot()
    brief = ai.generate_monthly_brief(snap).model_dump()
    out_pdf = pdf.export_monthly_brief("Awasari Khurd", brief, snap, output_path=tmp_path / "brief.pdf")
    assert out_pdf.exists() and out_pdf.stat().st_size > 1000

    # 7. UI Shell, LoginDialog & All 12 Views + Sidebar Toggle + Language Toggle
    qt_app = QApplication.instance() or QApplication([])
    auth = AuthService(cloud)
    login = LoginDialog(auth)
    assert login.role_combo.count() >= 4
    login.close()

    translator = Translator("en")
    session = auth.login_offline_demo("Sarpanch (Suresh Patil)")
    win = MainWindow(settings, db, sync_engine, translator, session, ai, sms, pdf)
    assert len(win.views) == 14
    for tab_key in win.views:
        win._on_nav(tab_key)
    win.topbar.sidebar_toggled.emit()
    win.topbar.sidebar_toggled.emit()
    translator.set_language("mr")
    translator.set_language("en")
    win.close()
    qt_app.processEvents()

    # 8. Local Sync Bridge API (Villager Web <-> Admin SQLite)
    from fastapi.testclient import TestClient
    from app.services.local_bridge import create_bridge_app

    client = TestClient(create_bridge_app(db, ai_service=ai))
    assert client.get("/api/health").json()["ok"] is True
    chat_res = client.post("/api/ai/chat", json={"query": "Which ward has most complaints?", "lang": "en"})
    assert chat_res.status_code == 200 and chat_res.json()["reply"]
    snap_res = client.get("/api/snapshot").json()
    assert len(snap_res["complaints"]) >= 7
    assert len(snap_res["works"]) >= 6

    web_cmp = client.post("/api/complaints", json={
        "citizen_name": "Web Villager",
        "citizen_phone": "+91 9800001111",
        "ward": 2,
        "location_text": "Near Market",
        "category": "Water Supply",
        "title": "Tap leaking",
        "description": "Main tap pipe leaking",
        "lang": "mr",
    }).json()
    assert web_cmp["ticket_number"].startswith("#GP")
    fb_res = client.post(f"/api/complaints/{web_cmp['id']}/feedback", json={"rating": 5, "feedback": "Fast!"})
    assert fb_res.json()["citizen_rating"] == 5

    web_cert = client.post("/api/certificates", json={
        "applicant_name": "Web Citizen",
        "applicant_phone": "+91 9800001111",
        "ward": 2,
        "certificate_type": "Birth Certificate",
        "docs": ["Hospital Slip"],
    })
    assert web_cert.status_code == 200
    assert "application_no" in web_cert.json()

    # 9. Feature #1, #2, #3, #6, #7 checks
    assert len(snap_res["utilities"]) >= 3
    triage_res = client.post("/api/ai/triage", json={"text": "Ward 3 water pipe leaking"}).json()
    assert triage_res["category"] == "Water Supply"
    assert triage_res["detected_ward"] == 3

    # Verify / Re-open complaint flow
    reopen_res = client.post(
        f"/api/complaints/{web_cmp['id']}/verify",
        json={"confirmed": False, "note": "Still leaking"},
    ).json()
    assert reopen_res["status"] == "Pending"
    assert reopen_res["citizen_verified"] is False

    confirm_res = client.post(
        f"/api/complaints/{web_cmp['id']}/verify",
        json={"confirmed": True, "note": "Fixed now"},
    ).json()
    assert confirm_res["status"] == "Resolved"
    assert confirm_res["citizen_verified"] is True

    # Work audit + QR poster PDF
    first_work = snap_res["works"][0]
    audit_res = client.post(f"/api/works/{first_work['id']}/audit", json={"verified": True}).json()
    assert audit_res["verified_votes"] >= 1
    qr_pdf = pdf.export_work_qr_poster(
        "Awasari Khurd",
        audit_res,
        f"http://localhost:5173/#work={audit_res['id']}",
        output_path=str(tmp_path / "work_qr_poster.pdf"),
    )
    assert Path(qr_pdf).exists() and Path(qr_pdf).stat().st_size > 1000

    # 10. Citizen Registration (optional photo), Admin Accept/Reject & Login checks
    reg = client.post("/api/citizens/register", json={
        "full_name": "Kiran Pawar",
        "voter_id": "mh20267777",
        "password": "secret",
        "ward": 4,
    })
    assert reg.status_code == 200
    assert reg.json()["status"] == "Pending"
    cid = reg.json()["user"]["id"]

    # Duplicate Voter ID blocked
    dup_reg = client.post("/api/citizens/register", json={
        "full_name": "Kiran Duplicate",
        "voter_id": "MH20267777",
        "password": "secret",
    })
    assert dup_reg.status_code == 409

    # Login before approval returns Pending; wrong password returns 401; unknown returns 404
    assert client.post("/api/citizens/login", json={"identifier": "MH20267777", "password": "secret"}).json()["status"] == "Pending"
    assert client.post("/api/citizens/login", json={"identifier": "MH20267777", "password": "bad"}).status_code == 401
    assert client.post("/api/citizens/login", json={"identifier": "NOBODY", "password": "secret"}).status_code == 404

    # Admin Reject then Accept
    scaffold_repo.review_citizen_account(cid, approved=False, reviewer_name="Admin", reason="Check ward")
    rej_login = client.post("/api/citizens/login", json={"identifier": "Kiran Pawar", "password": "secret"}).json()
    assert rej_login["status"] == "Rejected"
    assert rej_login["user"]["rejection_reason"] == "Check ward"

    scaffold_repo.review_citizen_account(cid, approved=True, reviewer_name="Admin")
    app_login = client.post("/api/citizens/login", json={"identifier": "MH20267777", "password": "secret"}).json()
    assert app_login["status"] == "Approved"

    # 11. Persistent SMS settings + AndroidGatewayAdapter normalization
    from app.services.sms.android_gateway import AndroidGatewayAdapter
    settings.sms_adapter = "android_gateway"
    settings.android_sms_gateway_url = "172.18.192.51:8082"
    settings.android_sms_gateway_token = "tok-123"
    settings.sms_test_phone = "+91 98765 43210"
    scaffold_repo.save_sms_settings(settings)

    fresh_settings = AppSettings(local_db_path=db_file, gemini_api_key="", supabase_url="", supabase_anon_key="")
    scaffold_repo.load_sms_settings(fresh_settings)
    assert fresh_settings.sms_adapter == "android_gateway"
    assert fresh_settings.android_sms_gateway_url == "172.18.192.51:8082"
    assert fresh_settings.android_sms_gateway_token == "tok-123"
    assert fresh_settings.sms_test_phone == "+91 98765 43210"
    assert AndroidGatewayAdapter._clean_url("172.18.192.51:8082") == "http://172.18.192.51:8082"
    assert AndroidGatewayAdapter._clean_phone("+91 98765 43210") == "+919876543210"

    # 12. Instant SMS broadcast on adding a new Government Scheme
    new_sch = scheme_repo.create({
        "name_en": "Village Solar Yojana",
        "name_mr": "गाव सौर योजना",
        "category": "Energy",
        "department": "Energy",
        "description_en": "Solar grant for homes",
        "benefit_amount_text": "₹50,000",
        "eligibility_en": "All villagers",
        "eligibility_mr": "सर्व ग्रामस्थ",
        "required_documents_en": ["Residence Proof"],
    })
    sch_sms = sms.broadcast_new_scheme(new_sch)
    assert len(sch_sms) >= 1
    assert any(log["event_type"] == "scheme_added" for log in scaffold_repo.list_sms_logs())

    # 13. Emergency Services Directory + Official Certificate PDF + Digital E-Sign Desk
    emg = scaffold_repo.create_emergency_service({
        "name_en": "Village Fire Tender",
        "name_mr": "गाव अग्निशमन वाहन",
        "category": "Fire Brigade",
        "contact_number": "101",
        "secondary_number": "+91 2133 229900",
        "ward": 1,
        "availability": "24x7",
    })
    assert any(e["id"] == emg["id"] for e in client.get("/api/snapshot").json()["emergency_services"])

    # Certificate doc verification & signed official PDF issuance
    vp = scaffold_repo.get_village_profile()
    cert_pdf_path, cert_b64, cert_hash = pdf.generate_official_certificate_pdf(
        village=vp,
        cert_app=cert,
        signed_by="Suresh Patil",
        signer_role="Sarpanch",
        output_path=tmp_path / "official_cert.pdf",
    )
    assert cert_pdf_path.exists() and cert_b64.startswith("data:application/pdf;base64,") and len(cert_hash) == 16
    from PySide6.QtPdf import QPdfDocument
    _cert_qdoc = QPdfDocument()
    assert _cert_qdoc.load(str(cert_pdf_path)) == QPdfDocument.Error.None_
    assert _cert_qdoc.pageCount() == 1
    for _tp_idx, _tp_name in enumerate(["हयातीचा दाखला (Living Certificate)", "जन्म दाखला (Birth Form 5)"]):
        _tp_path, _, _ = pdf.generate_official_certificate_pdf(
            village=vp,
            cert_app={**cert, "certificate_type": _tp_name},
            signed_by="Suresh Patil",
            signer_role="Sarpanch",
            output_path=tmp_path / f"tpl_{_tp_idx}.pdf",
        )
        _tdoc = QPdfDocument()
        assert _tdoc.load(str(_tp_path)) == QPdfDocument.Error.None_
        assert _tdoc.pageCount() == 1
    issued = scaffold_repo.verify_and_issue_certificate(
        cert["id"],
        status="Approved",
        remarks="Verified & Signed",
        verified_by="Suresh Patil",
        issued_pdf_data_url=cert_b64,
        issued_qr_token=cert_hash,
    )
    assert issued["issued_qr_token"] == cert_hash

    # Digital E-Sign Request endpoint + signed PDF stamp
    sig_res = client.post("/api/sign-requests", json={
        "citizen_name": "Sunita Jadhav",
        "citizen_phone": "+91 9765001122",
        "ward": 4,
        "document_title": "Bonafide Recommendation",
        "signatory_role": "Sarpanch",
        "citizen_notes": "Please sign",
        "original_doc_name": "letter.txt",
    })
    assert sig_res.status_code == 200
    sig_row = sig_res.json()
    sig_pdf_path, sig_b64, sig_hash = pdf.generate_signed_document_pdf(
        village=vp,
        doc_req=sig_row,
        signed_by="Suresh Patil",
        signer_role="Sarpanch",
        official_remarks="Verified and signed",
        output_path=tmp_path / "signed_doc.pdf",
    )
    assert sig_pdf_path.exists() and sig_b64.startswith("data:application/pdf;base64,")
    done_sig = scaffold_repo.complete_sign_request(
        sig_row["id"],
        status="Signed",
        signed_by_name="Suresh Patil",
        official_remarks="Signed",
        signed_doc_data_url=sig_b64,
        signature_hash=sig_hash,
    )
    assert done_sig["status"] == "Signed"

    # Direct-on-attachment signing for BOTH Image and PDF uploads
    import base64 as _b64
    from app.ui.views.doc_signing_view import DirectDocumentSignCanvas, SignDocumentDialog

    # A) Image upload -> canvas opens it directly and outputs signed PNG attachment
    from PySide6.QtGui import QImage as _QImg
    from PySide6.QtCore import QBuffer as _QBuf, QIODevice as _QIODev
    sample_img = _QImg(200, 120, _QImg.Format.Format_ARGB32)
    sample_img.fill(0xFFFFFFFF)
    _qb = _QBuf()
    _qb.open(_QIODev.OpenModeFlag.WriteOnly)
    sample_img.save(_qb, "PNG")
    img_data_url = "data:image/png;base64," + _b64.b64encode(bytes(_qb.data())).decode("ascii")

    img_req = scaffold_repo.create_sign_request({
        "citizen_name": "Kiran Pawar",
        "citizen_phone": "+91 9811100011",
        "ward": 2,
        "document_title": "Signed Image Attachment",
        "signatory_role": "Talathi",
        "original_doc_name": "form.png",
        "original_doc_data_url": img_data_url,
    })
    dlg = SignDocumentDialog(img_req)
    assert isinstance(dlg.canvas, DirectDocumentSignCanvas)
    dlg.canvas._undo_history[0].append(dlg.canvas._ink_layers[0].copy())
    direct_img_path, direct_img_url, _ = pdf.sign_directly_on_attachment(
        village=vp,
        doc_req=img_req,
        signed_by="Talathi Officer",
        signer_role="Talathi",
        ink_layers_b64=dlg.canvas.export_ink_layers_b64(),
        composited_page_b64=dlg.canvas.export_composited_current_page_b64(),
        output_path=tmp_path / "direct_signed.png",
    )
    assert direct_img_path.exists() and direct_img_url.startswith("data:image/png;base64,")
    dlg.close()

    # B) PDF upload -> canvas renders pages via QPdfDocument & overlays ink directly onto PDF
    pdf_req = {**sig_row, "original_doc_data_url": cert_b64, "original_doc_name": "uploaded.pdf"}
    pdf_dlg = SignDocumentDialog(pdf_req)
    assert pdf_dlg.canvas.page_count >= 1
    pdf_dlg.canvas._undo_history[0].append(pdf_dlg.canvas._ink_layers[0].copy())
    direct_pdf_path, direct_pdf_url, _ = pdf.sign_directly_on_attachment(
        village=vp,
        doc_req=pdf_req,
        signed_by="Suresh Patil",
        signer_role="Sarpanch",
        ink_layers_b64=pdf_dlg.canvas.export_ink_layers_b64(),
        output_path=tmp_path / "direct_signed.pdf",
    )
    assert direct_pdf_path.exists() and direct_pdf_url.startswith("data:application/pdf;base64,")
    pdf_dlg.close()

    # 14. Comprehensive Record Room Vault, Office Register, Audit Trail & Full ZIP Backup
    import zipfile
    from app.db.repositories.records_repo import RecordsRepository
    from app.ui.views.reports_view import ReportsView

    records = RecordsRepository(db)
    vrec = records.add_vault_record({
        "record_category": "Inward Letter (आवक)",
        "title": "Zilla Parishad Jal Jeevan Order",
        "party_name": "CEO Zilla Parishad Pune",
        "ward": 0,
        "description": "Official inspection circular",
        "file_name": "zp_order.png",
        "file_data_url": img_data_url,
        "created_by": "Suresh Patil",
    })
    assert vrec["register_no"].startswith("REG-") and len(vrec["sha256_hash"]) == 16
    toggled = records.toggle_vault_archive(vrec["id"], actor="Suresh Patil")
    assert toggled["is_archived"] == 1
    assert records.toggle_vault_archive(vrec["id"], actor="Suresh Patil")["is_archived"] == 0

    vault_docs = records.gather_all_documents()
    assert any(d["category"] == "Issued Certificates" for d in vault_docs)
    assert any(d["category"] == "Office Register Uploads" for d in vault_docs)

    audit_items = records.list_audit_trail()
    assert any(ev["action"] == "VAULT_RECORD_ADDED" for ev in audit_items)
    assert any(ev["module"] == "Certificates" for ev in audit_items)

    inv = records.get_complete_inventory_counts()
    assert inv["total_records"] >= 10 and inv["total_documents"] >= 2

    reg_pdf = pdf.export_master_register_pdf(
        village=vp,
        section_title="Audit Trail Test Register",
        headers=["Time", "Module", "Action", "Summary"],
        rows=[[a["timestamp"][:10], a["module"], a["action"], a["summary"]] for a in audit_items[:15]],
        output_path=tmp_path / "audit_register.pdf",
    )
    assert reg_pdf.exists() and reg_pdf.stat().st_size > 2000

    zip_path, manifest = records.create_complete_backup_zip(output_path=tmp_path / "full_backup.zip")
    assert zip_path.exists() and manifest["archived_file_count"] >= 20
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        assert "database/mazi_gp_backup.db" in names
        assert "MANIFEST_SHA256.json" in names
        assert "registers_csv/17_office_register_vault.csv" in names
        assert any(n.startswith("documents/01_Issued_Certificates/") for n in names)

    rep_view = ReportsView(analytics_repo, comp_repo, work_repo, scaffold_repo, ai, pdf, lambda *_: None)
    assert rep_view.sub_tabs.count() == 6
    for ti in range(rep_view.sub_tabs.count()):
        rep_view.sub_tabs.setCurrentIndex(ti)
    rep_view.ops_dataset.setCurrentIndex(3)  # Financial Ledger
    rep_view.aud_dataset.setCurrentIndex(1)  # Citizens
    rep_view.close()

    # 15. Phase 1: Tax Assessments + UPI Verification + Tax Receipt PDF + QR Verify API + Pin & Marathi i18n
    from PySide6.QtPdf import QPdfDocument
    from app.ui.views.phase2_views import CertificatesView, FinanceView

    seeded_taxes = scaffold_repo.list_tax_assessments()
    assert len(seeded_taxes) >= 5
    new_tax = scaffold_repo.create_tax_assessment({
        "property_no": "GP-H-999",
        "owner_name": "Phase1 Taxpayer",
        "owner_phone": "+91 9822001122",
        "ward": 2,
        "house_tax": 500,
        "water_tax": 250,
    })
    assert new_tax["status"] == "Unpaid"

    upi_res = client.post(
        f"/api/tax/{new_tax['id']}/submit-upi",
        json={"paid_amount": 750, "utr_ref": "UPI202699887766"},
    )
    assert upi_res.status_code == 200 and upi_res.json()["status"] == "Verification Pending"

    tax_pdf_path, tax_pdf_b64, _ = pdf.generate_tax_receipt_pdf(
        village=vp,
        tax_row={**upi_res.json(), "receipt_no": "TAX2026-999"},
        issued_by="Gram Sevak",
        portal_base_url="http://localhost:5173",
        output_path=tmp_path / "tax_receipt.pdf",
    )
    assert tax_pdf_path.exists() and tax_pdf_b64.startswith("data:application/pdf;base64,")
    tax_doc = QPdfDocument()
    assert tax_doc.load(str(tax_pdf_path)) == QPdfDocument.Error.None_
    assert tax_doc.pageCount() == 1
    tax_doc.close()

    verified_tax = scaffold_repo.verify_and_issue_tax_receipt(
        new_tax["id"],
        approved=True,
        receipt_no="TAX2026-999",
        receipt_pdf_data_url=tax_pdf_b64,
    )
    assert verified_tax and verified_tax["status"] == "Paid"
    assert any(
        tx["reference_no"] == "UPI202699887766" and "TAX2026-999" in tx["title"]
        for tx in scaffold_repo.list_finance(tx_type="Income")
    )

    # Public Verification endpoint checks
    assert client.get("/api/verify/TAX2026-999").json()["found"] is True
    cert_app_no = scaffold_repo.list_certificates()[0]["application_no"]
    assert client.get(f"/api/verify/{cert_app_no}").json()["found"] is True
    assert client.get("/api/verify/NON_EXISTENT_HASH_999").status_code == 404
    assert client.post("/api/ai/transcribe", json={"audio_b64": "", "lang": "mr"}).status_code == 400

    # Role PIN LoginDialog + Runtime Marathi Translator on Phase 2 Views
    pin_dlg = LoginDialog(auth, expected_pin="4321")
    assert hasattr(pin_dlg, "pin_in")
    pin_dlg.close()

    tr = Translator("en")
    fin_view = FinanceView(scaffold_repo, lambda *_: None, lambda: None, pdf_service=pdf, translator=tr)
    cert_view = CertificatesView(scaffold_repo, sms, lambda *_: None, lambda: None, pdf_service=pdf, translator=tr)
    assert fin_view.tabs.count() == 2
    tr.set_language("mr")
    assert tr.tr("finance_title") != "finance_title"
    fin_view.close()
    cert_view.close()

    db.close()
