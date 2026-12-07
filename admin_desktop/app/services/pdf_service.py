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
