import math

from pathlib import Path

from .core import run_ffmpeg
from .probe import probe_media


TRANSITIONS = {
    "none",
    "fade-black",
    "fade-white",
    "blur",
    "dark-dissolve",
}


def transition_settings(clip):

    effect = clip.get("transition", "none")

    if effect not in TRANSITIONS:
        raise ValueError("Unsupported transition.")

    duration = float(
        clip.get("transition_duration", 0.6)
    )

    if not math.isfinite(duration):
        raise ValueError("Invalid transition duration.")

    if not 0.1 <= duration <= 3:
        raise ValueError("Transition duration must be 0.1–3 seconds.")

    return effect, duration


def apply_boundary_transition(
    source,
    output,
    incoming=None,
    outgoing=None,
):

    source = Path(source)
    output = Path(output)

    info = probe_media(source)
    duration = float(info["duration"])

    if not info["has_video"] or duration <= 0:
        raise ValueError("Invalid transition source.")

    filters = []

    for direction, settings in [
        ("in", incoming),
        ("out", outgoing),
    ]:

        if not settings:
            continue

        effect, requested = settings

        if effect == "none":
            continue

        length = min(requested / 2, duration / 2)

        if length < 0.033:
            continue

        start = (
            0 if direction == "in"
            else duration - length
        )

        if effect in {"fade-black", "fade-white"}:

            color = (
                "white" if effect == "fade-white"
                else "black"
            )

            filters.append(
                f"fade=t={direction}:"
                f"st={start:.6f}:"
                f"d={length:.6f}:c={color}"
            )

        elif effect == "blur":

            end = start + length

            filters.append(
                "gblur=sigma=12:"
                f"enable='between(t,{start:.6f},{end:.6f})'"
            )

        elif effect == "dark-dissolve":

            filters.append(
                f"fade=t={direction}:"
                f"st={start:.6f}:"
                f"d={length:.6f}:c=0x101D35"
            )

    if not filters:
        import shutil
        shutil.copyfile(source, output)
        return probe_media(output)

    run_ffmpeg([
        "-protocol_whitelist", "file",
        "-i", source,
        "-map", "0:v:0",
        "-map", "0:a?",
        "-vf", ",".join(filters),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        output,
    ])

    return probe_media(output)
