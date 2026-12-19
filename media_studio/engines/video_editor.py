import math
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import (
    run_ffmpeg,
    require_file,
    MediaProcessingError,
)

from .probe import probe_media


def validate_range(source, start, end):
    start = float(start)
    end = float(end)

    if not all(map(math.isfinite, [start, end])):
        raise ValueError("Invalid timestamps.")

    duration = probe_media(source)["duration"]

    if not 0 <= start < end <= duration + 0.05:
        raise ValueError("Invalid video time range.")

    return start, min(end, duration)


def trim_video(source, output, start, end):
    source = require_file(source)
    start, end = validate_range(source, start, end)

    run_ffmpeg([
        "-protocol_whitelist", "file",
        "-ss", start,
        "-i", source,
        "-t", end - start,
        "-map", "0:v:0",
        "-map", "0:a:0?",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-movflags", "+faststart",
        output,
    ])

    return probe_media(output)


def merge_videos(
    sources,
    output,
    width=1920,
    height=1080,
    fps=30,
):
    sources = [require_file(path) for path in sources]

    if not 1 <= len(sources) <= 30:
        raise ValueError("Select between 1 and 30 videos.")

    # FLEXIBLE_VIDEO_RESOLUTION_V1

    if (
        isinstance(width, bool)
        or isinstance(height, bool)
        or not isinstance(width, int)
        or not isinstance(height, int)
    ):
        raise ValueError(
            "Video dimensions must be integers."
        )

    if not (
        2 <= width <= 4096
        and 2 <= height <= 4096
    ):
        raise ValueError(
            "Video dimensions exceed supported limits."
        )

    if width % 2 or height % 2:
        raise ValueError(
            "Video dimensions must be even numbers."
        )

    if width * height > 4096 * 2160:
        raise ValueError(
            "Video resolution exceeds the processing limit."
        )

    if fps not in {24, 25, 30, 50, 60}:
        raise ValueError("Unsupported frame rate.")

    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        normalized = []

        for index, source in enumerate(sources):
            info = probe_media(source)

            if not info["has_video"]:
                raise MediaProcessingError(
                    "All sources must contain video."
                )

            duration = info["duration"]

            if duration <= 0:
                raise MediaProcessingError(
                    "Unknown source duration."
                )

            target = directory / f"clip_{index}.mp4"

            arguments = [
                "-protocol_whitelist", "file",
                "-i", source,
            ]

            if not info["has_audio"]:
                arguments += [
                    "-f", "lavfi",
                    "-i", "anullsrc=r=48000:cl=stereo",
                ]

            arguments += [
                "-map", "0:v:0",
                "-map",
                "0:a:0" if info["has_audio"] else "1:a:0",
                "-vf",
                (
                    f"scale={width}:{height}:"
                    "force_original_aspect_ratio=decrease:"
                    "force_divisible_by=2,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
                    f"setsar=1,fps={fps}"
                ),
                "-af", "apad",
                "-t", duration,
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-ar", "48000",
                "-ac", "2",
                target,
            ]

            run_ffmpeg(arguments)
            normalized.append(target)

        manifest = directory / "concat.txt"

        manifest.write_text(
            "".join(
                f"file '{path.name}'\n"
                for path in normalized
            )
        )

        run_ffmpeg([
            "-f", "concat",
            "-safe", "1",
            "-protocol_whitelist", "file",
            "-i", manifest,
            "-c", "copy",
            "-movflags", "+faststart",
            output,
        ])

    return probe_media(output)


def split_video(source, first, second, timestamp):
    duration = probe_media(source)["duration"]

    trim_video(source, first, 0, timestamp)
    trim_video(source, second, timestamp, duration)

    return [probe_media(first), probe_media(second)]


def cut_video(source, output, start, end):
    start, end = validate_range(source, start, end)
    duration = probe_media(source)["duration"]

    if start == 0 and end >= duration:
        raise ValueError("Cannot remove the entire video.")

    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        clips = []

        if start > 0:
            first = directory / "first.mp4"
            trim_video(source, first, 0, start)
            clips.append(first)

        if end < duration:
            second = directory / "second.mp4"
            trim_video(source, second, end, duration)
            clips.append(second)

        return merge_videos(clips, output)
