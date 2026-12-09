# FTA_TRANSCRIPT_LAYOUT_V2
"""First Tech Academy — Professional academic document rendering."""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from rest_framework.exceptions import PermissionDenied, ValidationError

from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    KeepTogether,
)

from learning.services.professional_graduation_records import (
    verify_record,
)

NAVY = colors.HexColor("#102442")
GOLD = colors.HexColor("#B99A5D")
GREY = colors.HexColor("#66758A")
LIGHT = colors.HexColor("#F1F4F8")

BRANDING = Path(
    getattr(
        settings,
        "PROFESSIONAL_DOCUMENT_BRANDING_ROOT",
        Path.home()
        / "Documents"
        / "ABtechnologies_private"
        / "branding",
    )
)

CREST = BRANDING / "professional_crest.png"


def text(value):

    return escape(str(value if value is not None else "—"))


def require_preview_record(record):

    verify_record(record)

    if record.environment != "PREVIEW":
        raise PermissionDenied(
            "Official document issuance is not enabled."
        )

    if record.status != "ACTIVE":
        raise PermissionDenied(
            "This qualification is not active."
        )

    if not CREST.is_file():
        raise ValidationError(
            "Professional academic crest is unavailable."
        )


def document_number(record, prefix):

    return f"FTA-PREVIEW-{prefix}-{record.reference.hex.upper()}"


def watermark(pdf, width, height):

    pdf.saveState()

    pdf.setFillColor(colors.HexColor("#E8ECF1"))
    pdf.setFont("Helvetica-Bold", 48)

    pdf.translate(width / 2, height / 2)
    pdf.rotate(28)

    pdf.drawCentredString(
        0,
        0,
        "PREVIEW — NOT OFFICIAL",
    )

    pdf.restoreState()


def centered_paragraph(
    pdf, value, y, width, size, color,
    font="Helvetica",
):

    style = ParagraphStyle(
        "Centered",
        fontName=font,
        fontSize=size,
        leading=size * 1.25,
        alignment=TA_CENTER,
        textColor=color,
    )

    paragraph = Paragraph(text(value), style)

    available = width - 160

    _, height = paragraph.wrap(available, 500)

    paragraph.drawOn(
        pdf,
        80,
        y - height,
    )

    return y - height


def render_certificate(record):

    require_preview_record(record)

    buffer = BytesIO()

    width, height = landscape(A4)

    pdf = canvas.Canvas(
        buffer,
        pagesize=(width, height),
    )

    pdf.setTitle("Professional Certificate — Preview")
    pdf.setAuthor("First Tech Academy")

    pdf.setFillColor(NAVY)
    pdf.rect(0, height - 17, width, 17, fill=1, stroke=0)

    pdf.setStrokeColor(NAVY)
    pdf.setLineWidth(1.8)
    pdf.rect(24, 24, width - 48, height - 48)

    pdf.setStrokeColor(GOLD)
    pdf.setLineWidth(0.7)
    pdf.rect(31, 31, width - 62, height - 62)

    watermark(pdf, width, height)

    pdf.drawImage(
        str(CREST),
        width / 2 - 39,
        height - 126,
        width=78,
        height=86,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )

    centered_paragraph(
        pdf, "FIRST TECH ACADEMY",
        height - 138, width, 23, NAVY,
        "Helvetica-Bold",
    )

    centered_paragraph(
        pdf, "PROFESSIONAL EDUCATION",
        height - 171, width, 10, GOLD,
        "Helvetica-Bold",
    )

    centered_paragraph(
        pdf, "CERTIFICATE OF PROFESSIONAL COMPLETION",
        height - 211, width, 19, NAVY,
        "Helvetica-Bold",
    )

    centered_paragraph(
        pdf, "This is to certify that",
        height - 252, width, 12, GREY,
    )

    name_bottom = centered_paragraph(
        pdf, record.recipient_name,
        height - 282, width, 28, NAVY,
        "Times-Bold",
    )

    pdf.setStrokeColor(GOLD)
    pdf.line(
        width / 2 - 150,
        name_bottom - 10,
        width / 2 + 150,
        name_bottom - 10,
    )

    y = centered_paragraph(
        pdf,
        "has satisfied the academic and practical requirements "
        "of the professional programme",
        name_bottom - 28,
        width, 12, GREY,
    )

    centered_paragraph(
        pdf,
        record.programme_name,
        y - 17,
        width, 23, NAVY,
        "Helvetica-Bold",
    )

    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(NAVY)

    pdf.drawCentredString(
        180,
        115,
        record.graduated_at.strftime("%d %B %Y"),
    )

    pdf.drawCentredString(
        width - 180,
        115,
        "Signature withheld in preview",
    )

    pdf.setStrokeColor(GOLD)
    pdf.line(95, 103, 265, 103)
    pdf.line(width - 265, 103, width - 95, 103)

    pdf.setFont("Helvetica-Bold", 9)

    pdf.drawCentredString(180, 88, "GRADUATION DATE")

    pdf.drawCentredString(
        width - 180,
        88,
        "ACADEMY DIRECTOR",
    )

    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(GREY)

    pdf.drawCentredString(
        width / 2,
        60,
        document_number(record, "CERT"),
    )

    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 9)

    pdf.drawCentredString(
        width / 2,
        43,
        "PREVIEW DOCUMENT — NOT AN OFFICIAL QUALIFICATION",
    )

    pdf.showPage()
    pdf.save()

    return buffer.getvalue()


def render_transcript(record):

    require_preview_record(record)

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=65,
        bottomMargin=60,
        title="Professional Academic Transcript — Preview",
        author="First Tech Academy",
    )

    body = ParagraphStyle(
        "Body",
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=NAVY,
    )

    heading = ParagraphStyle(
        "Heading",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        spaceBefore=17,
        spaceAfter=10,
    )

    title = ParagraphStyle(
        "Title",
        parent=heading,
        fontSize=21,
        leading=25,
        alignment=TA_CENTER,
    )

    story = []

    def p(value):
        return Paragraph(text(value), body)

    def section(value):
        story.append(Paragraph(text(value), heading))

    def table(rows, widths, header=True):

        converted = [
            [p(value) for value in row]
            for row in rows
        ]

        result = Table(
            converted,
            colWidths=[
                width * 500 / sum(widths)
                for width in widths
            ],
            repeatRows=1 if header else 0,
            hAlign="LEFT",
        )

        commands = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [
                colors.white, LIGHT
            ]),
        ]

        if header:
            commands.extend([
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#E0E7F0")),
                ("LINEBELOW", (0, 0), (-1, 0), 1, GOLD),
            ])

        result.setStyle(TableStyle(commands))

        story.append(result)

    crest = Image(str(CREST), width=65, height=72, kind="proportional")
    crest.hAlign = "CENTER"

    story.append(crest)
    story.append(Spacer(1, 12))

    story.append(Paragraph("FIRST TECH ACADEMY", title))

    story.append(Paragraph(
        "Professional Academic Transcript",
        title,
    ))

    story.append(Spacer(1, 15))

    section("01. Student and qualification information")

    table([
        ["Student name", record.recipient_name],
        ["Professional programme", record.programme_name],
        ["Enrollment reference", record.enrollment_id],
        ["Qualification reference", record.reference],
        ["Graduation date", record.graduated_at.strftime("%d %B %Y")],
        ["Transcript number", document_number(record, "TRN")],
        ["Document environment", "PREVIEW — NOT OFFICIAL"],
    ], [145, 365], header=False)

    section("02. Academic result summary")

    table([
        ["Academic component", "Marks", "Maximum"],
        ["Continuous assessment", record.ca_marks, 40],
        ["Final examination", record.final_marks, 60],
        ["Overall academic result", record.score, 100],
        ["Academic outcome", "PASSED", "—"],
    ], [310, 100, 100])

    section("03. Detailed academic assessment record")

    academic = record.academic_snapshot
    examination = academic["examination"]
    frozen = examination["frozen_ca"]

    records = frozen.get("records", [])

    if not isinstance(records, list) or not records:
        raise ValidationError(
            "Frozen lesson assessment records are unavailable."
        )

    rows = [[
        "No.",
        "Lesson",
        "Marks",
        "Maximum",
        "Score %",
        "Status",
    ]]

    for index, item in enumerate(records, 1):

        rows.append([
            index,
            item.get("lesson_title", item.get("title", "—")),
            item.get("earned_marks", item.get("marks", "—")),
            item.get("possible_marks", "—"),
            item.get("score", "—"),
            str(item.get("status", "—")).replace("_", " ").title(),
        ])

    table(rows, [28, 190, 60, 60, 65, 97])

    section("04. Mandatory final project")

    project = record.project_snapshot

    table([
        ["Project title", project["title"]],
        ["Approved revision", project["revision"]],
        ["Project score", f"{record.project_score} / 100"],
        ["Evaluation decision", project["review"]["decision"]],
        ["Academic contribution", "Separate mandatory requirement"],
    ], [145, 365], header=False)

    section("05. Project evaluation criteria")

    criteria = project["review"]["criteria"]

    rows = [[
        "Evaluation criterion",
        "Marks",
        "Maximum",
        "Satisfied",
        "Examiner feedback",
    ]]

    configuration = {
        str(item["id"]): item
        for item in project["configuration"]["criteria"]
    }

    for item in criteria:

        criterion = configuration.get(
            str(item["criterion_id"])
        )

        if criterion is None:
            raise ValidationError(
                "Project criterion evidence mismatch."
            )

        rows.append([
            criterion["title"],
            item["marks"],
            criterion["maximum_marks"],
            "Yes" if item["satisfied"] else "No",
            item.get("feedback", ""),
        ])

    table(rows, [155, 45, 50, 60, 190])

    section("06. Academic declaration")

    story.append(p(
        "This preview transcript reproduces the academic and "
        "project evidence stored in the permanent preview "
        "graduation record. The project is a separate mandatory "
        "qualification requirement and is not included in the "
        "overall academic score."
    ))

    story.append(Spacer(1, 25))

    story.append(p(
        "Director's signature withheld. "
        "This document is not valid as an official academic credential."
    ))

    def page_design(pdf, doc):

        width, height = A4

        watermark(pdf, width, height)

        pdf.setFillColor(NAVY)
        pdf.rect(0, height - 13, width, 13, fill=1, stroke=0)

        pdf.setStrokeColor(GOLD)
        pdf.line(42, height - 40, width - 42, height - 40)
        pdf.line(42, 43, width - 42, 43)

        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColor(NAVY)

        pdf.drawString(
            42, height - 32,
            "FIRST TECH ACADEMY | PROFESSIONAL EDUCATION",
        )

        pdf.setFont("Helvetica", 8)

        pdf.drawString(
            42, 30,
            "PREVIEW — NOT AN OFFICIAL ACADEMIC DOCUMENT",
        )

        pdf.drawRightString(
            width - 42, 30,
            f"Page {doc.page}",
        )

    document.build(
        story,
        onFirstPage=page_design,
        onLaterPages=page_design,
    )

    return buffer.getvalue()
