from io import BytesIO
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    KeepTogether,
)
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white

from .institutional_branding import qr_drawing


NAVY = HexColor("#142B49")
GOLD = HexColor("#B49A59")
MUTED = HexColor("#64748B")
LINE = HexColor("#DCE2E9")


def render_receipt_pdf(doc, assets, payload):

    s = doc.snapshot
    buffer = BytesIO()

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=45,
        rightMargin=45,
        topMargin=40,
        bottomMargin=45,
        title=f"Official Payment Receipt - {doc.number}",
        author="First Tech Academy",
    )

    width = pdf.width

    body = ParagraphStyle(
        "ReceiptBody",
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=NAVY,
    )

    muted = ParagraphStyle(
        "ReceiptMuted",
        parent=body,
        fontSize=9,
        textColor=MUTED,
    )

    heading = ParagraphStyle(
        "ReceiptHeading",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=23,
        leading=29,
    )

    section = ParagraphStyle(
        "ReceiptSection",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=16,
    )

    amount_style = ParagraphStyle(
        "ReceiptAmount",
        parent=heading,
        fontSize=27,
        leading=34,
        textColor=white,
    )

    white_style = ParagraphStyle(
        "ReceiptWhite",
        parent=body,
        textColor=white,
    )

    def p(value, style=body):
        return Paragraph(
            escape(str(value)),
            style,
        )

    def money(value):
        return (
            f"{s['currency']} "
            f"{Decimal(str(value)):,.2f}"
        )

    def image(path, max_width, max_height):

        result = Image(path)

        ratio = min(
            max_width / result.imageWidth,
            max_height / result.imageHeight,
        )

        result.drawWidth = result.imageWidth * ratio
        result.drawHeight = result.imageHeight * ratio

        return result

    logo = image(assets["logo"], 85, 55)

    header = Table(
        [[
            logo,
            [
                p("FIRST TECH ACADEMY", section),
                p("FINANCE & STUDENT ACCOUNTS", muted),
            ],
        ]],
        colWidths=[100, width - 100],
    )

    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LINEBELOW", (0, 0), (-1, -1), 1.5, GOLD),
    ]))

    installment = (
        "Full tuition payment"
        if s["payment_plan"] == "FULL"
        else (
            "Initial tuition installment - 70%"
            if s["installment"] == 1
            else "Final tuition installment - 30%"
        )
    )

    amount_box = Table(
        [[[
            p("VERIFIED PAYMENT RECEIVED", white_style),
            Spacer(1, 5),
            p(money(s["amount"]), amount_style),
            p(installment, white_style),
        ]]],
        colWidths=[width],
    )

    amount_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))

    def details(rows):

        table = Table(
            [[p(k, muted), p(v)] for k, v in rows],
            colWidths=[145, width - 145],
        )

        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ]))

        return table

    rows = [
        ("Student name", s["applicant_name"]),
        ("Student number", s.get("student_number") or "Not yet assigned"),
        ("Academic programme", s["programme"]),
        ("Learning mode", s["learning_mode"].replace("_", " ").title()),
        ("Payment provider", s["provider"].title()),
        ("Payment reference", s["payment_reference"]),
        ("Provider reference", s["provider_reference"]),
        ("Verified at", s["verified_at"]),
    ]

    account = details([
        ("Total tuition", money(s["total_tuition"])),
        ("Total received", money(s["total_paid"])),
        ("Outstanding balance", money(s["outstanding_balance"])),
        (
            "Financial clearance",
            "Cleared" if s["financially_cleared"] else "Outstanding",
        ),
    ])

    signature = image(
        assets["signature"],
        125,
        45,
    )

    authorization = Table(
        [[
            [
                signature,
                p("Director", section),
                p("Authorized institutional signatory", muted),
            ],
            [
                qr_drawing(payload, 85),
                p("Scan to verify authenticity", muted),
            ],
        ]],
        colWidths=[width - 150, 150],
    )

    authorization.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
    ]))

    story = [
        header,
        Spacer(1, 16),
        p("Official Payment Receipt", heading),
        p(doc.number, section),
        p(f"Issued: {doc.issued_at.date().isoformat()}", muted),
        Spacer(1, 12),
        amount_box,
        Spacer(1, 12),
        details(rows),
        Spacer(1, 12),
        p("TUITION ACCOUNT SUMMARY", section),
        account,
        Spacer(1, 15),
        KeepTogether([
            authorization,
            Spacer(1, 10),
            p(s["notice"], muted),
            p(
                "Financial information reflects the account "
                "at the time of receipt issuance.",
                muted,
            ),
        ]),
    ]

    def frame(canvas, document):

        w, h = A4

        canvas.setFillColor(GOLD)
        canvas.rect(0, h - 5, w, 5, fill=1, stroke=0)

        canvas.setStrokeColor(LINE)
        canvas.line(45, 32, w - 45, 32)

        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 8)

        canvas.drawString(
            45, 20,
            "First Tech Academy | Official financial document"
        )

        canvas.drawRightString(
            w - 45, 20,
            f"Page {document.page}"
        )

    pdf.build(
        story,
        onFirstPage=frame,
        onLaterPages=frame,
    )

    return buffer.getvalue()
