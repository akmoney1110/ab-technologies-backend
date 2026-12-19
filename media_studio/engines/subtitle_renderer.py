import math
import re

from pathlib import Path
from tempfile import TemporaryDirectory

from .core import run_ffmpeg
from .probe import probe_media
from .subtitles import validate_captions


def ass_time(seconds):

    value = max(0, round(float(seconds) * 100))

    hours, value = divmod(value, 360000)
    minutes, value = divmod(value, 6000)
    seconds, fraction = divmod(value, 100)

    return (
        f"{hours}:{minutes:02d}:"
        f"{seconds:02d}.{fraction:02d}"
    )


def ass_color(value, opacity=1):

    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError("Invalid subtitle colour.")

    red = value[1:3]
    green = value[3:5]
    blue = value[5:7]

    alpha = round(
        255 * (1 - max(0, min(1, float(opacity))))
    )

    return f"&H{alpha:02X}{blue}{green}{red}".upper()


def safe_text(text):

    return (
        str(text)
        .replace("\\", "＼")
        .replace("{", "｛")
        .replace("}", "｝")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", r"\N")
    )


def project_captions(options, asset_id):

    if options.get("subtitleVisible", True) is False:
        return []

    tracks = options.get("subtitleTracks", {})

    global_speed = float(options.get("speed", 1))

    intro = options.get("intro") or {}

    offset = (
        float(intro.get("duration", 5))
        if intro.get("enabled")
        else 0
    )

    clips = options.get("clips") or [{
        "asset_id": str(asset_id),
        "start": options["start"],
        "end": options["end"],
        "speed": 1,
    }]

    captions = []
    cursor = 0.0

    for clip in clips:

        start = float(clip["start"])
        end = float(clip["end"])
        speed = float(clip.get("speed", 1))

        source_captions = validate_captions(
            tracks.get(str(clip["asset_id"]), [])
        )

        for cue in source_captions:

            left = max(start, cue["start"])
            right = min(end, cue["end"])

            if right <= left:
                continue

            captions.append({
                "start": offset + (
                    cursor + (left - start) / speed
                ) / global_speed,

                "end": offset + (
                    cursor + (right - start) / speed
                ) / global_speed,

                "text": cue["text"],
            })

        cursor += (end - start) / speed

    return validate_captions(captions)


def create_ass(captions, style, width, height):

    style = style or {}

    size = float(style.get("size", 3))

    if not math.isfinite(size) or not 1.5 <= size <= 6:
        raise ValueError("Invalid subtitle size.")

    font_size = max(12, round(width * size / 100))

    # ADVANCED_SUBTITLE_STYLE_V2

    foreground = ass_color(
        style.get("color", "#ffffff")
    )

    background_opacity = float(
        style.get("backgroundOpacity", 1)
    )

    background = ass_color(
        style.get("background", "#101d35"),
        background_opacity,
    )

    outline_color = ass_color(
        style.get("outlineColor", "#000000")
    )

    fonts = {
        "Arial", "Helvetica", "Verdana",
        "Georgia", "Courier New", "DejaVu Sans",
    }

    font = style.get("font", "Arial")

    if font not in fonts:
        font = "Arial"

    bold = -1 if style.get("bold", True) else 0
    italic = -1 if style.get("italic", False) else 0

    alignment = {
        "bottom": 2,
        "middle": 5,
        "top": 8,
    }.get(style.get("position", "bottom"), 2)

    margin_v = max(
        0,
        round(
            height * float(style.get("margin", 6)) / 100
        ),
    )

    margin_h = max(12, round(width * 0.05))

    boxed = background_opacity > 0

    border_style = 3 if boxed else 1

    padding = (
        max(1, round(font_size * 0.20))
        if boxed
        else round(
            font_size
            * float(style.get("outline", 0.05))
        )
    )

    shadow = round(
        font_size * float(style.get("shadow", 0))
    )

    border_color = (
        background if boxed else outline_color
    )

    shadow_color = (
        background if boxed else ass_color("#000000")
    )

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{font_size},{foreground},{foreground},{border_color},{shadow_color},{bold},{italic},0,0,100,100,0,0,{border_style},{padding},{shadow},{alignment},{margin_h},{margin_h},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []

    for cue in validate_captions(captions):

        start = ass_time(cue["start"])
        end = ass_time(cue["end"])

        if start == end:
            continue

        events.append(
            f"Dialogue: 0,{start},{end},"
            f"Default,,0,0,0,,"
            f"{safe_text(cue['text'])}"
        )

    return header + "\n".join(events) + "\n"


def burn_subtitles(source, output, captions, style=None):

    source = Path(source).resolve()
    output = Path(output).resolve()

    info = probe_media(source)

    if not info["has_video"]:
        raise ValueError("Subtitle rendering requires video.")

    duration = float(info["duration"])

    bounded = []

    for cue in validate_captions(captions):

        start = cue["start"]
        end = min(cue["end"], duration)

        if end > start:
            bounded.append({
                "start": start,
                "end": end,
                "text": cue["text"],
            })

    if not bounded:
        raise ValueError(
            "No captions intersect the exported video."
        )

    with TemporaryDirectory(
        prefix="ab-subtitles-",
        dir="/tmp",
    ) as temporary:

        subtitle_file = Path(temporary) / "captions.ass"

        subtitle_file.write_text(
            create_ass(
                bounded,
                style,
                info["width"],
                info["height"],
            ),
            encoding="utf-8",
        )

        subtitle_file.chmod(0o600)

        run_ffmpeg([
            "-protocol_whitelist", "file",
            "-i", str(source),
            "-map", "0:v:0",
            "-map", "0:a?",
            "-vf", f"ass=filename={subtitle_file}",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(output),
        ])

    return probe_media(output)
