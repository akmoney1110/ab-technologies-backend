import math

from pathlib import Path
from tempfile import TemporaryDirectory

from .core import run_ffmpeg
from .probe import probe_media
from .professional_transitions import EFFECTS, render_transition
from .video_editor import merge_videos


LEGACY = {
    "fade-black": "film-fade",
    "fade-white": "soft-flash",
    "blur": "focus-shift",
    "dark-dissolve": "film-fade",
}


def render_motion_sequence(segments, clips, output):

    segments = [Path(p).resolve() for p in segments]
    output = Path(output).resolve()

    if not segments or len(segments) != len(clips):
        raise ValueError("Invalid sequence.")

    if output.exists():
        raise FileExistsError("Output already exists.")

    fps = 30

    infos = [probe_media(p) for p in segments]

    width = infos[0]["width"]
    height = infos[0]["height"]

    durations = [
        float(info["duration"])
        for info in infos
    ]

    boundaries = []

    for index, clip in enumerate(clips[:-1]):

        effect = clip.get("transition", "none")
        effect = LEGACY.get(effect, effect)

        if effect == "none":
            boundaries.append((effect, 0))
            continue

        if effect not in EFFECTS:
            raise ValueError("Unknown motion effect.")

        requested = float(
            clip.get("transition_duration", 0.6)
        )

        if not math.isfinite(requested):
            raise ValueError("Invalid transition duration.")

        half = min(
            requested / 2,
            durations[index] / 2,
            durations[index + 1] / 2,
        )

        half = math.floor(half * fps) / fps

        if half < 0.1:
            boundaries.append(("none", 0))
        else:
            boundaries.append((effect, half))

    with TemporaryDirectory(
        prefix="motion-sequence-",
        dir=output.parent,
    ) as temporary:

        folder = Path(temporary)

        pieces = []

        normalization = (
            f"scale={width}:{height}:"
            "force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
            "setsar=1,"
            f"fps={fps},format=yuv420p"
        )

        def extract(source, target, start, length):

            run_ffmpeg([
                "-protocol_whitelist", "file",
                "-ss", str(start),
                "-i", str(source),
                "-t", str(length),
                "-map", "0:v:0",
                "-vf", normalization,
                "-an",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "18",
                str(target),
            ])

        for index, source in enumerate(segments):

            incoming = (
                boundaries[index - 1][1]
                if index > 0 else 0
            )

            outgoing = (
                boundaries[index][1]
                if index < len(boundaries) else 0
            )

            body = durations[index] - incoming - outgoing

            if body >= 1 / fps:

                target = folder / f"body-{index}.mp4"

                extract(
                    source,
                    target,
                    incoming,
                    body,
                )

                pieces.append(target)

            if outgoing:

                effect = boundaries[index][0]

                transition = folder / f"motion-{index}.mp4"

                render_transition(
                    source,
                    segments[index + 1],
                    transition,
                    effect=effect,
                    duration=outgoing,
                    width=width,
                    height=height,
                    fps=fps,
                )

                stretched = folder / f"blend-{index}.mp4"

                run_ffmpeg([
                    "-protocol_whitelist", "file",
                    "-i", str(transition),
                    "-vf",
                    "setpts=2*PTS,"
                    "fps=30,"
                    "tpad=stop_mode=clone:stop_duration=0.1",
                    "-t", str(outgoing * 2),
                    "-an",
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "18",
                    "-pix_fmt", "yuv420p",
                    str(stretched),
                ])

                pieces.append(stretched)

        if not pieces:
            raise ValueError("Empty motion sequence.")

        manifest = folder / "motion.txt"

        manifest.write_text(
            "".join(
                f"file '{p.name}'\n"
                for p in pieces
            )
        )

        visual = folder / "visual.mp4"

        run_ffmpeg([
            "-f", "concat",
            "-safe", "1",
            "-protocol_whitelist", "file",
            "-i", str(manifest),
            "-an",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            str(visual),
        ])

        original = folder / "original-audio.mp4"

        merge_videos(
            segments,
            original,
            width=width,
            height=height,
            fps=fps,
        )

        duration = sum(durations)

        run_ffmpeg([
            "-protocol_whitelist", "file",
            "-i", str(visual),
            "-protocol_whitelist", "file",
            "-i", str(original),
            "-map", "0:v:0",
            "-map", "1:a:0?",
            "-vf",
            "tpad=stop_mode=clone:stop_duration=0.2",
            "-t", str(duration),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(output),
        ])

    return probe_media(output)
