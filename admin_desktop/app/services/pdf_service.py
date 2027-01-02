"""Bilingual (Marathi + English) Official Certificate, QR Poster & E-Sign PDF Generator.

Uses PySide6's HarfBuzz/DirectWrite QPdfWriter + QTextDocument so Devanagari Marathi
conjuncts, velanti (ि), rafar (र्), and tables render with 100% typographic accuracy.
"""

from __future__ import annotations

import base64
import hashlib
import html
import io
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPageLayout, QPageSize, QPdfWriter, QPen, QTextDocument
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from app.config import EXPORTS_DIR
from app.ui.components.icons import CREST_LOGO_SVG


def _ensure_qt_app() -> None:
    if QApplication.instance() is None:
        QApplication([])


def _crest_data_url(size: int = 84) -> str:
    renderer = QSvgRenderer(CREST_LOGO_SVG.encode("utf-8"))
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    renderer.render(p, QRectF(0, 0, size, size))
    p.end()
    from PySide6.QtCore import QBuffer, QIODevice

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(bytes(buf.data())).decode("ascii")


def _qr_data_url(payload: str, box_size: int = 8) -> str:
    import qrcode

    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def _render_html_to_pdf(
    html_body: str,
    out_path: Path | str,
    add_ornamental_border: bool = False,
    fit_one_page: bool = False,
) -> Path:
    """Render HTML/CSS via Qt HarfBuzz text engine onto crisp 150-DPI A4 PDF."""
    _ensure_qt_app()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    dpi = 150
    writer = QPdfWriter(str(out_path))
    writer.setResolution(dpi)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(10, 10, 10, 10), QPageLayout.Unit.Millimeter)

    w_px = writer.width()
    h_px = writer.height()
    inset_px = 32 if add_ornamental_border else 0
    footer_px = 26 if add_ornamental_border else 0
    content_w = float(w_px - 2 * inset_px)
    content_h = float(h_px - 2 * inset_px - footer_px)

    doc = QTextDocument()
    doc.documentLayout().setPaintDevice(writer)
    doc.setDefaultFont(QFont("Nirmala UI", 10))
    doc.setPageSize(QSizeF(content_w, content_h))
    doc.setHtml(html_body)

    fit_scale = 1.0
    if fit_one_page:
        # Measure natural unwrapped height cleanly and fit onto 1 single A4 page if needed
        doc.setPageSize(QSizeF(content_w, 200000.0))
        doc_h = float(doc.documentLayout().documentSize().height())
        if doc_h > content_h:
            fit_scale = max(0.65, content_h / (doc_h + 4.0))
            doc.setPageSize(QSizeF(content_w, doc_h + 8.0))
        else:
            doc.setPageSize(QSizeF(content_w, content_h))

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    total_pages = 1 if fit_one_page else max(1, doc.pageCount())
    for pg in range(total_pages):
        if pg > 0:
            writer.newPage()

        if add_ornamental_border:
            painter.save()
            painter.setPen(QPen(QColor("#065F46"), 4))
            painter.drawRect(2, 2, w_px - 4, h_px - 4)
            painter.setPen(QPen(QColor("#D97706"), 1.8))
            painter.drawRect(12, 12, w_px - 24, h_px - 24)

            # Corner emerald squares for classic Maharashtra Sanad/Dakhla framing
            painter.setBrush(QColor("#065F46"))
            painter.setPen(Qt.PenStyle.NoPen)
            for cx, cy in ((2, 2), (w_px - 16, 2), (2, h_px - 16), (w_px - 16, h_px - 16)):
                painter.drawRect(cx, cy, 14, 14)

            # Subtle bottom footer inside the double frame
            painter.setPen(QColor("#64748B"))
            f_foot = QFont("Nirmala UI", 8)
            painter.setFont(f_foot)
            painter.drawText(
                QRectF(inset_px, h_px - 34, w_px - 2 * inset_px, 18),
                Qt.AlignmentFlag.AlignCenter,
                f"Mazi Grampanchayat • Digital Maharashtra Governance System • Page {pg + 1}/{total_pages}",
            )
            painter.restore()

        painter.save()
        if fit_one_page and fit_scale < 1.0:
            x_off = inset_px + (content_w * (1.0 - fit_scale)) / 2.0
            painter.translate(x_off, inset_px)
            painter.scale(fit_scale, fit_scale)
            doc.drawContents(painter, QRectF(0, 0, content_w, content_h / fit_scale))
        else:
            painter.translate(inset_px, inset_px - pg * content_h)
            clip = QRectF(0, pg * content_h, content_w, content_h)
            doc.drawContents(painter, clip)
        painter.restore()

    painter.end()
    return out_path


def _certificate_template_details(
    cert_type: str,
    applicant: str,
    phone: str,
    ward: Any,
    v_mr: str,
    v_en: str,
    tal_mr: str,
    tal_en: str,
    dist_mr: str,
    dist_en: str,
    issued_at: str,
) -> dict[str, str]:
    """Return authentic Maharashtra Grampanchayat bilingual wording tailored to each Dakhla."""
    low = cert_type.lower()

    if "birth" in low or "जन्म" in cert_type:
        return {
            "act_mr": "जन्म व मृत्यू नोंदणी अधिनियम, १९६९ च्या कलम १२ / १७ अन्वये (नमुना क्र. ५)",
            "act_en": "Issued under Section 12/17 of Registration of Births & Deaths Act, 1969 (Form No. 5)",
            "heading_mr": "जन्म प्रमाणपत्र (BIRTH CERTIFICATE)",
            "registrar_mr": "निबंधक (जन्म व मृत्यू नोंदणी) तथा ग्रामसेवक",
            "registrar_en": "Registrar (Birth & Death) / Gram Sevak",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, खालील तपशील मौजे <b>{v_mr}</b>, ता. {tal_mr}, जि. {dist_mr} येथील "
                f"ग्रामपंचायतीच्या मूळ जन्म नोंदवहीतून घेण्यात आला आहे. अर्जदार श्री./श्रीमती <b>{applicant}</b> (वॉर्ड क्र. {ward}, संपर्क: {phone}) "
                f"यांनी सादर केलेल्या रुग्णालय जन्म नोंद व कागदपत्रांची पडताळणी करून हा अधिकृत <b>जन्म दाखला</b> वितरित करण्यात येत आहे."
            ),
            "body_en": (
                f"This is to certify that the particulars below are extracted from the original Register of Births of Grampanchayat "
                f"<b>{v_en}</b>, Taluka {tal_en}, District {dist_en}. Upon verifying hospital birth records submitted by <b>{applicant}</b> (Ward {ward}), "
                f"this official Birth Certificate (Form 5) is hereby issued."
            ),
        }

    if "death" in low or "मृत्यू" in cert_type:
        return {
            "act_mr": "जन्म व मृत्यू नोंदणी अधिनियम, १९६९ च्या कलम १२ / १७ अन्वये (नमुना क्र. ६)",
            "act_en": "Issued under Section 12/17 of Registration of Births & Deaths Act, 1969 (Form No. 6)",
            "heading_mr": "मृत्यू प्रमाणपत्र (DEATH CERTIFICATE)",
            "registrar_mr": "निबंधक (जन्म व मृत्यू नोंदणी) तथा ग्रामसेवक",
            "registrar_en": "Registrar (Birth & Death) / Gram Sevak",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, मौजे <b>{v_mr}</b>, ता. {tal_mr}, जि. {dist_mr} येथील ग्रामपंचायत मृत्यू नोंदवहीत "
                f"अधिकृत नोंद असून अर्जदार श्री./श्रीमती <b>{applicant}</b> (वॉर्ड क्र. {ward}, संपर्क: {phone}) यांनी सादर केलेल्या "
                f"वैद्यकीय व ओळख कागदपत्रांच्या पडताळणीनंतर हा अधिकृत <b>मृत्यू दाखला</b> वितरित करण्यात येत आहे."
            ),
            "body_en": (
                f"This is to certify that the death record has been duly verified in the Death Register of Grampanchayat <b>{v_en}</b>, "
                f"Taluka {tal_en}, District {dist_en}, against supporting medical records submitted by <b>{applicant}</b> (Ward {ward})."
            ),
        }

    if "marriage" in low or "विवाह" in cert_type:
        return {
            "act_mr": "महाराष्ट्र विवाह मंडळांचे विनियमन आणि विवाह नोंदणी अधिनियम, १९९८ अन्वये (नमुना ड)",
            "act_en": "Under Maharashtra Regulation of Marriage Registration Act, 1998 (Form D)",
            "heading_mr": "विवाह नोंदणी प्रमाणपत्र (MARRIAGE CERTIFICATE)",
            "registrar_mr": "विवाह निबंधक तथा ग्रामसेवक",
            "registrar_en": "Marriage Registrar / Gram Sevak",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, अर्जदार श्री./श्रीमती <b>{applicant}</b> (वॉर्ड क्र. {ward}, मौजे {v_mr}, ता. {tal_mr}, जि. {dist_mr}) "
                f"यांच्या विवाहाची नोंद ग्रामपंचायतीच्या विवाह नोंदणी रजिस्टरमध्ये साक्षीदारांच्या व कागदपत्रांच्या पडताळणीनंतर अधिकृतरीत्या करण्यात आली आहे."
            ),
            "body_en": (
                f"This is to certify that the marriage of applicant <b>{applicant}</b> (Ward {ward}, Village {v_en}, Taluka {tal_en}, District {dist_en}) "
                f"has been duly verified with witness records and registered in the Grampanchayat Marriage Register."
            ),
        }

    if "namuna" in low or "8a" in low or "८ अ" in cert_type or "मालमत्ता" in cert_type:
        return {
            "act_mr": "महाराष्ट्र ग्रामपंचायत कर व फी नियम, १९६० अंतर्गत नमुना क्र. ८ अ (कर आकारणी नोंदवही उतारा)",
            "act_en": "Issued under Maharashtra Village Panchayat Taxes & Fees Rules, 1960 (Form 8A Assessment Extract)",
            "heading_mr": "नमुना क्र. ८ अ — मिळकत कर आकारणी उतारा",
            "registrar_mr": "ग्रामसेवक / ग्रामपंचायत अधिकारी",
            "registrar_en": "Gram Sevak / Panchayat Officer",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, मौजे <b>{v_mr}</b>, वॉर्ड क्र. {ward} येथील ग्रामपंचायत कर आकारणी नोंदवही (नमुना क्र. ८ अ) नुसार "
                f"श्री./श्रीमती <b>{applicant}</b> यांच्या नावे असलेल्या मिळकतीची अधिकृत कर आकारणी नोंद अद्ययावत असून सादर केलेल्या पावतीची पडताळणी पूर्ण झाली आहे."
            ),
            "body_en": (
                f"This certifies that the property assessment entry in Form 8A Register of Grampanchayat <b>{v_en}</b> (Ward {ward}) "
                f"in the name of <b>{applicant}</b> has been verified from official tax assessment records."
            ),
        }

    if "no dues" in low or "थकबाकी" in cert_type:
        return {
            "act_mr": "ग्रामपंचायत कर वसुली व आर्थिक अभिलेख तपासणी दाखला (आर्थिक वर्ष २०२६-२७)",
            "act_en": "Grampanchayat Property & Water Tax Clearance Certificate (FY 2026-27)",
            "heading_mr": "थकबाकी नसल्याचा दाखला (NO DUES CERTIFICATE)",
            "registrar_mr": "ग्रामसेवक व कर संकलक",
            "registrar_en": "Gram Sevak & Tax Collector",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, श्री./श्रीमती <b>{applicant}</b> (वॉर्ड क्र. {ward}, मौजे {v_mr}, ता. {tal_mr}, जि. {dist_mr}) "
                f"यांच्याकडे ग्रामपंचायतीची घरपट्टी, पाणीपट्टी व इतर कोणताही कर थकीत नसल्याची खात्री अभिलेखावरून करण्यात आली आहे. हा दाखला बँक कर्ज, वीज जोडणी व शासकीय कामांसाठी वैध आहे."
            ),
            "body_en": (
                f"This is to certify that <b>{applicant}</b> (Ward {ward}, Village {v_en}, Taluka {tal_en}, District {dist_en}) "
                f"has zero pending arrears towards House Tax, Water Tax, or Panchayat dues up to FY 2026-27."
            ),
        }

    if "noc" in low or "ना-हरकत" in cert_type:
        return {
            "act_mr": "महाराष्ट्र ग्रामपंचायत अधिनियम कलम ५२ / मासिक सभा ठराव अन्वये",
            "act_en": "Issued under Maharashtra Village Panchayat Act / Grampanchayat Resolution",
            "heading_mr": "ना-हरकत प्रमाणपत्र (NO OBJECTION CERTIFICATE)",
            "registrar_mr": "सरपंच व ग्रामसेवक",
            "registrar_en": "Sarpanch & Gram Sevak",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, अर्जदार श्री./श्रीमती <b>{applicant}</b> (वॉर्ड क्र. {ward}, मौजे {v_mr}, ता. {tal_mr}, जि. {dist_mr}) "
                f"यांना नळ जोडणी / वीज मीटर / बांधकाम परवानगी कामी जागेची व कागदपत्रांची पडताळणी करून ग्रामपंचायतीमार्फत अधिकृत <b>ना-हरकत प्रमाणपत्र</b> देण्यात येत आहे."
            ),
            "body_en": (
                f"Grampanchayat <b>{v_en}</b> hereby grants its No Objection Certificate to <b>{applicant}</b> (Ward {ward}) "
                f"subject to compliance with village public road, drainage, and tax norms."
            ),
        }

    if "living" in low or "हयातीचा" in cert_type:
        return {
            "act_mr": "पेन्शन, निराधार योजना व शासकीय लाभ पडताळणी दाखला (हयातीचा दाखला)",
            "act_en": "Official Existence / Life Verification Certificate for Pension & Welfare Schemes",
            "heading_mr": "हयातीचा दाखला (LIVING / LIFE CERTIFICATE)",
            "registrar_mr": "सरपंच व ग्रामसेवक",
            "registrar_en": "Sarpanch & Gram Sevak",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, श्री./श्रीमती <b>{applicant}</b> (संपर्क: {phone}), रा. वॉर्ड क्र. {ward}, मौजे <b>{v_mr}</b>, ता. {tal_mr}, जि. {dist_mr} "
                f"हे आज दिनांक <b>{issued_at[:10]}</b> रोजी प्रत्यक्ष / डिजिटल कागदपत्रांसह हयात असल्याची खात्री ग्रामपंचायत कार्यालयाने केली आहे. "
                f"सदर दाखला निवृत्तीवेतन, बँक केवायसी व शासकीय अनुदान योजनांसाठी वितरित करण्यात येत आहे."
            ),
            "body_en": (
                f"This is to certify that <b>{applicant}</b> (Phone: {phone}), resident of Ward {ward}, Village <b>{v_en}</b>, Taluka {tal_en}, District {dist_en}, "
                f"has been personally/digitally verified to be alive on <b>{issued_at[:10]}</b> for pension, banking, and welfare continuation purposes."
            ),
        }

    if "income" in low or "उत्पन्न" in cert_type:
        return {
            "act_mr": "तहसील कार्यालय / आपले सरकार पोर्टलसाठी ग्रामपंचायत स्थानिक चौकशी शिफारस दाखला",
            "act_en": "Grampanchayat Field Verification & Income Recommendation Certificate",
            "heading_mr": "उत्पन्न शिफारस प्रमाणपत्र (INCOME VERIFICATION)",
            "registrar_mr": "तलाठी / ग्रामसेवक शिफारस अधिकारी",
            "registrar_en": "Gram Sevak / Verification Officer",
            "body_mr": (
                f"प्रमाणित करण्यात येते की, श्री./श्रीमती <b>{applicant}</b> (वॉर्ड क्र. {ward}, मौजे {v_mr}, ता. {tal_mr}, जि. {dist_mr}) "
                f"हे स्थानिक रहिवासी असून सादर केलेल्या रेशन कार्ड व स्वयंघोषणा पत्राची ग्रामपंचायत स्तरावर पडताळणी पूर्ण झाली आहे. पुढील उत्पन्न दाखल्यासाठी शिफारस करण्यात येत आहे."
            ),
            "body_en": (
                f"This is to certify that <b>{applicant}</b> (Ward {ward}, Village {v_en}, Taluka {tal_en}, District {dist_en}) "
                f"has completed local field document verification for Tehsil / MahaOnline income certificate processing."
            ),
        }

    # Default: Residence / Rahivashi Dakhla
    return {
        "act_mr": "महाराष्ट्र लोकसेवा हक्क अधिनियमांतर्गत ग्रामपंचायत रहिवासी प्रमाणपत्र",
        "act_en": "Issued under Maharashtra Right to Public Services Act (Residence Certificate)",
        "heading_mr": "रहिवासी दाखला (RESIDENCE CERTIFICATE)",
        "registrar_mr": "सरपंच व ग्रामसेवक",
        "registrar_en": "Sarpanch & Gram Sevak",
        "body_mr": (
            f"प्रमाणित करण्यात येते की, श्री./श्रीमती <b>{applicant}</b> (संपर्क: {phone}), हे मौजे <b>{v_mr}</b>, वॉर्ड क्र. {ward}, "
            f"ता. {tal_mr}, जि. {dist_mr} येथील कायमस्वरूपी रहिवासी आहेत. त्यांनी सादर केलेल्या कागदपत्रांची ग्रामपंचायत अभिलेखावरून "
            f"पडताळणी करण्यात आली असून हा अधिकृत <b>रहिवासी दाखला</b> वितरित करण्यात येत आहे."
        ),
        "body_en": (
            f"This is to certify that <b>{applicant}</b> (Phone: {phone}) is a bonafide permanent resident of Ward {ward}, Village <b>{v_en}</b>, "
            f"Taluka {tal_en}, District {dist_en}. Supporting documents have been verified against official Panchayat records."
        ),
    }


class PDFReportService:
    """Generates clean bilingual PDFs (Briefs, Work QR Posters, Official Certificates & Signed Docs)."""

    def export_monthly_brief(
        self,
        village_name: str,
        brief: dict[str, Any],
        snapshot: dict[str, Any],
        output_path: Path | str | None = None,
    ) -> Path:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"GramSabha_Brief_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
        c = snapshot["complaints"]
        w = snapshot["works"]
        f = snapshot["finance"]
        highlights_html = "".join(f"<li>{_esc(item)}</li>" for item in brief.get("key_highlights") or [])
        overdue_html = "".join(f"<li>{_esc(item)}</li>" for item in brief.get("overdue_attention_items") or [])
        crest_uri = _crest_data_url(64)

        body = f"""
        <html><body style="font-family: 'Nirmala UI', 'Segoe UI', sans-serif; color:#0F172A; margin:0; padding:12px;">
          <table width="100%" cellspacing="0" cellpadding="6" style="border-bottom:2px solid #065F46; margin-bottom:12px;">
            <tr>
              <td width="72"><img src="{crest_uri}" width="60" height="60"/></td>
              <td>
                <div style="font-size:16pt; font-weight:700; color:#065F46;">माझी ग्रामपंचायत — {_esc(village_name)}</div>
                <div style="font-size:11pt; color:#475569;">Monthly Gram Sabha Executive Brief ({_esc(brief.get('period_label', 'Current Period'))})</div>
              </td>
            </tr>
          </table>
          <table width="100%" cellspacing="0" cellpadding="7" border="1" style="border-collapse:collapse; border-color:#CBD5E1; font-size:9.5pt;">
            <tr style="background-color:#065F46; color:#FFFFFF; font-weight:700;">
              <td width="22%">Metric</td><td width="18%">Value</td><td width="60%">Details</td>
            </tr>
            <tr><td>Complaints</td><td><b>{c['Total']}</b></td><td>Pending: {c['Pending']} | In Progress: {c['In Progress']} | Resolved: {c['Resolved']}</td></tr>
            <tr><td>Public Works</td><td><b>{w['Total']}</b></td><td>Ongoing: {w['Ongoing']} | Completed: {w['Completed']} | Delayed: {w['Delayed']}</td></tr>
            <tr><td>Funds Balance</td><td><b>Rs. {f['balance']:,.0f}</b></td><td>Received: Rs. {f['received']:,.0f} | Spent: Rs. {f['spent']:,.0f}</td></tr>
          </table>
          <h3 style="color:#065F46; margin-top:14px;">Executive Summary (English)</h3>
          <p style="font-size:10pt; line-height:1.5;">{_esc(brief.get('executive_summary_en', ''))}</p>
          <h3 style="color:#065F46;">कार्यकारी सारांश (मराठी)</h3>
          <p style="font-size:10.5pt; line-height:1.6;">{_esc(brief.get('executive_summary_mr', ''))}</p>
          {f'<h4 style="color:#0F172A;">Key Highlights</h4><ul>{highlights_html}</ul>' if highlights_html else ''}
          {f'<h4 style="color:#B91C1C;">Overdue / Attention Items</h4><ul>{overdue_html}</ul>' if overdue_html else ''}
        </body></html>
        """
        return _render_html_to_pdf(body, out)

    def export_work_qr_poster(
        self,
        village_name: str,
        work: dict[str, Any],
        qr_url: str,
        output_path: Path | str | None = None,
    ) -> Path:
        """Generate a printable Ward/Work Site Transparency QR Poster PDF using Qt HarfBuzz + qrcode."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        safe_code = str(work["work_code"]).replace("/", "-")
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"QR_Poster_{safe_code}.pdf")
        qr_uri = _qr_data_url(qr_url, box_size=10)
        crest_uri = _crest_data_url(68)

        body = f"""
        <html><body style="font-family: 'Nirmala UI', 'Segoe UI', sans-serif; color:#0F172A; margin:0; padding:0; text-align:center;">
          <div style="margin-bottom:6px;"><img src="{crest_uri}" width="64" height="64"/></div>
          <div style="font-size:18pt; font-weight:700; color:#065F46;">माझी ग्रामपंचायत — {_esc(village_name)}</div>
          <div style="font-size:12pt; font-weight:600; color:#334155; margin-bottom:14px;">सार्वजनिक विकास काम पारदर्शकता फलक (Public Work Transparency Board)</div>
          <div style="font-size:14pt; font-weight:700; color:#0F172A;">{_esc(work['work_code'])} • {_esc(work.get('title_mr') or work['title_en'])}</div>
          <div style="font-size:10.5pt; color:#475569; margin-bottom:14px;">{_esc(work['title_en'])} | Ward {_esc(work['ward'])} ({_esc(work['location_text'])})</div>
          <div style="margin:12px 0;"><img src="{qr_uri}" width="190" height="190"/></div>
          <div style="font-size:11pt; font-weight:700; color:#065F46;">कामाची सद्यस्थिती, खर्च आणि छायाचित्रे पाहण्यासाठी हा QR कोड स्कॅन करा.</div>
          <div style="font-size:9.5pt; color:#475569; margin-bottom:16px;">Scan to check live budget, progress %, contractor details &amp; verify work quality.</div>
          <table width="100%" cellspacing="0" cellpadding="8" border="1" style="border-collapse:collapse; border-color:#CBD5E1; font-size:10pt; text-align:left;">
            <tr><td width="32%" style="background:#ECFDF5; font-weight:700;">Estimated Cost / अंदाजित खर्च</td><td>Rs. {float(work['estimated_cost']):,.0f}</td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">Department / विभाग</td><td>{_esc(work['department'])}</td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">Contractor / कंत्राटदार</td><td>{_esc(work.get('contractor_name') or '-')}</td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">Start → Target End</td><td>{_esc(work['start_date'])} → {_esc(work['expected_end_date'])}</td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">Current Progress / प्रगती</td><td><b>{work['progress_percent']}% ({_esc(work['status'])})</b></td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">QR Portal Link</td><td>{_esc(qr_url)}</td></tr>
          </table>
        </body></html>
        """
        return _render_html_to_pdf(body, out, add_ornamental_border=True, fit_one_page=True)

    @staticmethod
    def _save_b64_temp_image(data_url: str, dest: Path) -> bool:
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
        portal_base_url: str = "http://localhost:5173",
    ) -> tuple[Path, str, str]:
        """Generate an official digitally signed bilingual Maharashtra Grampanchayat Dakhla PDF."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        app_no = str(cert_app["application_no"]).replace("/", "-")
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"Certificate_{app_no}.pdf")
        issued_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        sig_hash = hashlib.sha256(
            f"{app_no}|{cert_app['applicant_name']}|{cert_app['certificate_type']}|{signed_by}|{issued_at}".encode("utf-8")
        ).hexdigest()[:16].upper()

        base_url = portal_base_url.rstrip("/") or "http://localhost:5173"
        qr_uri = _qr_data_url(
            f"{base_url}/#verify={sig_hash}",
            box_size=7,
        )
        crest_uri = _crest_data_url(84)

        v_en = _esc(village.get("village_name_en", "Awasari Khurd"))
        v_mr = _esc(village.get("village_name_mr", "अवसरी खुर्द"))
        tal_en = _esc(village.get("taluka_en", "Ambegaon"))
        tal_mr = _esc(village.get("taluka_mr", "आंबेगाव"))
        dist_en = _esc(village.get("district_en", "Pune"))
        dist_mr = _esc(village.get("district_mr", "पुणे"))
        pin = _esc(village.get("pincode", "412405"))

        tmpl = _certificate_template_details(
            cert_type=str(cert_app["certificate_type"]),
            applicant=_esc(cert_app["applicant_name"]),
            phone=_esc(cert_app["applicant_phone"]),
            ward=_esc(cert_app.get("ward", 1)),
            v_mr=v_mr,
            v_en=v_en,
            tal_mr=tal_mr,
            tal_en=tal_en,
            dist_mr=dist_mr,
            dist_en=dist_en,
            issued_at=issued_at,
        )

        docs_list = cert_app.get("docs") or []
        uploaded = cert_app.get("uploaded_docs") or []
        verified_names = [u.get("name", "Doc") for u in uploaded if u.get("status") != "Rejected"] or docs_list or ["कागदपत्र पडताळणी पूर्ण"]
        verified_str = _esc(", ".join(str(x) for x in verified_names))
        remarks_str = _esc(cert_app.get("remarks") or "ग्रामपंचायत अभिलेखावरून पडताळणी पूर्ण")

        photo_cell_html = '<td width="76"></td>'
        for u in uploaded:
            du = str(u.get("data_url") or "")
            if du.startswith("data:image/") and u.get("status") != "Rejected":
                photo_cell_html = (
                    f'<td width="82" align="center" valign="middle" '
                    f'style="border:1px solid #CBD5E1; background-color:#FFFFFF; padding:3px;">'
                    f'<img src="{du}" width="66" height="72"/><br/>'
                    f'<span style="font-size:6.8pt; color:#475569;">Verified Proof</span></td>'
                )
                break

        sig_img_html = (
            f'<div style="margin-bottom:4px;"><img src="{signature_b64}" width="135" height="48"/></div>'
            if signature_b64.startswith("data:image/")
            else ""
        )

        html_body = f"""
        <html><body style="font-family: 'Nirmala UI', 'Segoe UI', sans-serif; color:#0F172A; margin:0; padding:0;">
          <!-- Official Masthead -->
          <table width="100%" cellspacing="0" cellpadding="4" style="border-bottom:2px solid #065F46; margin-bottom:10px;">
            <tr>
              <td width="76" valign="middle" align="center"><img src="{crest_uri}" width="68" height="68"/></td>
              <td align="center" valign="middle">
                <div style="font-size:9pt; color:#475569; font-weight:600;">महाराष्ट्र शासन • ग्रामविकास व पंचायत राज विभाग &nbsp;|&nbsp; Government of Maharashtra</div>
                <div style="font-size:16.5pt; font-weight:700; color:#065F46; margin-top:2px;">ग्रामपंचायत कार्यालय, {v_mr}</div>
                <div style="font-size:10pt; font-weight:700; color:#0F172A;">Grampanchayat {v_en}, Tal. {tal_mr} ({tal_en}), Dist. {dist_mr} ({dist_en}) — {pin}</div>
              </td>
              {photo_cell_html}
            </tr>
          </table>

          <!-- Certificate Title Banner (Qt-safe table cell) -->
          <table width="100%" cellspacing="0" cellpadding="8" style="background-color:#ECFDF5; border:1.5px solid #065F46; margin-bottom:10px;">
            <tr>
              <td align="center">
                <div style="font-size:13pt; font-weight:700; color:#065F46;">{_esc(tmpl['heading_mr'])}</div>
                <div style="font-size:8.5pt; color:#334155; margin-top:3px;">{_esc(tmpl['act_mr'])}<br/>{_esc(tmpl['act_en'])}</div>
              </td>
            </tr>
          </table>

          <!-- Clean Metadata Table (Zero Overlap) -->
          <table width="100%" cellspacing="0" cellpadding="6" border="1" style="border-collapse:collapse; border-color:#CBD5E1; font-size:9.3pt; margin-bottom:12px;">
            <tr>
              <td width="23%" style="background-color:#F0FDF4; font-weight:700;">दाखला क्र. / Cert. No.</td>
              <td width="28%"><b>{_esc(cert_app['application_no'])}</b></td>
              <td width="22%" style="background-color:#F0FDF4; font-weight:700;">दिनांक / Issue Date</td>
              <td width="27%">{_esc(issued_at)}</td>
            </tr>
            <tr>
              <td style="background-color:#F0FDF4; font-weight:700;">अर्जदार / Applicant</td>
              <td><b>{_esc(cert_app['applicant_name'])}</b></td>
              <td style="background-color:#F0FDF4; font-weight:700;">प्रभाग / Ward</td>
              <td>वॉर्ड क्र. {_esc(cert_app.get('ward', 1))} (Ward {_esc(cert_app.get('ward', 1))})</td>
            </tr>
            <tr>
              <td style="background-color:#F0FDF4; font-weight:700;">प्रकार / Cert. Type</td>
              <td colspan="3">{_esc(cert_app['certificate_type'])}</td>
            </tr>
          </table>

          <!-- Bilingual Certification Paragraphs (Qt-safe table cards) -->
          <table width="100%" cellspacing="0" cellpadding="9" style="background-color:#FFFFFF; border:1px solid #E2E8F0; margin-bottom:10px;">
            <tr>
              <td style="font-size:10.4pt; line-height:148%; text-align:justify; color:#0F172A;">
                {tmpl['body_mr']}
              </td>
            </tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="9" style="background-color:#FFFBEB; border-left:4px solid #D97706; border-top:1px solid #FDE68A; border-right:1px solid #FDE68A; border-bottom:1px solid #FDE68A; margin-bottom:12px;">
            <tr>
              <td style="font-size:9.6pt; line-height:145%; text-align:justify; color:#1E293B;">
                {tmpl['body_en']}
              </td>
            </tr>
          </table>

          <!-- Supporting Verification Details -->
          <table width="100%" cellspacing="0" cellpadding="6" border="1" style="border-collapse:collapse; border-color:#E2E8F0; font-size:8.7pt; color:#334155; margin-bottom:14px;">
            <tr><td width="28%" style="background-color:#F8FAFC; font-weight:700;">पडताळलेले कागदपत्र / Docs</td><td>{verified_str}</td></tr>
            <tr><td style="background-color:#F8FAFC; font-weight:700;">कार्यालयीन शेरा / Remarks</td><td>{remarks_str}</td></tr>
          </table>

          <!-- Digital Signature & QR Seal Block -->
          <table width="100%" cellspacing="0" cellpadding="9" style="border:1.5px solid #065F46; background-color:#F8FAFC;">
            <tr>
              <td width="106" align="center" valign="middle">
                <img src="{qr_uri}" width="88" height="88"/>
                <div style="font-size:7pt; color:#475569; margin-top:2px;">Scan to Verify</div>
              </td>
              <td valign="middle" style="padding-left:10px;">
                {sig_img_html}
                <div style="font-size:9.3pt; font-weight:700; color:#065F46;">✓ DIGITALLY SIGNED &amp; AUTHENTICATED</div>
                <div style="font-size:9.3pt; color:#0F172A; margin-top:2px;">
                  <b>{_esc(signed_by)}</b> — {_esc(signer_role)}
                </div>
                <div style="font-size:8.3pt; color:#475569; margin-top:1px;">
                  {_esc(tmpl['registrar_mr'])} ({_esc(tmpl['registrar_en'])})<br/>
                  ग्रामपंचायत {v_mr}, ता. {tal_mr}, जि. {dist_mr}
                </div>
                <div style="font-size:7.8pt; color:#1E293B; margin-top:4px; font-family:Consolas, monospace;">
                  Timestamp: {_esc(issued_at)} &nbsp;|&nbsp; E-Sign SHA-256 ID: <b>{_esc(sig_hash)}</b>
                </div>
              </td>
            </tr>
          </table>
        </body></html>
        """
        _render_html_to_pdf(html_body, out, add_ornamental_border=True, fit_one_page=True)
        pdf_b64 = "data:application/pdf;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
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
        """Generate an official bilingual Attestation Summary Sheet PDF via Qt HarfBuzz."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        req_no = str(doc_req["request_no"]).replace("/", "-")
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"Signed_{req_no}.pdf")
        signed_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        sig_hash = hashlib.sha256(
            f"{req_no}|{doc_req['citizen_name']}|{doc_req['document_title']}|{signed_by}|{signed_at}".encode("utf-8")
        ).hexdigest()[:16].upper()

        qr_uri = _qr_data_url(f"MaziGP-ESign|{req_no}|{signer_role}|{signed_by}|{sig_hash}", box_size=7)
        crest_uri = _crest_data_url(70)
        v_en = _esc(village.get("village_name_en", "Awasari Khurd"))
        v_mr = _esc(village.get("village_name_mr", "अवसरी खुर्द"))

        orig_url = str(doc_req.get("original_doc_data_url") or "")
        att_html = ""
        if orig_url.startswith("data:image/"):
            att_html = (
                f'<div style="margin:10px 0; text-align:center;">'
                f'<div style="font-size:9pt; font-weight:700; color:#334155; margin-bottom:4px;">Submitted Document ({_esc(doc_req.get("original_doc_name") or "Image")}):</div>'
                f'<img src="{orig_url}" width="360"/></div>'
            )
        elif doc_req.get("original_doc_name"):
            att_html = f'<p style="font-size:9.5pt;"><b>Original File:</b> {_esc(doc_req["original_doc_name"])} (Authenticated)</p>'

        sig_img_html = (
            f'<div><img src="{signature_b64}" width="130" height="46"/></div>'
            if signature_b64.startswith("data:image/")
            else ""
        )

        body = f"""
        <html><body style="font-family: 'Nirmala UI', 'Segoe UI', sans-serif; color:#0F172A; margin:0; padding:0;">
          <table width="100%" cellspacing="0" cellpadding="4" style="border-bottom:2px solid #065F46; margin-bottom:10px;">
            <tr>
              <td width="76"><img src="{crest_uri}" width="64" height="64"/></td>
              <td align="center">
                <div style="font-size:15pt; font-weight:700; color:#065F46;">ग्रामपंचायत {v_mr} — डिजिटल ई-स्वाक्षरी प्रमाणपत्र</div>
                <div style="font-size:10pt; color:#475569;">Grampanchayat {v_en} • Official Digital Attestation &amp; Signature</div>
              </td>
              <td width="76"></td>
            </tr>
          </table>
          <table width="100%" cellspacing="0" cellpadding="6" border="1" style="border-collapse:collapse; border-color:#CBD5E1; font-size:9.5pt; margin-bottom:10px;">
            <tr><td width="22%" style="background:#ECFDF5; font-weight:700;">संदर्भ क्र. / Ref No</td><td width="28%">{_esc(req_no)}</td><td width="22%" style="background:#ECFDF5; font-weight:700;">दिनांक / Signed</td><td width="28%">{_esc(signed_at)}</td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">नागरिक / Citizen</td><td>{_esc(doc_req['citizen_name'])}</td><td style="background:#ECFDF5; font-weight:700;">प्रभाग / संपर्क</td><td>Ward {_esc(doc_req.get('ward', 1))} • {_esc(doc_req['citizen_phone'])}</td></tr>
            <tr><td style="background:#ECFDF5; font-weight:700;">दस्तऐवज / Document</td><td>{_esc(doc_req['document_title'])}</td><td style="background:#ECFDF5; font-weight:700;">अधिकारी / Authority</td><td>{_esc(doc_req.get('signatory_role', signer_role))}</td></tr>
          </table>
          {f'<p style="font-size:9.5pt;"><b>Citizen Notes:</b> {_esc(doc_req.get("citizen_notes"))}</p>' if doc_req.get("citizen_notes") else ''}
          {f'<p style="font-size:9.5pt;"><b>Official Remarks:</b> {_esc(official_remarks)}</p>' if official_remarks else ''}
          {att_html}
          <table width="100%" cellspacing="0" cellpadding="10" style="border:1.5px solid #065F46; background:#F8FAFC; margin-top:12px;">
            <tr>
              <td width="104" align="center"><img src="{qr_uri}" width="88" height="88"/></td>
              <td valign="middle" style="padding-left:10px;">
                {sig_img_html}
                <div style="font-size:9.5pt; font-weight:700; color:#065F46;">✓ DIGITALLY ATTESTED &amp; SIGNED</div>
                <div style="font-size:9.5pt;">Signed By: <b>{_esc(signed_by)}</b> ({_esc(signer_role)})</div>
                <div style="font-size:8.5pt; color:#475569;">Timestamp: {_esc(signed_at)} | Verification Hash: <b>{_esc(sig_hash)}</b></div>
              </td>
            </tr>
          </table>
        </body></html>
        """
        _render_html_to_pdf(body, out, add_ornamental_border=True)
        pdf_b64 = "data:application/pdf;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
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
            if im.width > 1200 or im.height > 1600:
                im.thumbnail((1200, 1600), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="PNG", optimize=True, compress_level=9)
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

    def export_master_register_pdf(
        self,
        village: dict[str, Any],
        section_title: str,
        headers: list[str],
        rows: list[list[str]],
        subtitle: str = "",
        output_path: Path | str | None = None,
    ) -> Path:
        """Export any categorized Grampanchayat register as an official bilingual paginated PDF."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in section_title)[:40].strip("_") or "Register"
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"Register_{safe_name}_{stamp}.pdf")

        crest_uri = _crest_data_url(58)
        v_en = _esc(village.get("village_name_en", "Awasari Khurd"))
        v_mr = _esc(village.get("village_name_mr", "अवसरी खुर्द"))
        tal_en = _esc(village.get("taluka_en", "Ambegaon"))
        dist_en = _esc(village.get("district_en", "Pune"))
        generated_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")

        th_cells = "".join(
            f'<th style="background-color:#065F46; color:#FFFFFF; padding:5px 6px; text-align:left; font-size:8.2pt;">{_esc(h)}</th>'
            for h in headers
        )
        tr_rows: list[str] = []
        for idx, r in enumerate(rows[:450]):
            bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
            tds = "".join(
                f'<td style="padding:4px 6px; font-size:8pt; color:#0F172A; vertical-align:top;">{_esc(val)[:260]}</td>'
                for val in r
            )
            tr_rows.append(f'<tr style="background-color:{bg};">{tds}</tr>')

        if not tr_rows:
            tr_rows.append(
                f'<tr><td colspan="{max(1, len(headers))}" align="center" style="padding:12px; color:#64748B;">No records found in this register.</td></tr>'
            )

        body = f"""
        <html><body style="font-family: 'Nirmala UI', 'Segoe UI', sans-serif; color:#0F172A; margin:0; padding:0;">
          <table width="100%" cellspacing="0" cellpadding="4" style="border-bottom:2px solid #065F46; margin-bottom:8px;">
            <tr>
              <td width="64" align="center" valign="middle"><img src="{crest_uri}" width="54" height="54"/></td>
              <td valign="middle">
                <div style="font-size:14pt; font-weight:700; color:#065F46;">ग्रामपंचायत कार्यालय, {v_mr} ({v_en}) — अधिकृत नोंदवही</div>
                <div style="font-size:9pt; color:#475569;">Taluka {tal_en}, District {dist_en} &nbsp;|&nbsp; Generated: {_esc(generated_at)} &nbsp;|&nbsp; Total Entries: <b>{len(rows)}</b></div>
              </td>
            </tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="6" style="background-color:#ECFDF5; border:1px solid #065F46; margin-bottom:10px;">
            <tr>
              <td>
                <div style="font-size:11.5pt; font-weight:700; color:#065F46;">{_esc(section_title)}</div>
                {f'<div style="font-size:8.5pt; color:#334155;">{_esc(subtitle)}</div>' if subtitle else ''}
              </td>
            </tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="4" border="1" style="border-collapse:collapse; border-color:#CBD5E1;">
            <thead><tr>{th_cells}</tr></thead>
            <tbody>{"".join(tr_rows)}</tbody>
          </table>
        </body></html>
        """
        return _render_html_to_pdf(body, out, add_ornamental_border=True, fit_one_page=False)

    def generate_tax_receipt_pdf(
        self,
        village: dict[str, Any],
        tax_row: dict[str, Any],
        issued_by: str = "Gram Sevak",
        portal_base_url: str = "http://localhost:5173",
        output_path: Path | str | None = None,
    ) -> tuple[Path, str, str]:
        """Generate an official bilingual House & Water Tax Receipt PDF (नमुना ९/१० पावती)."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        rcpt_no = str(tax_row.get("receipt_no") or tax_row["property_no"]).replace("/", "-")
        out = Path(output_path) if output_path else (EXPORTS_DIR / f"TaxReceipt_{rcpt_no}.pdf")
        issued_at = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        base_url = portal_base_url.rstrip("/") or "http://localhost:5173"
        qr_uri = _qr_data_url(f"{base_url}/#verify={rcpt_no}", box_size=7)
        crest_uri = _crest_data_url(72)

        v_en = _esc(village.get("village_name_en", "Awasari Khurd"))
        v_mr = _esc(village.get("village_name_mr", "अवसरी खुर्द"))
        tal_mr = _esc(village.get("taluka_mr", "आंबेगाव"))
        dist_mr = _esc(village.get("district_mr", "पुणे"))

        h_tax = float(tax_row.get("house_tax") or 0)
        w_tax = float(tax_row.get("water_tax") or 0)
        paid = float(tax_row.get("paid_amount") or (h_tax + w_tax))

        body = f"""
        <html><body style="font-family: 'Nirmala UI', 'Segoe UI', sans-serif; color:#0F172A; margin:0; padding:0;">
          <table width="100%" cellspacing="0" cellpadding="4" style="border-bottom:2px solid #065F46; margin-bottom:10px;">
            <tr>
              <td width="76" align="center"><img src="{crest_uri}" width="64" height="64"/></td>
              <td align="center">
                <div style="font-size:9pt; color:#475569; font-weight:600;">महाराष्ट्र ग्रामपंचायत कर व फी नियम, १९६० • नमुना क्र. ९/१०</div>
                <div style="font-size:16pt; font-weight:700; color:#065F46;">ग्रामपंचायत कार्यालय, {v_mr} ({v_en})</div>
                <div style="font-size:10pt; color:#334155;">ता. {tal_mr}, जि. {dist_mr}</div>
              </td>
              <td width="76"></td>
            </tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="8" style="background:#ECFDF5; border:1.5px solid #065F46; margin-bottom:12px;">
            <tr><td align="center">
              <div style="font-size:13pt; font-weight:700; color:#065F46;">घरपट्टी व पाणीपट्टी कर भरणा पावती (TAX PAYMENT RECEIPT)</div>
              <div style="font-size:8.8pt; color:#334155;">आर्थिक वर्ष / FY {_esc(tax_row.get('financial_year', '2026-27'))}</div>
            </td></tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="7" border="1" style="border-collapse:collapse; border-color:#CBD5E1; font-size:9.5pt; margin-bottom:12px;">
            <tr>
              <td width="24%" style="background:#F0FDF4; font-weight:700;">पावती क्र. / Receipt No</td><td width="26%"><b>{_esc(rcpt_no)}</b></td>
              <td width="22%" style="background:#F0FDF4; font-weight:700;">दिनांक / Date</td><td width="28%">{_esc(issued_at)}</td>
            </tr>
            <tr>
              <td style="background:#F0FDF4; font-weight:700;">मालमत्ता क्र. / House No</td><td><b>{_esc(tax_row['property_no'])}</b></td>
              <td style="background:#F0FDF4; font-weight:700;">प्रभाग / Ward</td><td>वॉर्ड क्र. {_esc(tax_row.get('ward', 1))}</td>
            </tr>
            <tr>
              <td style="background:#F0FDF4; font-weight:700;">खातेदार / Owner Name</td><td colspan="3"><b>{_esc(tax_row['owner_name'])}</b> ({_esc(tax_row.get('owner_phone') or '-')})</td>
            </tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="7" border="1" style="border-collapse:collapse; border-color:#CBD5E1; font-size:9.5pt; margin-bottom:14px;">
            <tr style="background:#065F46; color:#FFFFFF; font-weight:700;">
              <td>कराचा तपशील / Tax Head</td><td align="right" width="32%">रक्कम / Amount (INR)</td>
            </tr>
            <tr><td>घरपट्टी (House / Property Tax)</td><td align="right">Rs. {h_tax:,.2f}</td></tr>
            <tr><td>पाणीपट्टी (Drinking Water Tax)</td><td align="right">Rs. {w_tax:,.2f}</td></tr>
            <tr style="background:#FEF3C7; font-weight:700;">
              <td>एकूण जमा रक्कम (Total Paid via UPI Ref: {_esc(tax_row.get('utr_ref') or 'Cash')})</td>
              <td align="right">Rs. {paid:,.2f}</td>
            </tr>
          </table>

          <table width="100%" cellspacing="0" cellpadding="9" style="border:1.5px solid #065F46; background:#F8FAFC;">
            <tr>
              <td width="102" align="center"><img src="{qr_uri}" width="86" height="86"/><div style="font-size:7pt;color:#475569;">Scan to Verify</div></td>
              <td valign="middle" style="padding-left:10px;">
                <div style="font-size:9.5pt; font-weight:700; color:#065F46;">✓ PAID &amp; DIGITALLY VERIFIED</div>
                <div style="font-size:9pt; margin-top:2px;">Verified By: <b>{_esc(issued_by)}</b> — Gram Sevak / Tax Clerk</div>
                <div style="font-size:8pt; color:#475569; margin-top:3px;">Receipt Token: <b>{_esc(rcpt_no)}</b> | Timestamp: {_esc(issued_at)}</div>
              </td>
            </tr>
          </table>
        </body></html>
        """
        _render_html_to_pdf(body, out, add_ornamental_border=True, fit_one_page=True)
        pdf_b64 = "data:application/pdf;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
        return out, pdf_b64, rcpt_no
