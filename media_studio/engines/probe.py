import json
import subprocess
from fractions import Fraction

from .core import (
    require_binary,
    require_file,
    MediaProcessingError,
)


def number(value, default=0):
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def probe_media(source):
    source = require_file(source)

    command = [
        require_binary("ffprobe"),
        "-v", "error",
        "-protocol_whitelist", "file",
        "-show_format",
        "-show_streams",
        "-of", "json",
        str(source),
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )

        data = json.loads(result.stdout)

    except (
        subprocess.SubprocessError,
        json.JSONDecodeError,
    ) as error:
        raise MediaProcessingError(
            "Unable to inspect media."
        ) from error

    streams = data.get("streams", [])
    container = data.get("format", {})

    video = next(
        (
            stream for stream in streams
            if stream.get("codec_type") == "video"
            and not stream.get(
                "disposition", {}
            ).get("attached_pic")
        ),
        {},
    )

    audio = next(
        (
            stream for stream in streams
            if stream.get("codec_type") == "audio"
        ),
        {},
    )

    try:
        frame_rate = float(
            Fraction(
                video.get("avg_frame_rate", "0/1")
            )
        )
    except (ValueError, ZeroDivisionError):
        frame_rate = 0

    return {
        "filename": source.name,
        "file_size": source.stat().st_size,
        "duration": number(container.get("duration")),
        "format": container.get("format_name", ""),
        "width": video.get("width", 0),
        "height": video.get("height", 0),
        "frame_rate": frame_rate,
        "video_codec": video.get("codec_name", ""),
        "audio_codec": audio.get("codec_name", ""),
        "has_video": bool(video),
        "has_audio": bool(audio),
        "bit_rate": number(container.get("bit_rate")),
    }
