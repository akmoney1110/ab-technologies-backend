import math
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageColor

from .core import run_ffmpeg
from .probe import probe_media


def load_font(size):
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ]

    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)

    return ImageFont.load_default(size=size)


def bounded(value, low, high):
    value = float(value)

    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError("Invalid overlay setting.")

    return value


def create_overlay(width, height, overlays, destination):
    canvas = Image.new(
        "RGBA", (width, height), (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(canvas)

    for item in overlays:

        kind = item.get("type", "text")

        x = int(bounded(item.get("x", 0.5), 0, 1) * width)
        y = int(bounded(item.get("y", 0.5), 0, 1) * height)

        opacity = bounded(
            item.get("opacity", 1), 0, 1
        )

        if kind == "text":

            text = str(item.get("text", ""))[:1000]

            size = int(bounded(
                item.get("size", 48), 12, 300
            ))

            font = load_font(size)

            color = ImageColor.getrgb(
                item.get("color", "#FFFFFF")
            )[:3]

            draw.multiline_text(
                (x, y),
                text,
                font=font,
                fill=(*color, int(opacity * 255)),
                anchor="mm",
                align="center",
                stroke_width=max(1, size // 30),
                stroke_fill=(0, 0, 0, int(opacity * 180)),
            )

        elif kind == "image":

            with Image.open(item["path"]) as original:
                logo = original.convert("RGBA")

            scale = bounded(
                item.get("scale", 0.15), 0.02, 1
            )

            logo.thumbnail((
                int(width * scale),
                int(height * scale),
            ))

            alpha = logo.getchannel("A").point(
                lambda value: int(value * opacity)
            )

            logo.putalpha(alpha)

            canvas.alpha_composite(
                logo,
                (
                    x - logo.width // 2,
                    y - logo.height // 2,
                ),
            )

        else:
            raise ValueError("Unsupported overlay type.")

    canvas.save(destination, "PNG")


def apply_overlays(source, output, overlays):

    source = Path(source)
    output = Path(output)

    info = probe_media(source)

    if not info["has_video"]:
        raise ValueError("Video source required.")

    if not 1 <= len(overlays) <= 20:
        raise ValueError("Invalid number of overlays.")

    with TemporaryDirectory(
        prefix="creative-",
        dir=output.parent,
    ) as temporary:

        overlay = Path(temporary) / "overlay.png"

        create_overlay(
            info["width"],
            info["height"],
            overlays,
            overlay,
        )

        run_ffmpeg([
            "-protocol_whitelist", "file",
            "-i", str(source),
            "-i", str(overlay),
            "-filter_complex",
            "[0:v][1:v]overlay=0:0:"
            "eof_action=repeat[v]",
            "-map", "[v]",
            "-map", "0:a:0?",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-movflags", "+faststart",
            str(output),
        ])

    return probe_media(output)


# MOTION_OVERLAY_RENDERER_V1

from .motion_overlays import apply_motion_overlays

apply_overlays = apply_motion_overlays
