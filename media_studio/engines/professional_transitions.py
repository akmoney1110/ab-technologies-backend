import math
from pathlib import Path

from .core import run_ffmpeg
from .probe import probe_media


EFFECTS = {
    "cinematic-dissolve": "fade",
    "slow-dissolve": "fadeslow",
    "film-fade": "fadeblack",
    "soft-flash": "fadewhite",
    "focus-shift": "hblur",

    "push-left": "slideleft",
    "push-right": "slideright",
    "push-up": "slideup",
    "push-down": "slidedown",

    "smooth-left": "smoothleft",
    "smooth-right": "smoothright",
    "smooth-up": "smoothup",
    "smooth-down": "smoothdown",

    "cinematic-zoom": "zoomin",

    "cover-left": "coverleft",
    "cover-right": "coverright",

    "reveal-left": "revealleft",
    "reveal-right": "revealright",

    "diagonal-sweep": "diagtl",
    "circular-reveal": "circleopen",
    "horizontal-opening": "horzopen",
    "vertical-opening": "vertopen",
}


def render_transition(
    outgoing,
    incoming,
    output,
    effect="cinematic-dissolve",
    duration=0.8,
    width=1920,
    height=1080,
    fps=30,
):
    outgoing = Path(outgoing).resolve()
    incoming = Path(incoming).resolve()
    output = Path(output).resolve()

    if effect not in EFFECTS:
        raise ValueError("Unsupported professional transition.")

    duration = float(duration)

    if not math.isfinite(duration) or not 0.1 <= duration <= 3:
        raise ValueError("Invalid transition duration.")

    if output.exists():
        raise FileExistsError("Output already exists.")

    if (
        not isinstance(width, int)
        or not isinstance(height, int)
        or not 2 <= width <= 4096
        or not 2 <= height <= 4096
        or width % 2
        or height % 2
        or width * height > 4096 * 2160
        or fps not in (24, 25, 30, 50, 60)
    ):
        raise ValueError("Invalid output dimensions.")

    first = probe_media(outgoing)
    second = probe_media(incoming)

    if not first["has_video"] or not second["has_video"]:
        raise ValueError("Two video sources are required.")

    duration = min(
        duration,
        float(first["duration"]),
        float(second["duration"]),
    )

    frames = int(duration * fps)

    if frames < 3:
        raise ValueError("Transition is too short.")

    duration = frames / fps

    start = max(
        0,
        float(first["duration"]) - duration,
    )

    normalization = (
        f"scale={width}:{height}:"
        "force_original_aspect_ratio=decrease:"
        "force_divisible_by=2,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1,"
        "format=yuv444p,"
        "setpts=PTS-STARTPTS,"
        f"fps={fps}"
    )

    filters = (
        f"[0:v:0]{normalization}[a];"
        f"[1:v:0]{normalization}[b];"
        f"[a][b]xfade="
        f"transition={EFFECTS[effect]}:"
        f"duration={duration:.8f}:"
        "offset=0,"
        "format=yuv420p[v]"
    )

    run_ffmpeg([
        "-filter_complex_threads", "2",

        "-protocol_whitelist", "file",
        "-ss", str(start),
        "-i", outgoing,

        "-protocol_whitelist", "file",
        "-i", incoming,

        "-filter_complex", filters,
        "-map", "[v]",

        "-frames:v", str(frames),

        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",

        "-an",
        "-movflags", "+faststart",

        output,
    ])

    return probe_media(output)
