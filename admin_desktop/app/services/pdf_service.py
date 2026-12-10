"""Bilingual (Marathi + English) PDF Report Exporter using ReportLab."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import ASSETS_DIR, EXPORTS_DIR


def _register_devanagari_font() -> str:
    """Register a Devanagari-capable TTF font (bundled or Windows Nirmala/Mangal)."""
    candidates = [
        ASSETS_DIR / "fonts" / "NotoSansDevanagari-Regular.ttf",
        Path(r"C:\Windows\Fonts\Nirmala.ttc"),
        Path(r"C:\Windows\Fonts\mangal.ttf"),
    ]
    for path in candidates:
        if path.exists():
            try:
                pdfmetrics.registerFont(TTFont("GPDevanagari", str(path)))
                return "GPDevanagari"
            except Exception:
                continue
    return "Helvetica"


class PDFReportService:
    """Generates clean bilingual PDF reports for Gram Sabha and Audit exports."""

    def export_monthly_brief(
        self,
        village_name: str,
        brief: dict[str, Any],
        snapshot: dict[str, Any],
        output_path: Path | None = None,
    ) -> Path:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out = output_path or (EXPORTS_DIR / f"GramSabha_Brief_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
        font_name = _register_devanagari_font()

        doc = SimpleDocTemplate(str(out), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("GPTitle", parent=styles["Heading1"], fontName=font_name, fontSize=16, textColor=colors.HexColor("#1B7F4C"))
        h2_style = ParagraphStyle("GPH2", parent=styles["Heading2"], fontName=font_name, fontSize=12, textColor=colors.HexColor("#0F172A"), spaceBefore=10)
        body_style = ParagraphStyle("GPBody", parent=styles["BodyText"], fontName=font_name, fontSize=10, leading=15)

        story = [
            Paragraph(f"Mazi Grampanchayat — {village_name}", title_style),
            Paragraph(f"Monthly Gram Sabha Executive Brief ({brief.get('period_label', 'Current Period')})", h2_style),
            Spacer(1, 8),
        ]

        c = snapshot["complaints"]
        w = snapshot["works"]
        f = snapshot["finance"]
        kpi_data = [
            ["Metric", "Value", "Details"],
            ["Complaints", str(c["Total"]), f"Pending: {c['Pending']} | In Progress: {c['In Progress']} | Resolved: {c['Resolved']}"],
            ["Public Works", str(w["Total"]), f"Ongoing: {w['Ongoing']} | Completed: {w['Completed']} | Delayed: {w['Delayed']}"],
            ["Funds Balance", f"Rs. {f['balance']:,.0f}", f"Received: Rs. {f['received']:,.0f} | Spent: Rs. {f['spent']:,.0f}"],
        ]
        table = Table(kpi_data, colWidths=[110, 90, 310])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B7F4C")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend([table, Spacer(1, 12)])

        story.append(Paragraph("Executive Summary (English)", h2_style))
        story.append(Paragraph(brief.get("executive_summary_en", ""), body_style))

        story.append(Paragraph("कार्यकारी सारांश (मराठी)", h2_style))
        story.append(Paragraph(brief.get("executive_summary_mr", ""), body_style))

        if brief.get("key_highlights"):
            story.append(Paragraph("Key Highlights", h2_style))
            for item in brief["key_highlights"]:
                story.append(Paragraph(f"• {item}", body_style))

        if brief.get("overdue_attention_items"):
            story.append(Paragraph("Overdue / Attention Items", h2_style))
            for item in brief["overdue_attention_items"]:
                story.append(Paragraph(f"• {item}", body_style))

        doc.build(story)
        return out

    def export_work_qr_poster(
        self,
        village_name: str,
        work: dict[str, Any],
        qr_url: str,
        output_path: Path | None = None,
    ) -> Path:
        """Generate a printable Ward/Work Site Transparency QR Poster PDF using qrcode."""
        import qrcode
        from reportlab.platypus import Image as RLImage

        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        safe_code = work["work_code"].replace("/", "-")
        out = output_path or (EXPORTS_DIR / f"QR_Poster_{safe_code}.pdf")
        qr_img_path = EXPORTS_DIR / f"_tmp_qr_{safe_code}.png"
        qrcode.make(qr_url).save(qr_img_path)

        font_name = _register_devanagari_font()
        doc = SimpleDocTemplate(str(out), pagesize=A4, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("QRTitle", parent=styles["Heading1"], fontName=font_name, fontSize=18, alignment=1, textColor=colors.HexColor("#1B7F4C"))
        sub_style = ParagraphStyle("QRSub", parent=styles["Heading2"], fontName=font_name, fontSize=13, alignment=1, textColor=colors.HexColor("#0F172A"))
        body_style = ParagraphStyle("QRBody", parent=styles["BodyText"], fontName=font_name, fontSize=11, leading=16, alignment=1)

        story = [
            Paragraph(f"माझी ग्रामपंचायत — {village_name}", title_style),
            Paragraph("सार्वजनिक विकास काम पारदर्शकता फलक (Public Work Transparency Board)", sub_style),
            Spacer(1, 14),
            Paragraph(f"<b>{work['work_code']} • {work.get('title_mr') or work['title_en']}</b>", sub_style),
            Paragraph(f"{work['title_en']} | Ward {work['ward']} ({work['location_text']})", body_style),
            Spacer(1, 14),
            RLImage(str(qr_img_path), width=200, height=200),
            Spacer(1, 12),
            Paragraph(
                "<b>कामाची सद्यस्थिती, खर्च आणि छायाचित्रे पाहण्यासाठी हा QR कोड स्कॅन करा.</b><br/>"
                "Scan to check live budget, progress %, contractor details &amp; verify work quality.",
                body_style,
            ),
            Spacer(1, 14),
        ]

        info_table = Table(
            [
                ["Estimated Cost", f"Rs. {float(work['estimated_cost']):,.0f}"],
                ["Department", str(work["department"])],
                ["Contractor", str(work.get("contractor_name") or "-")],
                ["Start / Target End", f"{work['start_date']}  →  {work['expected_end_date']}"],
                ["Current Progress", f"{work['progress_percent']}% ({work['status']})"],
                ["QR Portal Link", qr_url],
            ],
            colWidths=[150, 340],
        )
        info_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ECFDF5")),
            ("PADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(info_table)
        doc.build(story)
        try:
            qr_img_path.unlink(missing_ok=True)
        except Exception:
            pass
        return out

    @staticmethod
    def _save_b64_temp_image(data_url: str, dest: Path) -> bool:
        import base64

        if not data_url or "," not in data_url or not data_url.startswith("data:image/"):
            return False
        try:
            raw = base64.b64decode(data_url.split(",", 1)[1])
            dest.write_bytes(raw)
            return True
        except Exception:
            return False

    def generate_official_certificate_pdf(
        self,
        village: dict[str, Any],
        cert_app: dict[str, Any],
        signed_by: str,
        signer_role: str = "Gram Sevak / Sarpanch",
        signature_b64: str = "",
        output_path: Path | None = None,
    ) -> tuple[Path, str, str]:
        """Generate an official digitally signed bilingual Grampanchayat Certificate PDF + base64 data URL."""
        import base64
        import hashlib
        import qrcode
        from reportlab.platypus import Image as RLImage

        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        app_no = str(cert_app["application_no"]).replace("/", "-")
        out = output_path or (EXPORTS_DIR / f"Certificate_{app_no}.pdf")
        issued_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        sig_hash = hashlib.sha256(
            f"{app_no}|{cert_app['applicant_name']}|{cert_app['certificate_type']}|{signed_by}|{issued_at}".encode("utf-8")
        ).hexdigest()[:16].upper()

        qr_path = EXPORTS_DIR / f"_tmp_cert_qr_{app_no}.png"
        sig_img_path = EXPORTS_DIR / f"_tmp_cert_sig_{app_no}.png"
        qr_payload = f"MaziGP-Verified|{app_no}|{cert_app['applicant_name']}|{cert_app['certificate_type']}|{sig_hash}"
        qrcode.make(qr_payload).save(qr_path)
        has_sig_img = self._save_b64_temp_image(signature_b64, sig_img_path)

        v_en = village.get("village_name_en", "Awasari Khurd")
        v_mr = village.get("village_name_mr", "अवसरी खुर्द")
        tal_en = village.get("taluka_en", "Ambegaon")
        dist_en = village.get("district_en", "Pune")

        font_name = _register_devanagari_font()
        doc = SimpleDocTemplate(str(out), pagesize=A4, rightMargin=42, leftMargin=42, topMargin=38, bottomMargin=38)
        styles = getSampleStyleSheet()
        top_banner = ParagraphStyle("CertTop", parent=styles["Normal"], fontName=font_name, fontSize=10, alignment=1, textColor=colors.HexColor("#475569"))
        title_style = ParagraphStyle("CertTitle", parent=styles["Heading1"], fontName=font_name, fontSize=18, alignment=1, textColor=colors.HexColor("#065F46"), spaceAfter=4)
        sub_style = ParagraphStyle("CertSub", parent=styles["Heading2"], fontName=font_name, fontSize=13, alignment=1, textColor=colors.HexColor("#0F172A"), spaceAfter=10)
        body_style = ParagraphStyle("CertBody", parent=styles["BodyText"], fontName=font_name, fontSize=11, leading=18, spaceAfter=8)
        small_style = ParagraphStyle("CertSmall", parent=styles["Normal"], fontName=font_name, fontSize=9, leading=13, textColor=colors.HexColor("#334155"))

        docs_list = cert_app.get("docs") or []
        uploaded = cert_app.get("uploaded_docs") or []
        verified_names = [u.get("name", "Doc") for u in uploaded if u.get("status") != "Rejected"] or docs_list or ["Counter Verified"]

        story = [
            Paragraph("महाराष्ट्र शासन ग्रामविकास विभाग  |  Government of Maharashtra", top_banner),
            Paragraph(f"ग्रामपंचायत कार्यालय, {v_mr}  (Grampanchayat {v_en})", title_style),
            Paragraph(f"Taluka: {tal_en}, District: {dist_en} • Pin: {village.get('pincode', '412405')}", top_banner),
            Spacer(1, 10),
            Paragraph(f"<u>अधिकृत डिजिटल प्रमाणपत्र  /  OFFICIAL DIGITAL CERTIFICATE</u>", sub_style),
            Spacer(1, 6),
        ]

        meta_table = Table(
            [
                ["Certificate No / प्रमाणपत्र क्र.", str(cert_app["application_no"]), "Issue Date / दिनांक", issued_at],
                ["Certificate Type / प्रकार", str(cert_app["certificate_type"]), "Ward / प्रभाग", f"Ward {cert_app.get('ward', '-')}"],
            ],
            colWidths=[140, 130, 110, 120],
        )
        meta_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ECFDF5")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#ECFDF5")),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend([meta_table, Spacer(1, 14)])

        story.append(Paragraph(
            f"प्रमाणित करण्यात येते की, श्री./श्रीमती <b>{cert_app['applicant_name']}</b> (संपर्क: {cert_app['applicant_phone']}), "
            f"रा. वॉर्ड क्र. {cert_app.get('ward', 1)}, मौजे <b>{v_mr}</b>, ता. {tal_en}, जि. {dist_en} यांची ग्रामपंचायत अभिलेख व "
            f"सादर केलेल्या कागदपत्रांनुसार यशस्वी पडताळणी करण्यात आली असून त्यांना हा <b>{cert_app['certificate_type']}</b> अधिकृतरीत्या वितरित करण्यात येत आहे.",
            body_style,
        ))
        story.append(Paragraph(
            f"This is to certify that <b>{cert_app['applicant_name']}</b>, resident of Ward {cert_app.get('ward', 1)}, "
            f"Village <b>{v_en}</b>, Taluka {tal_en}, District {dist_en}, has passed official Grampanchayat record and document verification "
            f"and is hereby issued this <b>{cert_app['certificate_type']}</b>.",
            body_style,
        ))
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>Verified Supporting Documents:</b> {', '.join(verified_names)}", small_style))
        if cert_app.get("remarks"):
            story.append(Paragraph(f"<b>Official Verification Remarks:</b> {cert_app['remarks']}", small_style))
        story.append(Spacer(1, 16))

        sig_cell_items: list[Any] = []
        if has_sig_img:
            sig_cell_items.append(RLImage(str(sig_img_path), width=120, height=44))
        sig_cell_items.append(Paragraph(
            f"<b>DIGITALLY SIGNED &amp; VERIFIED</b><br/>"
            f"Signed By: {signed_by} ({signer_role})<br/>"
            f"Date: {issued_at}<br/>"
            f"E-Sign Hash: {sig_hash}",
            small_style,
        ))

        seal_table = Table(
            [
                [
                    RLImage(str(qr_path), width=92, height=92),
                    sig_cell_items,
                ]
            ],
            colWidths=[120, 380],
        )
        seal_table.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#065F46")),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING", (0, 0), (-1, -1), 10),
        ]))
        story.append(seal_table)
        doc.build(story)

        pdf_b64 = "data:application/pdf;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
        for p in (qr_path, sig_img_path):
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass
        return out, pdf_b64, sig_hash

    def generate_signed_document_pdf(
        self,
        village: dict[str, Any],
        doc_req: dict[str, Any],
        signed_by: str,
        signer_role: str,
        official_remarks: str = "",
        signature_b64: str = "",
        output_path: Path | None = None,
    ) -> tuple[Path, str, str]:
        """Stamp an official QR seal & digital signature onto a citizen's uploaded document request."""
        import base64
        import hashlib
        import qrcode
        from reportlab.platypus import Image as RLImage

        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        req_no = str(doc_req["request_no"]).replace("/", "-")
        out = output_path or (EXPORTS_DIR / f"Signed_{req_no}.pdf")
        signed_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        sig_hash = hashlib.sha256(
            f"{req_no}|{doc_req['citizen_name']}|{doc_req['document_title']}|{signed_by}|{signed_at}".encode("utf-8")
        ).hexdigest()[:16].upper()

        qr_path = EXPORTS_DIR / f"_tmp_sign_qr_{req_no}.png"
        sig_img_path = EXPORTS_DIR / f"_tmp_sign_hand_{req_no}.png"
        doc_img_path = EXPORTS_DIR / f"_tmp_sign_doc_{req_no}.png"
        qrcode.make(f"MaziGP-ESign|{req_no}|{signer_role}|{signed_by}|{sig_hash}").save(qr_path)
        has_sig_img = self._save_b64_temp_image(signature_b64, sig_img_path)
        has_doc_img = self._save_b64_temp_image(str(doc_req.get("original_doc_data_url") or ""), doc_img_path)

        v_en = village.get("village_name_en", "Awasari Khurd")
        v_mr = village.get("village_name_mr", "अवसरी खुर्द")
        font_name = _register_devanagari_font()
        doc = SimpleDocTemplate(str(out), pagesize=A4, rightMargin=40, leftMargin=40, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("SignTitle", parent=styles["Heading1"], fontName=font_name, fontSize=16, alignment=1, textColor=colors.HexColor("#065F46"))
        body_style = ParagraphStyle("SignBody", parent=styles["BodyText"], fontName=font_name, fontSize=10.5, leading=15)
        small_style = ParagraphStyle("SignSmall", parent=styles["Normal"], fontName=font_name, fontSize=9, leading=13, textColor=colors.HexColor("#334155"))

        story: list[Any] = [
            Paragraph(f"ग्रामपंचायत {v_mr} (Grampanchayat {v_en}) — डिजिटल स्वाक्षरी प्रमाणपत्र", title_style),
            Spacer(1, 8),
        ]
        info = Table(
            [
                ["E-Sign Ref No", str(doc_req["request_no"]), "Signed Date", signed_at],
                ["Citizen Name", str(doc_req["citizen_name"]), "Ward / Phone", f"Ward {doc_req.get('ward', 1)} • {doc_req['citizen_phone']}"],
                ["Document Title", str(doc_req["document_title"]), "Requested Authority", str(doc_req.get("signatory_role", signer_role))],
            ],
            colWidths=[110, 150, 110, 140],
        )
        info.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ECFDF5")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#ECFDF5")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend([info, Spacer(1, 10)])

        if doc_req.get("citizen_notes"):
            story.append(Paragraph(f"<b>Citizen Request Notes:</b> {doc_req['citizen_notes']}", body_style))
        if official_remarks:
            story.append(Paragraph(f"<b>Official Endorsement / Remarks:</b> {official_remarks}", body_style))
        story.append(Spacer(1, 8))

        if has_doc_img:
            story.append(Paragraph(f"<b>Attached Citizen Document ({doc_req.get('original_doc_name') or 'Document'}):</b>", small_style))
            story.append(Spacer(1, 4))
            story.append(RLImage(str(doc_img_path), width=360, height=250, kind="proportional"))
            story.append(Spacer(1, 10))
        elif doc_req.get("original_doc_name"):
            story.append(Paragraph(f"<b>Original Submitted File:</b> {doc_req['original_doc_name']} (Authenticated &amp; Endorsed by Office)", small_style))
            story.append(Spacer(1, 8))

        sig_cell: list[Any] = []
        if has_sig_img:
            sig_cell.append(RLImage(str(sig_img_path), width=120, height=44))
        sig_cell.append(Paragraph(
            f"<b>DIGITALLY ATTESTED &amp; SIGNED</b><br/>"
            f"Authority: {signer_role}<br/>"
            f"Signed By: {signed_by}<br/>"
            f"Timestamp: {signed_at}<br/>"
            f"Verification Hash: {sig_hash}",
            small_style,
        ))

        seal = Table([[RLImage(str(qr_path), width=88, height=88), sig_cell]], colWidths=[110, 400])
        seal.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#065F46")),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING", (0, 0), (-1, -1), 9),
        ]))
        story.append(seal)
        doc.build(story)

        pdf_b64 = "data:application/pdf;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
        for p in (qr_path, sig_img_path, doc_img_path):
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass
        return out, pdf_b64, sig_hash

    def sign_directly_on_attachment(
        self,
        village: dict[str, Any],
        doc_req: dict[str, Any],
        signed_by: str,
        signer_role: str,
        ink_layers_b64: dict[int, str],
        composited_page_b64: str = "",
        add_seal_footer: bool = True,
        official_remarks: str = "",
        output_path: Path | None = None,
    ) -> tuple[Path, str, str]:
        """Apply official drawn ink directly onto citizen's uploaded PDF (via pypdf) or image."""
        import base64
        import hashlib
        import io
        from PIL import Image, ImageDraw
        from pypdf import PdfReader, PdfWriter
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.utils import ImageReader

        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        req_no = str(doc_req["request_no"]).replace("/", "-")
        signed_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        sig_hash = hashlib.sha256(
            f"{req_no}|{doc_req['citizen_name']}|{signed_by}|{signer_role}|{signed_at}".encode("utf-8")
        ).hexdigest()[:16].upper()

        orig_url = str(doc_req.get("original_doc_data_url") or "")

        # Case 1: Original attachment is PDF -> overlay drawn signature directly on each signed PDF page
        if orig_url.startswith("data:application/pdf") and "," in orig_url:
            out = output_path or (EXPORTS_DIR / f"Signed_Attachment_{req_no}.pdf")
            raw_pdf = base64.b64decode(orig_url.split(",", 1)[1])
            reader = PdfReader(io.BytesIO(raw_pdf))
            writer = PdfWriter()
            for idx, page in enumerate(reader.pages):
                pw = float(page.mediabox.width)
                ph = float(page.mediabox.height)
                ink_b64 = ink_layers_b64.get(idx, "")
                if ink_b64 and "," in ink_b64:
                    overlay_buf = io.BytesIO()
                    c = rl_canvas.Canvas(overlay_buf, pagesize=(pw, ph))
                    ink_raw = base64.b64decode(ink_b64.split(",", 1)[1])
                    c.drawImage(ImageReader(io.BytesIO(ink_raw)), 0, 0, width=pw, height=ph, mask="auto")
                    if add_seal_footer and idx == len(reader.pages) - 1:
                        c.setFillColorRGB(0.02, 0.37, 0.27)
                        c.setFont("Helvetica-Bold", 7.5)
                        v_en = village.get("village_name_en", "Awasari Khurd")
                        c.drawString(16, 12, f"E-Signed by {signed_by} ({signer_role}) • GP {v_en} • {signed_at} • Hash:{sig_hash}")
                    c.save()
                    overlay_buf.seek(0)
                    overlay_page = PdfReader(overlay_buf).pages[0]
                    page.merge_page(overlay_page)
                writer.add_page(page)
            with out.open("wb") as fh:
                writer.write(fh)
            data_url = "data:application/pdf;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
            return out, data_url, sig_hash

        # Case 2: Image attachment (or rendered document canvas) -> direct composited PNG signed attachment
        if composited_page_b64 and "," in composited_page_b64:
            out = output_path or (EXPORTS_DIR / f"Signed_Attachment_{req_no}.png")
            img_raw = base64.b64decode(composited_page_b64.split(",", 1)[1])
            im = Image.open(io.BytesIO(img_raw)).convert("RGBA")
            if add_seal_footer:
                banner_h = max(36, int(im.height * 0.045))
                stamped = Image.new("RGBA", (im.width, im.height + banner_h), (248, 250, 252, 255))
                stamped.paste(im, (0, 0))
                draw = ImageDraw.Draw(stamped)
                draw.rectangle([(0, im.height), (im.width, im.height + banner_h)], fill=(6, 95, 70, 255))
                v_en = village.get("village_name_en", "Awasari Khurd")
                stamp_txt = f"Digitally Signed: {signed_by} ({signer_role}) | GP {v_en} | {signed_at} | ID: {sig_hash}"
                draw.text((14, im.height + max(8, banner_h // 4)), stamp_txt, fill=(255, 255, 255, 255))
                im = stamped
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="PNG")
            out.write_bytes(buf.getvalue())
            data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
            return out, data_url, sig_hash

        # Fallback to formal signed PDF summary if no canvas image passed
        return self.generate_signed_document_pdf(
            village=village,
            doc_req=doc_req,
            signed_by=signed_by,
            signer_role=signer_role,
            official_remarks=official_remarks,
            signature_b64=ink_layers_b64.get(0, ""),
            output_path=output_path,
        )
