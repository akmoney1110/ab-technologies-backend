import math
from pathlib import Path

from PIL import Image, ImageOps

from media_studio.engines.core import run_ffmpeg
from media_studio.engines.probe import probe_media

from tempfile import TemporaryDirectory


MOTIONS = {
    "static",
    "zoom-in",
    "zoom-out",
    "pan-left",
    "pan-right",
    "pan-up",
    "pan-down",
}


def render_image_scene(
    source,
    output,
    duration=10,
    motion="zoom-in",
    width=1920,
    height=1080,
    fps=30,
    fade=True,
):

    duration = float(duration)

    if not math.isfinite(duration) or not 1 <= duration <= 600:
        raise ValueError("Invalid scene duration.")

    if motion not in MOTIONS:
        raise ValueError("Unsupported camera movement.")

    if (width, height) not in [
        (1920, 1080),
        (1280, 720),
        (1080, 1920),
        (1080, 1080),
    ]:
        raise ValueError("Unsupported resolution.")

    if fps not in [24, 25, 30]:
        raise ValueError("Unsupported frame rate.")

    source = Path(source)
    output = Path(output)

    frames = max(1, round(duration * fps))

    t = f"on/{max(1, frames - 1)}"

    zoom = "1"
    x = "iw/2-iw/zoom/2"
    y = "ih/2-ih/zoom/2"

    if motion == "zoom-in":
        zoom = f"1+0.15*({t})"

    elif motion == "zoom-out":
        zoom = f"1.15-0.15*({t})"

    elif motion == "pan-left":
        zoom = "1.15"
        x = f"(iw-iw/zoom)*(1-({t}))"

    elif motion == "pan-right":
        zoom = "1.15"
        x = f"(iw-iw/zoom)*({t})"

    elif motion == "pan-up":
        zoom = "1.15"
        y = f"(ih-ih/zoom)*(1-({t}))"

    elif motion == "pan-down":
        zoom = "1.15"
        y = f"(ih-ih/zoom)*({t})"

    with TemporaryDirectory(
        prefix="educational-scene-"
    ) as temp:

        prepared = Path(temp) / "visual.png"

        with Image.open(source) as original:

            if original.width * original.height > 16_000_000:
                raise ValueError("Image exceeds pixel limit.")

            image = ImageOps.exif_transpose(
                original
            ).convert("RGB")

            image = ImageOps.fit(
                image,
                (width * 2, height * 2),
                method=Image.Resampling.LANCZOS,
            )

            image.save(prepared, "PNG")

        filters = [
            (
                f"zoompan=z='{zoom}':"
                f"x='{x}':y='{y}':"
                f"d={frames}:"
                f"s={width}x{height}:fps={fps}"
            ),
            "setsar=1",
        ]

        if fade:

            fade_duration = min(.5, duration / 4)

            filters.extend([
                f"fade=t=in:st=0:d={fade_duration}",
                (
                    "fade=t=out:"
                    f"st={duration-fade_duration}:"
                    f"d={fade_duration}"
                ),
            ])

        run_ffmpeg([
            "-i", prepared,

            "-f", "lavfi",
            "-i", "anullsrc=r=48000:cl=stereo",

            "-vf", ",".join(filters),

            "-map", "0:v:0",
            "-map", "1:a:0",

            "-frames:v", str(frames),
            "-t", str(duration),

            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",

            "-c:a", "aac",
            "-b:a", "128k",

            "-movflags", "+faststart",

            output,
        ])

    return probe_media(output)
