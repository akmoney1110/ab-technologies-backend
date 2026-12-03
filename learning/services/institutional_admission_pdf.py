
"""
FIRST TECH ACADEMY
Official Institutional Admission Letter

Premium A4 academic document renderer.

This module is responsible for presentation only.
Document authorization, eligibility, numbering and
verification remain controlled by institutional_official_pdf.
"""

from io import BytesIO
from datetime import datetime
from html import escape

from PIL import Image

from django.conf import settings
from django.core.exceptions import ValidationError

from reportlab.pdfgen import canvas
from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph

from .institutional_branding import qr_drawing
from .institutional_private_assets import private_assets


# ============================================================
# OFFICIAL INSTITUTIONAL BRAND IDENTITY
# ============================================================

NAVY = HexColor("#10254C")
DEEP_NAVY = HexColor("#091831")
GOLD = HexColor("#C4A265")
DARK_GOLD = HexColor("#94743F")

TEXT = HexColor("#344054")
MUTED = HexColor("#667085")

LINE = HexColor("#D9DEE7")
SOFT_GOLD = HexColor("#F8F3E9")
WHITE = HexColor("#FFFFFF")


# ============================================================
# DOCUMENT UTILITIES
# ============================================================

def _clean(value):

    value = str(value or "").strip()

    if any(ord(ch) < 32 or ord(ch) > 255 for ch in value):
        raise ValidationError(
            "Unsupported document characters. "
            "Unicode font integration is required."
        )

    return value


def _format_date(value):

    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            raise ValidationError("Invalid admission date.")

    return value.strftime("%d %B %Y")


def _learning_mode(value):

    return {
        "SELF_PACED": "Self-Paced Learning",
        "LIVE_TEACHER": "Live Teacher Learning",
    }.get(value, str(value).replace("_", " ").title())


def _image(source, max_size=(1200, 1200), opacity=1.0):
    """
    Support existing ReportLab ImageReader objects,
    Pillow images and institutional asset file paths.
    """

    if isinstance(source, ImageReader):

        original = getattr(source, "_image", None)

        if isinstance(original, Image.Image):
            image = original.convert("RGBA")
        else:
            return source

    elif isinstance(source, Image.Image):

        image = source.convert("RGBA")

    else:

        with Image.open(source) as original:
            image = original.convert("RGBA")

    image.thumbnail(
        max_size,
        Image.Resampling.LANCZOS,
    )

    if opacity < 1.0:
        alpha = image.getchannel("A")
        alpha = alpha.point(
            lambda value: int(value * opacity)
        )
        image.putalpha(alpha)

    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    buffer.seek(0)

    return ImageReader(buffer)


def _paragraph(
    c,
    value,
    x,
    top,
    width,
    *,
    size=10.5,
    leading=15,
    font="Helvetica",
    color=TEXT,
):

    style = ParagraphStyle(
        name="InstitutionalParagraph",
        fontName=font,
        fontSize=size,
        leading=leading,
        textColor=color,
        spaceAfter=0,
        spaceBefore=0,
        allowWidows=0,
        allowOrphans=0,
    )

    paragraph = Paragraph(value, style)

    _, height = paragraph.wrap(width, 1000)

    paragraph.drawOn(
        c,
        x,
        top - height,
    )

    return top - height


# ============================================================
# PREMIUM ADMISSION LETTER
# ============================================================

def render_admission_pdf(doc, assets, payload):

    if doc.kind != "ADM":
        raise ValidationError(
            "Admission confirmation document required."
        )

    snapshot = doc.snapshot

    name = _clean(snapshot["applicant_name"])
    programme = _clean(snapshot["programme"])
    student_number = _clean(snapshot["student_number"])
    document_number = _clean(doc.number)

    mode = _clean(
        _learning_mode(snapshot["learning_mode"])
    )

    issued = _format_date(doc.issued_at)
    enrolled = _format_date(snapshot["enrolled_at"])

    # Validate private branding before rendering.
    private_assets(snapshot["division"])

    logo = _image(
        assets["logo"],
        max_size=(650, 500),
    )

    crest = _image(
        settings.ACADEMY_DOCUMENT_CREST_PATH,
        max_size=(1000, 1100),
        opacity=0.095,
    )

    signature = _image(
        assets["signature"],
        max_size=(700, 350),
    )

    buffer = BytesIO()

    c = canvas.Canvas(
        buffer,
        pagesize=A4,
        pageCompression=1,
    )

    width, height = A4

    c.setTitle(
        f"Letter of Admission - {document_number}"
    )

    c.setAuthor("First Tech Academy")
    c.setSubject("Official Academic Admission Confirmation")
    c.setCreator("First Tech Academy Institutional Documents")

    left = 57
    right = width - 57
    content_width = right - left

    # ========================================================
    # PAGE BACKGROUND
    # ========================================================

    c.setFillColor(WHITE)
    c.rect(
        0, 0, width, height,
        fill=1,
        stroke=0,
    )

    # Outer institutional border.
    c.setStrokeColor(NAVY)
    c.setLineWidth(1.15)

    c.rect(
        22,
        22,
        width - 44,
        height - 44,
        fill=0,
        stroke=1,
    )

    # Fine inner gold border.
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.5)

    c.rect(
        28,
        28,
        width - 56,
        height - 56,
        fill=0,
        stroke=1,
    )

    # Gold corner detailing.
    c.setStrokeColor(GOLD)
    c.setLineWidth(2.3)

    for x, y, dx, dy in [
        (28, 28, 1, 1),
        (width - 28, 28, -1, 1),
        (28, height - 28, 1, -1),
        (width - 28, height - 28, -1, -1),
    ]:
        c.line(x, y, x + 23 * dx, y)
        c.line(x, y, x, y + 23 * dy)

    # ========================================================
    # LARGE ACADEMIC CREST WATERMARK
    # ========================================================

    c.drawImage(
        crest,
        (width - 350) / 2,
        (height - 390) / 2 - 18,
        width=350,
        height=390,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )

    # ========================================================
    # INSTITUTIONAL LETTERHEAD
    # ========================================================

    c.drawImage(
        logo,
        (width - 125) / 2,
        height - 121,
        width=125,
        height=76,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )

    c.setFillColor(NAVY)
    c.setFont("Times-Bold", 25)

    c.drawCentredString(
        width / 2,
        height - 143,
        "FIRST TECH ACADEMY",
    )

    c.setFillColor(DARK_GOLD)
    c.setFont("Helvetica-Bold", 9)

    c.drawCentredString(
        width / 2,
        height - 162,
        "O F F I C E   O F   A D M I S S I O N S",
    )

    c.setStrokeColor(GOLD)
    c.setLineWidth(1.1)

    c.line(
        left,
        height - 178,
        right,
        height - 178,
    )

    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)

    c.line(
        left,
        height - 182,
        right,
        height - 182,
    )

    # ========================================================
    # DOCUMENT METADATA
    # ========================================================

    c.setFillColor(MUTED)
    c.setFont("Helvetica-Bold", 7.5)

    c.drawString(
        left,
        height - 202,
        "DOCUMENT REFERENCE",
    )

    c.drawRightString(
        right,
        height - 202,
        "DATE OF ISSUE",
    )

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 10)

    c.drawString(
        left,
        height - 217,
        document_number,
    )

    c.drawRightString(
        right,
        height - 217,
        issued,
    )

    # ========================================================
    # OFFICIAL DOCUMENT TITLE
    # ========================================================

    c.setFillColor(NAVY)
    c.setFont("Times-Bold", 25)

    c.drawCentredString(
        width / 2,
        height - 254,
        "LETTER OF ADMISSION",
    )

    c.setFillColor(DARK_GOLD)
    c.setFont("Helvetica", 9)

    c.drawCentredString(
        width / 2,
        height - 270,
        "OFFICIAL CONFIRMATION OF ENROLLMENT",
    )

    c.setStrokeColor(GOLD)
    c.setLineWidth(1.5)

    c.line(
        width / 2 - 29,
        height - 282,
        width / 2 + 29,
        height - 282,
    )

    # ========================================================
    # PERSONALIZED FORMAL LETTER
    # ========================================================

    y = height - 304

    y = _paragraph(
        c,
        f"Dear <b>{escape(name)}</b>,",
        left,
        y,
        content_width,
        size=11,
        leading=15,
        color=NAVY,
    )

    y -= 10

    y = _paragraph(
        c,
        (
            "On behalf of the Office of the Director, "
            "we are pleased to formally confirm your admission "
            "to <b>First Tech Academy</b> for the academic "
            f"programme of <b>{escape(programme)}</b>. "
            "Your enrollment has been successfully completed, "
            "and you are eligible to commence your studies."
        ),
        left,
        y,
        content_width,
    )

    y -= 14

    # ========================================================
    # STRUCTURED ACADEMIC RECORD
    # ========================================================

    rows = [
        ("Student name", name),
        ("Student number", student_number),
        ("Academic programme", programme),
        ("Learning mode", mode),
        ("Enrollment date", enrolled),
        ("Admission status", "Confirmed"),
    ]

    label_width = 135
    value_width = content_width - label_width - 24

    row_layout = []

    for label, value in rows:

        style = ParagraphStyle(
            name="AcademicRecordValue",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=NAVY,
        )

        paragraph = Paragraph(
            escape(value),
            style,
        )

        _, text_height = paragraph.wrap(
            value_width,
            1000,
        )

        row_height = max(
            24,
            text_height + 10,
        )

        row_layout.append(
            (label, paragraph, row_height, text_height)
        )

    table_height = 27 + sum(
        row[2] for row in row_layout
    )

    table_bottom = y - table_height

    if table_bottom < 275:
        raise ValidationError(
            "Admission details exceed the one-page layout."
        )

    # Table outline.
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.65)

    c.rect(
        left,
        table_bottom,
        content_width,
        table_height,
        fill=0,
        stroke=1,
    )

    # Table header.
    c.setFillColor(SOFT_GOLD)

    c.rect(
        left,
        y - 27,
        content_width,
        27,
        fill=1,
        stroke=0,
    )

    c.setFillColor(DARK_GOLD)
    c.setFont("Helvetica-Bold", 9)

    c.drawString(
        left + 12,
        y - 17,
        "OFFICIAL ACADEMIC RECORD",
    )

    row_y = y - 27

    for label, paragraph, row_height, text_height in row_layout:

        c.setStrokeColor(LINE)
        c.setLineWidth(0.45)

        c.line(
            left,
            row_y,
            right,
            row_y,
        )

        c.setFillColor(MUTED)
        c.setFont("Helvetica", 9.5)

        c.drawString(
            left + 12,
            row_y - 16,
            label,
        )

        paragraph.drawOn(
            c,
            left + label_width,
            row_y - 5 - text_height,
        )

        row_y -= row_height

    y = table_bottom - 15

    # ========================================================
    # ACADEMIC EXPECTATIONS
    # ========================================================

    y = _paragraph(
        c,
        (
            "We encourage you to approach your studies with "
            "dedication, curiosity and a commitment to excellence. "
            "We look forward to supporting your academic growth "
            "and the development of your practical technology skills."
        ),
        left,
        y,
        content_width,
        size=10,
        leading=14,
    )

    y -= 8

    y = _paragraph(
        c,
        (
            "Your admission remains subject to the applicable "
            "academic and financial policies of the Academy. "
            "This letter is not a payment receipt."
        ),
        left,
        y,
        content_width,
        size=9,
        leading=12,
        color=MUTED,
    )

    y -= 10

    y = _paragraph(
        c,
        "<b>Congratulations, and welcome to First Tech Academy.</b>",
        left,
        y,
        content_width,
        size=10,
        leading=14,
        color=NAVY,
    )

    # Never permit content to overlap signature or QR.
    if y < 164:
        raise ValidationError(
            "Admission letter exceeds the one-page layout."
        )

    # ========================================================
    # DIRECTOR AUTHORIZATION
    # ========================================================

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9)

    c.drawString(
        left,
        151,
        "Yours faithfully,",
    )

    c.drawImage(
        signature,
        left,
        105,
        width=132,
        height=43,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )

    c.setStrokeColor(GOLD)
    c.setLineWidth(0.7)

    c.line(
        left,
        103,
        left + 145,
        103,
    )

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 12)

    c.drawString(
        left,
        89,
        "Director",
    )

    c.setFillColor(DARK_GOLD)
    c.setFont("Helvetica", 9)

    c.drawString(
        left,
        76,
        "First Tech Academy",
    )

    # ========================================================
    # OFFICIAL DOCUMENT VERIFICATION
    # ========================================================

    qr_size = 77
    qr_x = right - qr_size

    c.setFillColor(WHITE)

    c.rect(
        qr_x - 4,
        82,
        qr_size + 8,
        qr_size + 8,
        fill=1,
        stroke=0,
    )

    renderPDF.draw(
        qr_drawing(payload, qr_size),
        c,
        qr_x,
        86,
    )

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 7)

    c.drawCentredString(
        qr_x + qr_size / 2,
        75,
        "SCAN TO VERIFY",
    )

    # ========================================================
    # INSTITUTIONAL FOOTER
    # ========================================================

    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)

    c.line(
        left,
        65,
        right,
        65,
    )

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 7.5)

    c.drawCentredString(
        width / 2,
        52,
        "FIRST TECH ACADEMY  |  OFFICIAL ACADEMIC DOCUMENT",
    )

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7)

    c.drawCentredString(
        width / 2,
        40,
        "Document authenticity is subject to institutional verification.",
    )

    c.showPage()
    c.save()

    return buffer.getvalue()
