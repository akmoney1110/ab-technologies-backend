import math

from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from .core import run_ffmpeg
from .probe import probe_media
from .branding import create_title_video
from .video_editor import merge_videos
from .subtitle_renderer import burn_subtitles
from .subtitles import validate_captions


def prepare_watermark(
    logo,
    output,
    opacity=0.72,
):

    opacity = float(opacity)

    if not math.isfinite(opacity) or not 0 <= opacity <= 1:
        raise ValueError("Invalid watermark opacity.")

    with Image.open(logo) as source:

        image = source.convert("RGBA")

        image.thumbnail(
            (200, 100),
            Image.Resampling.LANCZOS,
        )

        alpha = image.getchannel("A")

        alpha = alpha.point(
            lambda value: round(value * opacity)
        )

        image.putalpha(alpha)

        image.save(output, format="PNG")

    return Path(output)


def apply_watermark(
    source,
    output,
    logo,
    opacity=0.72,
):

    source = Path(source)
    output = Path(output)

    if output.exists():
        raise FileExistsError(output)

    with TemporaryDirectory() as temporary:

        watermark = (
            Path(temporary) / "watermark.png"
        )

        prepare_watermark(
            logo,
            watermark,
            opacity,
        )

        run_ffmpeg([
            "-protocol_whitelist", "file",
            "-i", source,
            "-i", watermark,
            "-filter_complex",
            (
                "[0:v][1:v]"
                "overlay=W-w-40:40:"
                "format=auto[v]"
            ),
            "-map", "[v]",
            "-map", "0:a:0?",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            "-movflags", "+faststart",
            output,
        ])

    return probe_media(output)


def assemble_academy_video(
    sources,
    output,
    title,
    logo,
    subtitle="",
    opening_duration=5,
    closing_duration=5,
    watermark=True,
    watermark_opacity=0.72,
    captions=None,
    subtitle_style=None,
):

    sources = [
        Path(source)
        for source in sources
    ]

    output = Path(output)
    logo = Path(logo)

    if output.exists():
        raise FileExistsError(output)

    if not 1 <= len(sources) <= 28:
        raise ValueError(
            "Select between 1 and 28 scenes."
        )

    if not logo.is_file():
        raise ValueError(
            "Official Academy logo unavailable."
        )

    opening_duration = float(opening_duration)
    closing_duration = float(closing_duration)

    for duration in [
        opening_duration,
        closing_duration,
    ]:

        if not math.isfinite(duration):
            raise ValueError("Invalid title duration.")

        if not 1 <= duration <= 30:
            raise ValueError("Invalid title duration.")

    source_duration = 0

    for source in sources:

        info = probe_media(source)

        if not info["has_video"]:
            raise ValueError(
                "Every scene must contain video."
            )

        duration = info["duration"]

        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Invalid scene duration.")

        source_duration += duration

    if (
        source_duration
        + opening_duration
        + closing_duration
        > 7200
    ):
        raise ValueError(
            "Lesson exceeds the two-hour limit."
        )

    try:

        with TemporaryDirectory(
            prefix="academy-video-",
            dir=output.parent,
        ) as temporary:

            folder = Path(temporary)

            opening = folder / "opening.mp4"
            closing = folder / "closing.mp4"
            main = folder / "main.mp4"

            branding = {
                "organization": "FIRST TECH ACADEMY",
                "tagline": "Education. simplified.",
                "primary": "#101D35",
                "secondary": "#D5B36A",
                "logo": logo,
            }

            opening_info = create_title_video(
                opening,
                duration=opening_duration,
                title=title,
                subtitle=subtitle,
                **branding,
            )

            create_title_video(
                closing,
                duration=closing_duration,
                title="Lesson Complete",
                subtitle=(
                    "Build skills. Unlock opportunities."
                ),
                **branding,
            )

            merge_videos(
                sources,
                main,
                width=1920,
                height=1080,
                fps=30,
            )

            if watermark:

                branded = folder / "branded.mp4"

                apply_watermark(
                    main,
                    branded,
                    logo,
                    opacity=watermark_opacity,
                )

                main = branded

            if captions:

                checked = validate_captions(captions)

                main_duration = probe_media(main)["duration"]

                if any(
                    item["end"] > main_duration + 0.05
                    for item in checked
                ):
                    raise ValueError(
                        "Subtitle exceeds lesson duration."
                    )

                captioned = folder / "captioned.mp4"

                burn_subtitles(
                    main,
                    captioned,
                    checked,
                    subtitle_style,
                )

                main = captioned

            merge_videos(
                [opening, main, closing],
                output,
                width=1920,
                height=1080,
                fps=30,
            )

        output.chmod(0o600)

        result = probe_media(output)

        if not (
            result["has_video"]
            and result["has_audio"]
        ):
            raise ValueError(
                "Completed lesson is missing media streams."
            )

        return {
            **result,
            "scene_count": len(sources),
            "source_duration": source_duration,
            "opening_duration": opening_info["duration"],
            "closing_duration": closing_duration,
            "official_branding": True,
            "watermark": bool(watermark),
            "subtitles_embedded": bool(captions),
            "requires_academic_review": True,
        }

    except Exception:

        output.unlink(missing_ok=True)

        raise
