"""First Tech Academy editable educational presentations."""

from pathlib import Path
from textwrap import wrap

from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR


NAVY = "101D35"
GOLD = "D5B36A"
WHITE = "FFFFFF"
INK = "18263D"
GREY = "65748A"
LIGHT = "F2F5F9"


def rgb(value):
    return RGBColor.from_string(value)


def text_value(value):

    if isinstance(value, dict):
        return "\n".join(
            f"{key.replace('_', ' ').title()}: {text_value(item)}"
            for key, item in value.items()
            if item
        )

    if isinstance(value, list):
        return "\n".join(
            text_value(item) for item in value
        )

    return str(value or "").strip()


def rectangle(slide, x, y, w, h, color):

    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y),
        Inches(w), Inches(h),
    )

    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()

    return shape


def textbox(
    slide, text, x, y, w, h,
    size=22, color=INK,
    bold=False, align=None,
):

    shape = slide.shapes.add_textbox(
        Inches(x), Inches(y),
        Inches(w), Inches(h),
    )

    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True

    frame.margin_left = Pt(0)
    frame.margin_right = Pt(0)
    frame.margin_top = Pt(0)
    frame.margin_bottom = Pt(0)

    frame.vertical_anchor = MSO_ANCHOR.TOP

    for index, line in enumerate(str(text).split("\n")):

        paragraph = (
            frame.paragraphs[0]
            if index == 0
            else frame.add_paragraph()
        )

        paragraph.text = line
        paragraph.font.name = "Aptos"
        paragraph.font.size = Pt(size)
        paragraph.font.bold = bold
        paragraph.font.color.rgb = rgb(color)
        paragraph.space_after = Pt(9)

        if align is not None:
            paragraph.alignment = align

    return shape


def picture(slide, path, x, y, w, h):

    path = Path(path)

    if not path.is_file():
        return False

    with Image.open(path) as image:
        iw, ih = image.size

    scale = min(w / iw, h / ih)

    width = iw * scale
    height = ih * scale

    slide.shapes.add_picture(
        str(path),
        Inches(x + (w - width) / 2),
        Inches(y + (h - height) / 2),
        width=Inches(width),
        height=Inches(height),
    )

    return True


def paginate(value, width=85, lines_per_slide=9):

    lines = []

    for paragraph in text_value(value).splitlines():

        if paragraph.strip():
            lines.extend(
                wrap(
                    paragraph,
                    width=width,
                    break_long_words=True,
                    break_on_hyphens=False,
                )
            )

    return [
        "\n".join(lines[i:i + lines_per_slide])
        for i in range(0, len(lines), lines_per_slide)
    ]


def render_presentation(
    *,
    output,
    title,
    content,
    logo=None,
    context="",
):

    output = Path(output)

    if output.exists():
        raise FileExistsError(str(output))

    prs = Presentation()

    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    prs.core_properties.title = title
    prs.core_properties.author = "First Tech Academy"
    prs.core_properties.subject = context

    def blank():

        slide = prs.slides.add_slide(
            prs.slide_layouts[6]
        )

        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(WHITE)

        return slide

    def standard(heading, category):

        slide = blank()

        rectangle(slide, 0, 0, 13.333, .18, GOLD)
        rectangle(slide, 0, .18, 13.333, 1.45, NAVY)

        textbox(
            slide, category.upper(),
            .65, .35, 10.8, .35,
            12, GOLD, True,
        )

        textbox(
            slide, heading,
            .65, .79, 11.8, .68,
            26 if len(heading) < 65 else 20,
            WHITE, True,
        )

        rectangle(
            slide, .65, 6.94, 12.03, .015, GOLD
        )

        textbox(
            slide,
            "FIRST TECH ACADEMY  |  Education. simplified.",
            .65, 7.05, 10.8, .3,
            10, GREY,
        )

        textbox(
            slide, f"{len(prs.slides):02d}",
            11.8, 7.02, .85, .35,
            13, NAVY, True,
            PP_ALIGN.RIGHT,
        )

        return slide

    def content_slides(heading, value, category):

        pages = paginate(value)

        for index, page in enumerate(pages):

            label = heading

            if len(pages) > 1:
                label += f" ({index + 1}/{len(pages)})"

            slide = standard(label, category)

            textbox(
                slide, page,
                .85, 1.95, 11.65, 4.65,
                22,
            )

    # Official opening slide.

    slide = blank()

    rectangle(slide, 0, 0, 13.333, 7.5, NAVY)
    rectangle(slide, .65, 2.1, .09, 3.7, GOLD)

    if logo:
        picture(slide, logo, .65, .45, 2.8, 1.15)

    textbox(
        slide, "FIRST TECH ACADEMY",
        .85, 1.65, 11.8, .5,
        18, GOLD, True,
    )

    textbox(
        slide, title,
        .85, 2.35, 11.6, 2.3,
        40 if len(title) < 75 else 30,
        WHITE, True,
    )

    textbox(
        slide, context,
        .85, 5.0, 11.6, .8,
        19, GOLD,
    )

    textbox(
        slide, "Education. simplified.",
        .85, 6.55, 11.6, .45,
        17, WHITE,
    )

    content_slides(
        "Learning objectives",
        content.get("objectives", []),
        "Lesson objectives",
    )

    content_slides(
        "Introduction",
        content.get("introduction", ""),
        "Getting started",
    )

    figure_count = 0

    for index, section in enumerate(
        content.get("sections", [])
    ):

        if not isinstance(section, dict):
            continue

        heading = text_value(
            section.get("title")
            or f"Section {index + 1}"
        )

        body = section.get("body", "")
        image = section.get("image")

        if image and Path(image).is_file():

            slide = standard(
                heading, "Visual explanation"
            )

            picture(
                slide, image,
                .8, 1.85, 11.7, 4.35,
            )

            textbox(
                slide,
                text_value(
                    section.get("caption", "")
                )[:240],
                .85, 6.25, 11.6, .6,
                14, GREY,
                align=PP_ALIGN.CENTER,
            )

            figure_count += 1

        content_slides(
            heading,
            body,
            "Core lesson",
        )

        content_slides(
            "Practical example",
            section.get("examples", []),
            "Applied learning",
        )

        content_slides(
            "Classroom activity",
            section.get("activities", []),
            "Practice",
        )

    for heading, key, category in [
        ("Practical examples", "examples", "Application"),
        ("Learning activities", "activities", "Practice"),
        ("Key terminology", "glossary", "Vocabulary"),
        ("Lesson summary", "summary", "Recap"),
        ("Revision questions", "revision", "Knowledge check"),
    ]:

        content_slides(
            heading,
            content.get(key, []),
            category,
        )

    # Official closing slide.

    slide = blank()

    rectangle(slide, 0, 0, 13.333, 7.5, NAVY)
    rectangle(slide, 4.7, 1.4, 3.9, .06, GOLD)

    if logo:
        picture(slide, logo, 4.9, 1.8, 3.5, 1.3)

    textbox(
        slide, "Lesson complete",
        .8, 3.45, 11.73, 1.0,
        42, WHITE, True,
        PP_ALIGN.CENTER,
    )

    textbox(
        slide, "Review. Practise. Apply.",
        .8, 4.65, 11.73, .7,
        22, GOLD, False,
        PP_ALIGN.CENTER,
    )

    textbox(
        slide, "FIRST TECH ACADEMY",
        .8, 6.55, 11.73, .5,
        15, WHITE, True,
        PP_ALIGN.CENTER,
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    prs.save(str(output))
    output.chmod(0o600)

    verified = Presentation(str(output))

    assert len(verified.slides) == len(prs.slides)

    return {
        "slide_count": len(prs.slides),
        "figure_count": figure_count,
        "file_size": output.stat().st_size,
        "format": "pptx",
        "editable": True,
        "official_branding": True,
        "requires_academic_review": True,
    }
