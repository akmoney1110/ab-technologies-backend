import math
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageColor

from .core import run_ffmpeg
from .probe import probe_media


def number(value, minimum, maximum):
    value = float(value)

    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Invalid graphic property.")

    return value


def rgba(color, opacity=1):
    return (
        *ImageColor.getrgb(color)[:3],
        round(255 * opacity),
    )


def get_font(item, size):
    family = item.get("font", "Arial")
    bold = item.get("bold", True)
    italic = item.get("italic", False)

    suffix = (
        " Bold Italic" if bold and italic
        else " Bold" if bold
        else " Italic" if italic
        else ""
    )

    candidates = [
        Path("/System/Library/Fonts/Supplemental")
        / f"{family}{suffix}.ttf",

        Path("/System/Library/Fonts/Supplemental")
        / f"{family}.ttf",
    ]

    linux_family = {
        "Arial": "DejaVuSans",
        "Verdana": "DejaVuSans",
        "Georgia": "DejaVuSerif",
        "Courier New": "DejaVuSansMono",
    }.get(family, "DejaVuSans")

    linux_suffix = (
        "-BoldOblique" if bold and italic
        else "-Bold" if bold
        else "-Oblique" if italic
        else ""
    )

    candidates.extend([
        Path("/usr/share/fonts/truetype/dejavu")
        / f"{linux_family}{linux_suffix}.ttf",

        Path("/usr/share/fonts/truetype/dejavu")
        / f"{linux_family}.ttf",
    ])

    for path in candidates:
        if path.is_file():
            return ImageFont.truetype(str(path), size)

    return ImageFont.load_default(size=size)


def create_graphic(item, width, height):
    opacity = number(item.get("opacity", 1), 0, 1)

    if item["type"] == "image":

        with Image.open(item["path"]) as original:
            graphic = original.convert("RGBA")

        scale = number(item.get("scale", .15), .02, 1)

        graphic.thumbnail(
            (
                max(1, round(width * scale)),
                max(1, round(height * scale)),
            ),
            Image.Resampling.LANCZOS,
        )

    elif item["type"] == "text":

        text = str(item.get("text", ""))[:1000]
        size = int(number(item.get("size", 48), 12, 300))

        font = get_font(item, size)

        alignment = item.get("alignment", "center")

        padding = round(
            size * number(item.get("padding", .25), 0, 1)
        )

        stroke = round(
            size * number(item.get("outline", .03), 0, .15)
        )

        shadow = round(
            size * number(item.get("shadow", 0), 0, .2)
        )

        measure = ImageDraw.Draw(
            Image.new("RGBA", (1, 1))
        )

        box = measure.multiline_textbbox(
            (0, 0),
            text,
            font=font,
            align=alignment,
            spacing=round(size * .15),
            stroke_width=stroke,
        )

        margin = padding + stroke + shadow + 2

        w = max(2, box[2] - box[0] + margin * 2)
        h = max(2, box[3] - box[1] + margin * 2)

        if w > 8192 or h > 8192 or w * h > 20000000:
            raise ValueError("Text layer is too large.")

        graphic = Image.new("RGBA", (w, h))

        draw = ImageDraw.Draw(graphic)

        background_opacity = number(
            item.get("backgroundOpacity", 0), 0, 1
        )

        if background_opacity:

            draw.rounded_rectangle(
                (0, 0, w - 1, h - 1),
                radius=round(size * .15),
                fill=rgba(
                    item.get("background", "#101D35"),
                    background_opacity,
                ),
            )

        origin = (
            margin - box[0],
            margin - box[1],
        )

        if shadow:
            draw.multiline_text(
                (origin[0] + shadow, origin[1] + shadow),
                text,
                font=font,
                align=alignment,
                spacing=round(size * .15),
                fill=(0, 0, 0, 150),
            )

        draw.multiline_text(
            origin,
            text,
            font=font,
            align=alignment,
            spacing=round(size * .15),
            fill=rgba(item.get("color", "#FFFFFF")),
            stroke_width=stroke,
            stroke_fill=rgba(
                item.get("outlineColor", "#000000")
            ),
        )

    else:
        raise ValueError("Unsupported graphic type.")

    rotation = number(
        item.get("rotation", 0), -180, 180
    )

    if rotation:
        graphic = graphic.rotate(
            -rotation,
            expand=True,
            resample=Image.Resampling.BICUBIC,
        )

    if opacity != 1:
        graphic.putalpha(
            graphic.getchannel("A").point(
                lambda alpha: round(alpha * opacity)
            )
        )

    return graphic


def apply_motion_overlays(source, output, overlays):
    source = Path(source)
    output = Path(output)

    info = probe_media(source)

    width = info["width"]
    height = info["height"]
    duration = float(info["duration"])
    fps = float(info.get("frame_rate") or 30)

    if not info["has_video"]:
        raise ValueError("Video required.")

    if len(overlays) > 20:
        raise ValueError("Maximum 20 graphic layers.")

    with TemporaryDirectory(
        prefix="motion-",
        dir=output.parent,
    ) as temporary:

        folder = Path(temporary)

        args = [
            "-filter_complex_threads", "1",
            "-protocol_whitelist", "file",
            "-i", str(source),
        ]

        filters = []
        previous = "0:v"
        index = 0

        for item in overlays:

            if not item.get("visible", True):
                continue

            start = number(
                item.get("start", 0), 0, 7200
            )

            raw_end = item.get("end")

            end = (
                duration if raw_end is None
                else min(
                    duration,
                    number(raw_end, 0, 7200),
                )
            )

            if start >= end:
                continue

            graphic = create_graphic(
                item, width, height
            )

            index += 1

            path = folder / f"layer-{index}.png"

            graphic.save(path, "PNG")

            args.extend([
                "-loop", "1",
                "-framerate", str(fps),
                "-i", str(path),
            ])

            animation = item.get("animation", "none")
            exit_animation = item.get(
                "exitAnimation", "none"
            )

            transition = min(
                number(
                    item.get("animationDuration", .5),
                    .1, 5,
                ),
                (end - start) / 2,
            )

            chain = f"[{index}:v]format=rgba"

            if animation == "fade":
                chain += (
                    f",fade=t=in:st={start}:"
                    f"d={transition}:alpha=1"
                )

            if exit_animation == "fade":
                chain += (
                    f",fade=t=out:st={end-transition}:"
                    f"d={transition}:alpha=1"
                )

            chain += f"[graphic{index}]"

            filters.append(chain)

            x = number(item.get("x", .5), 0, 1)
            y = number(item.get("y", .5), 0, 1)

            xpos = f"{x}*W-w/2"
            ypos = f"{y}*H-h/2"

            enter = (
                f"max(0,min(1,1-(t-{start})/{transition}))"
            )

            leave = (
                f"max(0,min(1,(t-{end-transition})/{transition}))"
            )

            if animation == "slide-left":
                xpos += f"-W*{enter}"

            if animation == "slide-right":
                xpos += f"+W*{enter}"

            if animation == "slide-up":
                ypos += f"+H*{enter}"

            if exit_animation == "slide-left":
                xpos += f"-W*{leave}"

            if exit_animation == "slide-right":
                xpos += f"+W*{leave}"

            if exit_animation == "slide-up":
                ypos += f"-H*{leave}"

            label = f"video{index}"

            filters.append(
                f"[{previous}][graphic{index}]"
                f"overlay=x='{xpos}':y='{ypos}':"
                f"enable='gte(t,{start})*lt(t,{end})':"
                f"eval=frame:shortest=1[{label}]"
            )

            previous = label

        if not index:
            import shutil
            shutil.copyfile(source, output)
            return probe_media(output)

        args.extend([
            "-filter_complex", ";".join(filters),
            "-map", f"[{previous}]",
            "-map", "0:a:0?",
            "-t", str(duration),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-movflags", "+faststart",
            str(output),
        ])

        run_ffmpeg(args)

    return probe_media(output)
