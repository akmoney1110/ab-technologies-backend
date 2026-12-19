import math
import os

from pathlib import Path
from tempfile import TemporaryDirectory

from media_studio.engines.core import run_ffmpeg
from media_studio.engines.probe import probe_media

from media_studio.engines.educational_scene import (
    render_image_scene,
)


def render_narrated_scene(
    image,
    narration,
    output,
    duration=20,
    motion="zoom-in",
    width=1920,
    height=1080,
    fps=30,
    lead_in=.5,
    lead_out=.8,
):

    image = Path(image)
    narration = Path(narration)
    output = Path(output)

    if output.exists():
        raise ValueError("Output already exists.")

    duration = float(duration)
    lead_in = float(lead_in)
    lead_out = float(lead_out)

    if not math.isfinite(duration) or not 1 <= duration <= 600:
        raise ValueError("Invalid planned duration.")

    if not all(
        math.isfinite(v) and 0 <= v <= 5
        for v in [lead_in, lead_out]
    ):
        raise ValueError("Invalid narration padding.")

    audio = probe_media(narration)

    if not audio["has_audio"]:
        raise ValueError("Narration has no audio.")

    speech_duration = float(audio["duration"])

    if (
        not math.isfinite(speech_duration)
        or speech_duration <= 0
    ):
        raise ValueError("Invalid narration duration.")

    actual_duration = max(
        duration,
        speech_duration + lead_in + lead_out,
    )

    actual_duration = (
        math.ceil(actual_duration * fps) / fps
    )

    if actual_duration > 600:
        raise ValueError("Scene exceeds maximum duration.")

    try:

        with TemporaryDirectory(
            prefix="fta-narrated-scene-"
        ) as temp:

            visual = Path(temp) / "visual.mp4"

            render_image_scene(
                source=image,
                output=visual,
                duration=actual_duration,
                motion=motion,
                width=width,
                height=height,
                fps=fps,
                fade=True,
            )

            delay = round(lead_in * 1000)

            run_ffmpeg([
                "-i", visual,
                "-i", narration,

                "-map", "0:v:0",
                "-map", "1:a:0",

                "-af",
                (
                    f"adelay={delay}:all=1,"
                    "apad,"
                    f"atrim=duration={actual_duration}"
                ),

                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "48000",
                "-ac", "2",

                "-t", str(actual_duration),
                "-movflags", "+faststart",

                output,
            ])

        os.chmod(output, 0o600)

        result = probe_media(output)

        if not result["has_video"] or not result["has_audio"]:
            raise ValueError("Incomplete narrated scene.")

        result.update({
            "planned_duration": duration,
            "narration_duration": speech_duration,
            "actual_duration": actual_duration,
            "duration_adjusted": (
                actual_duration > duration + .001
            ),
            "narration_offset": lead_in,
            "motion": motion,
        })

        return result

    except Exception:

        output.unlink(missing_ok=True)
        raise
