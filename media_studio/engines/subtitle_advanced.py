import math

from .subtitles import validate_captions


def title_duration(page):
    page = page or {}

    return (
        float(page.get("duration", 5))
        if page.get("enabled")
        else 0.0
    )


def output_duration(options):

    clips = options.get("clips") or []

    if clips:
        duration = sum(
            (float(c["end"]) - float(c["start"]))
            / float(c.get("speed", 1))
            for c in clips
        )
    else:
        duration = (
            float(options["end"])
            - float(options["start"])
        )

    return (
        duration / float(options.get("speed", 1))
        + title_duration(options.get("intro"))
        + title_duration(options.get("outro"))
    )


def narration_captions(options):

    from .sequence_editor import audio_window

    tracks = options.get("subtitleTracks") or {}
    selected = options.get("subtitleAudioAsset", "")

    duration = output_duration(options)

    captions = []

    for track in options.get("audio_tracks", []):

        asset_id = str(track["asset_id"])

        if selected and asset_id != selected:
            continue

        cues = validate_captions(
            tracks.get(asset_id, [])
        )

        if not cues:
            continue

        if float(track.get("volume", 1)) <= 0:
            continue

        source_duration = float(
            track.get("subtitle_source_duration", 0)
        )

        if not math.isfinite(source_duration):
            raise ValueError("Invalid narration duration.")

        if source_duration <= 0:
            raise ValueError(
                "Narration source duration is unavailable."
            )

        offset = float(track.get("offset", 0))

        available = duration - offset

        if available <= 0:
            continue

        window = audio_window(
            track,
            source_duration,
            available,
        )

        source_start = float(window["source_start"])
        length = float(window["length"])

        source_end = source_start + length

        looping = bool(track.get("loop"))

        for cue in cues:

            if looping:
                first = max(
                    0,
                    math.floor(
                        (source_start - cue["end"])
                        / source_duration
                    ),
                )

                last = math.ceil(
                    source_end / source_duration
                )

            else:
                first, last = 0, 1

            for cycle in range(first, last):

                shift = cycle * source_duration

                left = max(
                    source_start,
                    cue["start"] + shift,
                )

                right = min(
                    source_end,
                    cue["end"] + shift,
                )

                if right <= left:
                    continue

                captions.append({
                    "start": offset + left - source_start,
                    "end": offset + right - source_start,
                    "text": cue["text"],
                })

                if len(captions) > 20000:
                    raise ValueError(
                        "Too many projected captions."
                    )

    return validate_captions(captions)


def resolve_captions(options, asset_id):

    if options.get("subtitleVisible", True) is False:
        return []

    mode = options.get("subtitleMode", "video")

    if mode == "narration":
        return narration_captions(options)

    from .subtitle_renderer import project_captions

    video = project_captions(options, asset_id)

    if mode == "both":
        return validate_captions(
            video + narration_captions(options)
        )

    return video
