import math
import shutil

from pathlib import Path
from tempfile import TemporaryDirectory

from .core import run_ffmpeg
from .probe import probe_media
from .enhanced_editor import edit_video
from .video_editor import merge_videos


def finite(value, minimum, maximum):
    value = float(value)

    if not math.isfinite(value):
        raise ValueError("Invalid numeric value.")

    if not minimum <= value <= maximum:
        raise ValueError("Value exceeds allowed range.")

    return value


def render_sequence(clips, output):

    if not 1 <= len(clips) <= 30:
        raise ValueError("Select between 1 and 30 clips.")

    output = Path(output)

    if output.exists():
        raise FileExistsError("Output already exists.")

    with TemporaryDirectory(
        prefix="sequence-",
        dir=output.parent,
    ) as temporary:

        folder = Path(temporary)
        segments = []

        for index, clip in enumerate(clips):

            source = Path(clip["path"])
            info = probe_media(source)

            if not info["has_video"]:
                raise ValueError("Invalid video clip.")

            start = finite(
                clip.get("start", 0),
                0,
                info["duration"],
            )

            end = finite(
                clip.get("end", info["duration"]),
                0,
                info["duration"],
            )

            if end <= start:
                raise ValueError("Invalid clip duration.")

            segment = folder / f"clip-{index:03d}.mp4"

            edit_video(
                source,
                segment,
                {
                    "start": start,
                    "end": end,
                    "speed": clip.get("speed", 1),
                    "volume": clip.get("volume", 1),
                    "mute": clip.get("mute", False),
                },
            )

            segments.append(segment)

        # PROFESSIONAL_MOTION_SEQUENCE_V1

        from .professional_transitions import EFFECTS
        from .motion_sequence import render_motion_sequence

        if any(
            clip.get("transition") in EFFECTS
            for clip in clips[:-1]
        ):
            return render_motion_sequence(
                segments,
                clips,
                output,
            )

        # SEQUENCE_TRANSITIONS_V1

        from .transitions import (
            transition_settings,
            apply_boundary_transition,
        )

        settings = [
            transition_settings(clip)
            for clip in clips
        ]

        if any(
            effect != "none"
            for effect, _ in settings[:-1]
        ):

            processed = []

            for index, segment in enumerate(segments):

                incoming = (
                    settings[index - 1]
                    if index > 0 else None
                )

                outgoing = (
                    settings[index]
                    if index < len(segments) - 1
                    else None
                )

                target = folder / f"transition-{index:03d}.mp4"

                apply_boundary_transition(
                    segment,
                    target,
                    incoming=incoming,
                    outgoing=outgoing,
                )

                processed.append(target)

            segments = processed

        if len(segments) == 1:
            shutil.copyfile(segments[0], output)

        else:
            first = probe_media(segments[0])

            merge_videos(
                segments,
                output,
                width=first["width"],
                height=first["height"],
                fps=30,
            )

    return probe_media(output)



def audio_window(track, audio_duration, available):

    audio_duration = finite(
        audio_duration, 0.001, 7200
    )

    available = finite(
        available, 0.001, 7200
    )

    source_start = finite(
        track.get("source_start", 0),
        0, 7200,
    )

    looping = bool(track.get("loop"))

    if not looping and source_start >= audio_duration:
        raise ValueError("Audio source starts outside recording.")

    length = (
        available
        if looping
        else min(
            available,
            audio_duration - source_start,
        )
    )

    requested = track.get("play_duration")

    if requested is not None:
        length = min(
            length,
            finite(requested, 0.001, 7200),
        )

    if length < 0.001:
        raise ValueError("Audio window is empty.")

    envelope = track.get("envelope_duration")

    if envelope is None:
        envelope = source_start + length
    else:
        envelope = finite(envelope, 0.001, 7200)

    if source_start + length > envelope + 0.001:
        raise ValueError("Audio window exceeds its envelope.")

    fade_in = finite(
        track.get("fade_in", 0),
        0, envelope,
    )

    fade_out = finite(
        track.get("fade_out", 0),
        0, envelope,
    )

    if fade_in + fade_out > envelope + 0.001:
        raise ValueError("Audio fades overlap.")

    return {
        "source_start": source_start,
        "length": length,
        "envelope": envelope,
        "fade_in": fade_in,
        "fade_out": fade_out,
    }


def mix_audio(
    source,
    output,
    tracks,
    original_volume=1,
):

    source = Path(source)
    output = Path(output)

    info = probe_media(source)
    duration = info["duration"]

    original_volume = finite(
        original_volume, 0, 2
    )

    if len(tracks) > 5:
        raise ValueError("Maximum five additional audio tracks.")

    args = [
        "-protocol_whitelist", "file",
        "-i", str(source),
    ]

    filters = []
    labels = []

    if info["has_audio"]:

        filters.append(
            "[0:a:0]"
            "aresample=48000,"
            f"volume={original_volume},"
            "apad,"
            f"atrim=duration={duration}"
            "[original]"
        )

        labels.append("[original]")

    for index, track in enumerate(tracks, start=1):

        audio_path = Path(track["path"])
        audio_info = probe_media(audio_path)

        if not audio_info["has_audio"]:
            raise ValueError("Invalid audio source.")

        volume = finite(
            track.get("volume", 0.3),
            0, 2,
        )

        offset = finite(
            track.get("offset", 0),
            0, duration,
        )

        available = duration - offset

        if available <= 0:
            raise ValueError("Audio starts after the video ends.")

        window = audio_window(
            track,
            audio_info["duration"],
            available,
        )

        length = window["length"]
        source_start = window["source_start"]
        envelope = window["envelope"]
        fade_in = window["fade_in"]
        fade_out = window["fade_out"]

        if track.get("loop"):
            args.extend(["-stream_loop", "-1"])

        args.extend([
            "-protocol_whitelist", "file",
            "-i", str(audio_path),
        ])

        chain = [
            "aresample=48000",
            "aformat=channel_layouts=stereo",
            "asetpts=PTS-STARTPTS",
            f"atrim=duration={source_start + length}",
            f"volume={volume}",
        ]

        if fade_in:
            chain.append(
                f"afade=t=in:st=0:d={fade_in}"
            )

        if fade_out:
            chain.append(
                f"afade=t=out:"
                f"st={envelope-fade_out}:d={fade_out}"
            )

        chain.extend([
            f"atrim=start={source_start}:duration={length}",
            "asetpts=PTS-STARTPTS",
        ])

        chain.extend([
            f"adelay={int(offset*1000)}:all=1",
            "apad",
            f"atrim=duration={duration}",
        ])

        label = f"[audio{index}]"

        filters.append(
            f"[{index}:a:0]"
            + ",".join(chain)
            + label
        )

        labels.append(label)

    if not labels:
        shutil.copyfile(source, output)
        return probe_media(output)

    filters.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:"
          "duration=longest:normalize=0,"
          "alimiter=limit=0.95,"
        + f"atrim=duration={duration}[mixed]"
    )

    args.extend([
        "-filter_complex", ";".join(filters),
        "-map", "0:v:0",
        "-map", "[mixed]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-ar", "48000",
        "-ac", "2",
        "-b:a", "192k",
        "-t", str(duration),
        "-movflags", "+faststart",
        str(output),
    ])

    run_ffmpeg(args)

    return probe_media(output)
