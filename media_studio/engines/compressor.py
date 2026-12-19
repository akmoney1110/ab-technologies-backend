from .core import run_ffmpeg, require_file
from .probe import probe_media


PROFILES = {
    "premium": 18,
    "high": 23,
    "balanced": 26,
    "small": 30,
    "maximum": 34,
}


def compress_video(
    source,
    output,
    profile="balanced",
    resolution=720,
):
    source = require_file(source)

    if profile not in PROFILES:
        raise ValueError("Unsupported compression profile.")

    if resolution not in {360, 480, 720, 1080, 2160}:
        raise ValueError("Unsupported resolution.")

    original = probe_media(source)

    run_ffmpeg([
        "-protocol_whitelist", "file",
        "-i", source,
        "-map", "0:v:0",
        "-map", "0:a:0?",
        "-vf",
        f"scale=-2:'min({resolution},ih)'",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", PROFILES[profile],
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "96k",
        "-movflags", "+faststart",
        output,
    ])

    result = probe_media(output)

    result["original_size"] = original["file_size"]

    result["space_saved_percent"] = round(
        100 * (
            1 - result["file_size"] /
            max(original["file_size"], 1)
        ),
        2,
    )

    return result
