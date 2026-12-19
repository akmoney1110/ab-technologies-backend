from .core import run_ffmpeg, require_file
from .probe import probe_media


FORMATS = {
    "mp4": [
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-movflags", "+faststart",
    ],
    "webm": [
        "-c:v", "libvpx-vp9",
        "-crf", "30",
        "-b:v", "0",
        "-c:a", "libopus",
    ],
    "mov": [
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
    ],
    "mp3": [
        "-vn",
        "-c:a", "libmp3lame",
        "-b:a", "192k",
    ],
    "wav": [
        "-vn",
        "-c:a", "pcm_s16le",
    ],
    "m4a": [
        "-vn",
        "-c:a", "aac",
        "-b:a", "192k",
    ],
    "flac": [
        "-vn",
        "-c:a", "flac",
    ],
}


def convert_media(source, output, output_format):
    source = require_file(source)
    output_format = output_format.lower()

    if output_format not in FORMATS:
        raise ValueError("Unsupported output format.")

    run_ffmpeg([
        "-protocol_whitelist", "file",
        "-i", source,
        *FORMATS[output_format],
        "-f",
        "ipod" if output_format == "m4a" else output_format,
        output,
    ])

    return probe_media(output)
