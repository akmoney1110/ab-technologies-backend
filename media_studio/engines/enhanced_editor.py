import math
from pathlib import Path

from .core import run_ffmpeg, require_file
from .probe import probe_media


def number(value, minimum, maximum, name):
    result = float(value)

    if (
        not math.isfinite(result)
        or result < minimum
        or result > maximum
    ):
        raise ValueError(f"Invalid {name}.")

    return result


def edit_video(source, output, options=None):
    options = options or {}

    source = Path(source)
    output = Path(output)

    require_file(source)

    info = probe_media(source)

    if not info["has_video"]:
        raise ValueError("A video source is required.")

    duration = info["duration"]

    start = number(
        options.get("start", 0),
        0, duration, "start time"
    )

    end = number(
        options.get("end", duration),
        0, duration, "end time"
    )

    if end <= start:
        raise ValueError("Invalid editing range.")

    speed = number(
        options.get("speed", 1),
        0.5, 2, "speed"
    )

    volume = number(
        options.get("volume", 1),
        0, 2, "volume"
    )

    brightness = number(
        options.get("brightness", 0),
        -0.5, 0.5, "brightness"
    )

    contrast = number(
        options.get("contrast", 1),
        0.5, 2, "contrast"
    )

    saturation = number(
        options.get("saturation", 1),
        0, 2, "saturation"
    )

    rotation = int(options.get("rotation", 0))

    if rotation not in (0, 90, 180, 270):
        raise ValueError("Unsupported rotation.")

    filters = []

    if rotation == 90:
        filters.append("transpose=clock")

    elif rotation == 180:
        filters.extend(["hflip", "vflip"])

    elif rotation == 270:
        filters.append("transpose=cclock")

    if options.get("flip_horizontal"):
        filters.append("hflip")

    if options.get("flip_vertical"):
        filters.append("vflip")

    crop = options.get("crop")

    if crop:
        x = number(crop.get("x", 0), 0, 0.95, "crop x")
        y = number(crop.get("y", 0), 0, 0.95, "crop y")

        w = number(
            crop.get("width", 1),
            0.05, 1, "crop width"
        )

        h = number(
            crop.get("height", 1),
            0.05, 1, "crop height"
        )

        if x + w > 1.000001 or y + h > 1.000001:
            raise ValueError("Crop exceeds video boundaries.")

        filters.append(
            f"crop=trunc(iw*{w}/2)*2:"
            f"trunc(ih*{h}/2)*2:"
            f"trunc(iw*{x}/2)*2:"
            f"trunc(ih*{y}/2)*2"
        )

    filters.append(
        f"eq=brightness={brightness}:"
        f"contrast={contrast}:"
        f"saturation={saturation}"
    )

    if options.get("grayscale"):
        filters.append("hue=s=0")

    if options.get("blur"):
        filters.append("boxblur=5:1")

    ratio = options.get("aspect_ratio", "original")

    dimensions = {
        "16:9": (1920, 1080),
        "9:16": (1080, 1920),
        "1:1": (1080, 1080),
        "4:3": (1440, 1080),
    }

    if ratio in dimensions:
        width, height = dimensions[ratio]

        filters.extend([
            f"scale={width}:{height}:"
            "force_original_aspect_ratio=decrease:"
            "force_divisible_by=2",

            f"pad={width}:{height}:"
            "(ow-iw)/2:(oh-ih)/2:color=black",
        ])

    elif ratio != "original":
        raise ValueError("Unsupported aspect ratio.")

    filters.extend([
        "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "setsar=1",
        f"setpts=(PTS-STARTPTS)/{speed}",
    ])

    output_duration = (end - start) / speed

    fade_in = number(
        options.get("fade_in", 0),
        0, output_duration, "fade in"
    )

    fade_out = number(
        options.get("fade_out", 0),
        0, output_duration, "fade out"
    )

    if fade_in + fade_out > output_duration:
        raise ValueError("Fade durations overlap.")

    if fade_in:
        filters.append(f"fade=t=in:st=0:d={fade_in}")

    if fade_out:
        filters.append(
            f"fade=t=out:"
            f"st={output_duration-fade_out}:"
            f"d={fade_out}"
        )

    args = [
        "-protocol_whitelist", "file",
        "-ss", str(start),
        "-t", str(end - start),
        "-i", str(source),
        "-map", "0:v:0",
        "-vf", ",".join(filters),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
    ]

    if info["has_audio"] and not options.get("mute"):
        args.extend([
            "-map", "0:a:0",
            "-af", f"atempo={speed},volume={volume}",
            "-c:a", "aac",
            "-b:a", "192k",
        ])

    else:
        args.append("-an")

    args.extend([
        "-movflags", "+faststart",
        str(output),
    ])

    run_ffmpeg(args)

    return probe_media(output)
