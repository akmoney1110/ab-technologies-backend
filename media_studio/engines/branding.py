from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

from .core import run_ffmpeg
from .probe import probe_media


def get_font(size):
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]

    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)

    return ImageFont.load_default(size=size)


def centered_text(draw, text, y, size, color):
    text = str(text)[:200]

    while size > 20:
        font = get_font(size)

        if draw.textlength(text, font=font) <= 1700:
            break

        size -= 2

    draw.text(
        (960, y),
        text,
        font=get_font(size),
        fill=color,
        anchor="mm",
    )


def create_title_image(
    output,
    title,
    organization="FIRST TECH ACADEMY",
    subtitle="",
    tagline="Education. simplified.",
    primary="#101D35",
    secondary="#D5B36A",
    logo=None,
):
    image = Image.new("RGB", (1920, 1080), primary)
    draw = ImageDraw.Draw(image)

    draw.rectangle(
        (45, 45, 1875, 1035),
        outline=secondary,
        width=3,
    )

    if logo:
        with Image.open(logo) as source:
            emblem = source.convert("RGBA")
            emblem.thumbnail((220, 220))

            image.paste(
                emblem,
                (
                    (1920 - emblem.width) // 2,
                    100,
                ),
                emblem,
            )

    centered_text(
        draw, organization, 390, 48, secondary
    )

    draw.line(
        (760, 455, 1160, 455),
        fill=secondary,
        width=3,
    )

    centered_text(
        draw, title, 600, 100, "#FFFFFF"
    )

    centered_text(
        draw, subtitle, 745, 38, "#DCE5EE"
    )

    centered_text(
        draw, tagline, 930, 32, secondary
    )

    image.save(output)

    return Path(output)


def create_title_video(
    output,
    duration=5,
    **branding,
):
    duration = float(duration)

    if not 1 <= duration <= 30:
        raise ValueError("Invalid title screen duration.")

    with TemporaryDirectory() as temporary:
        image = Path(temporary) / "title.png"

        create_title_image(image, **branding)

        run_ffmpeg([
            "-loop", "1",
            "-i", image,
            "-f", "lavfi",
            "-i", "anullsrc=r=48000:cl=stereo",
            "-t", duration,
            "-vf",
            (
                "fps=30,format=yuv420p,"
                "fade=t=in:st=0:d=0.4,"
                f"fade=t=out:st={duration-0.4}:d=0.4"
            ),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-c:a", "aac",
            "-movflags", "+faststart",
            output,
        ])

    return probe_media(output)
