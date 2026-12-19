from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from PIL import ImageOps

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.utils import ImageReader

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    KeepTogether,
    PageBreak,
    HRFlowable,
)

from pypdf import PdfReader


NAVY = colors.HexColor("#101D35")
GOLD = colors.HexColor("#D5B36A")
INK = colors.HexColor("#243247")
MUTED = colors.HexColor("#64748B")
LIGHT = colors.HexColor("#F3F6FA")
WHITE = colors.white

PAGE_SIZES = {
    "A4": A4,
    "Letter": LETTER,
}


def safe_text(value):
    return escape(str(value or "")).replace(
        "\n", "<br/>"
    )


def build_styles():

    return {

        "cover_label": ParagraphStyle(
            "CoverLabel",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=15,
            textColor=GOLD,
            alignment=TA_CENTER,
            spaceAfter=14,
        ),

        "cover_title": ParagraphStyle(
            "CoverTitle",
            fontName="Helvetica-Bold",
            fontSize=29,
            leading=35,
            textColor=WHITE,
            alignment=TA_CENTER,
            spaceAfter=18,
        ),

        "cover_context": ParagraphStyle(
            "CoverContext",
            fontName="Helvetica",
            fontSize=12,
            leading=19,
            textColor=WHITE,
            alignment=TA_CENTER,
            spaceAfter=12,
        ),

        "heading": ParagraphStyle(
            "LessonHeading",
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=NAVY,
            spaceBefore=20,
            spaceAfter=12,
            keepWithNext=True,
        ),

        "subheading": ParagraphStyle(
            "LessonSubheading",
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=19,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=7,
            keepWithNext=True,
        ),

        "body": ParagraphStyle(
            "LessonBody",
            fontName="Helvetica",
            fontSize=11,
            leading=17,
            textColor=INK,
            alignment=TA_LEFT,
            spaceAfter=10,
            allowWidows=0,
            allowOrphans=0,
        ),

        "bullet": ParagraphStyle(
            "LessonBullet",
            fontName="Helvetica",
            fontSize=11,
            leading=17,
            textColor=INK,
            leftIndent=17,
            firstLineIndent=-12,
            spaceAfter=7,
        ),

        "caption": ParagraphStyle(
            "FigureCaption",
            fontName="Helvetica-Oblique",
            fontSize=9,
            leading=13,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceBefore=6,
            spaceAfter=13,
        ),

        "activity": ParagraphStyle(
            "Activity",
            fontName="Helvetica",
            fontSize=11,
            leading=17,
            textColor=NAVY,
            backColor=LIGHT,
            borderPadding=12,
            spaceBefore=6,
            spaceAfter=12,
        ),
    }


def prepare_image(source, destination):

    source = Path(source)

    if not source.is_file():
        raise ValueError("Educational image unavailable.")

    with PILImage.open(source) as original:

        if original.width * original.height > 16000000:
            raise ValueError("Image exceeds pixel limit.")

        image = ImageOps.exif_transpose(original)

        image = image.convert("RGB")

        image.thumbnail(
            (1800, 1800),
            PILImage.Resampling.LANCZOS,
        )

        image.save(
            destination,
            format="JPEG",
            quality=91,
            optimize=True,
        )

        return image.size


def fitted_image(
    source,
    destination,
    max_width,
    max_height,
):

    width, height = prepare_image(
        source,
        destination,
    )

    ratio = min(
        max_width / width,
        max_height / height,
    )

    return Image(
        str(destination),
        width=width * ratio,
        height=height * ratio,
        hAlign="CENTER",
    )


def render_educational_pdf(
    output,
    title,
    logo,
    content,
    context="",
    paper="A4",
    cover_image=None,
):

    output = Path(output)
    logo = Path(logo)

    if output.exists():
        raise FileExistsError(output)

    if not logo.is_file():
        raise ValueError("Official branding unavailable.")

    if paper not in PAGE_SIZES:
        raise ValueError("Unsupported paper size.")

    if not isinstance(content, dict):
        raise ValueError("Invalid document content.")

    title = str(title).strip()

    if not 1 <= len(title) <= 255:
        raise ValueError("Invalid document title.")

    sections = content.get("sections", [])

    if not isinstance(sections, list):
        raise ValueError("Invalid document sections.")

    if not 1 <= len(sections) <= 40:
        raise ValueError(
            "Provide between 1 and 40 sections."
        )

    page_width, page_height = PAGE_SIZES[paper]

    styles = build_styles()

    story = []

    try:

        with TemporaryDirectory(
            prefix="academy-pdf-"
        ) as temporary:

            folder = Path(temporary)

            document = SimpleDocTemplate(
                str(output),
                pagesize=PAGE_SIZES[paper],
                leftMargin=48,
                rightMargin=48,
                topMargin=72,
                bottomMargin=60,
                title=title,
                author="First Tech Academy",
                subject=context,
                pageCompression=1,
            )

            usable_width = document.width - 12

            def paragraph(value, style="body"):

                return Paragraph(
                    safe_text(value),
                    styles[style],
                )

            def draw_cover(canvas, doc):

                canvas.saveState()

                canvas.setFillColor(NAVY)

                canvas.rect(
                    0, 0,
                    page_width,
                    page_height,
                    fill=1,
                    stroke=0,
                )

                canvas.setFillColor(GOLD)

                canvas.rect(
                    48,
                    page_height - 36,
                    page_width - 96,
                    3,
                    fill=1,
                    stroke=0,
                )

                canvas.setFont(
                    "Helvetica", 10
                )

                canvas.drawCentredString(
                    page_width / 2,
                    38,
                    "Education. simplified.",
                )

                canvas.restoreState()

            def draw_page(canvas, doc):

                canvas.saveState()

                canvas.setFillColor(NAVY)

                canvas.rect(
                    0,
                    page_height - 48,
                    page_width,
                    48,
                    fill=1,
                    stroke=0,
                )

                canvas.setFillColor(WHITE)

                canvas.setFont(
                    "Helvetica-Bold", 9
                )

                canvas.drawString(
                    48,
                    page_height - 29,
                    "FIRST TECH ACADEMY",
                )

                canvas.setFillColor(GOLD)

                canvas.setFont(
                    "Helvetica", 8
                )

                canvas.drawRightString(
                    page_width - 48,
                    page_height - 29,
                    "LEARNING RESOURCE",
                )

                canvas.setStrokeColor(GOLD)

                canvas.line(
                    48, 46,
                    page_width - 48, 46,
                )

                canvas.setFillColor(MUTED)

                canvas.setFont(
                    "Helvetica", 8
                )

                canvas.drawString(
                    48, 30,
                    "Education. simplified.",
                )

                canvas.drawRightString(
                    page_width - 48,
                    30,
                    f"Page {doc.page}",
                )

                canvas.restoreState()

            # Institutional cover.

            story.append(Spacer(1, 20))

            with PILImage.open(logo) as source:

                logo_image = source.convert("RGBA")

                logo_image.thumbnail(
                    (500, 500),
                    PILImage.Resampling.LANCZOS,
                )

                logo_file = folder / "logo.png"

                logo_image.save(logo_file)

                ratio = min(
                    110 / logo_image.width,
                    110 / logo_image.height,
                )

                story.append(
                    Image(
                        str(logo_file),
                        width=logo_image.width * ratio,
                        height=logo_image.height * ratio,
                        hAlign="CENTER",
                    )
                )

            story.append(Spacer(1, 24))

            story.append(
                paragraph(
                    "FIRST TECH ACADEMY",
                    "cover_label",
                )
            )

            story.append(
                paragraph(
                    title,
                    "cover_title",
                )
            )

            story.append(
                paragraph(
                    context,
                    "cover_context",
                )
            )

            story.append(
                HRFlowable(
                    width="45%",
                    thickness=1,
                    color=GOLD,
                    hAlign="CENTER",
                    spaceAfter=20,
                )
            )

            if cover_image:

                story.append(
                    fitted_image(
                        cover_image,
                        folder / "cover.jpg",
                        usable_width,
                        190,
                    )
                )

            story.append(Spacer(1, 18))

            story.append(
                paragraph(
                    "ILLUSTRATED LEARNING MATERIAL",
                    "cover_label",
                )
            )

            story.append(PageBreak())

            # Lesson content.

            def heading(value):

                story.append(
                    paragraph(value, "heading")
                )

            def body(value):

                for block in str(value or "").split("\n\n"):

                    if block.strip():

                        story.append(
                            paragraph(block.strip())
                        )

            def bullet_list(items):

                for item in items:

                    story.append(
                        paragraph(
                            "• " + str(item),
                            "bullet",
                        )
                    )

            heading("Lesson Overview")

            body(content.get("introduction", ""))

            objectives = content.get(
                "objectives", []
            )

            if objectives:

                heading("Learning Objectives")

                bullet_list(objectives)

            figure_count = 0

            for index, section in enumerate(
                sections,
                start=1,
            ):

                heading(
                    f"{index}. "
                    + str(section["title"])
                )

                body(section.get("body", ""))

                image_path = section.get("image")

                if image_path:

                    figure_count += 1

                    figure = fitted_image(
                        image_path,
                        folder / f"figure-{index}.jpg",
                        usable_width,
                        260,
                    )

                    caption = paragraph(
                        f"Figure {figure_count}: "
                        + str(
                            section.get(
                                "caption",
                                section["title"],
                            )
                        ),
                        "caption",
                    )

                    story.append(
                        KeepTogether([
                            figure,
                            caption,
                        ])
                    )

                examples = section.get(
                    "examples", []
                )

                if examples:

                    story.append(
                        paragraph(
                            "Worked Examples",
                            "subheading",
                        )
                    )

                    bullet_list(examples)

                activities = section.get(
                    "activities", []
                )

                if activities:

                    story.append(
                        paragraph(
                            "Practical Activities",
                            "subheading",
                        )
                    )

                    for activity in activities:

                        story.append(
                            paragraph(
                                activity,
                                "activity",
                            )
                        )

            glossary = content.get(
                "glossary", []
            )

            if glossary:

                heading("Key Terminology")

                for item in glossary:

                    story.append(
                        paragraph(
                            item["term"],
                            "subheading",
                        )
                    )

                    body(item["definition"])

            if content.get("summary"):

                heading("Lesson Summary")

                body(content["summary"])

            if content.get("revision"):

                heading("Revision and Independent Practice")

                for number, question in enumerate(
                    content["revision"],
                    start=1,
                ):

                    story.append(
                        paragraph(
                            f"{number}. {question}",
                            "body",
                        )
                    )

            document.build(
                story,
                onFirstPage=draw_cover,
                onLaterPages=draw_page,
            )

        output.chmod(0o600)

        reader = PdfReader(str(output))

        pages = len(reader.pages)

        if pages < 2:
            raise ValueError(
                "Incomplete educational document."
            )

        return {
            "filename": output.name,
            "page_count": pages,
            "file_size": output.stat().st_size,
            "paper": paper,
            "figure_count": figure_count,
            "official_branding": True,
            "requires_academic_review": True,
        }

    except Exception:

        output.unlink(missing_ok=True)

        raise
