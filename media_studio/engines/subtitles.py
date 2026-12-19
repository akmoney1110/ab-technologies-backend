import math
import re

from pathlib import Path


def timestamp(seconds, separator=","):

    seconds = float(seconds)

    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid subtitle timestamp.")

    milliseconds = round(seconds * 1000)

    hours, milliseconds = divmod(
        milliseconds, 3600000
    )

    minutes, milliseconds = divmod(
        milliseconds, 60000
    )

    seconds, milliseconds = divmod(
        milliseconds, 1000
    )

    return (
        f"{hours:02d}:{minutes:02d}:"
        f"{seconds:02d}{separator}"
        f"{milliseconds:03d}"
    )


def validate_captions(captions):

    if not isinstance(captions, list):
        raise ValueError("Captions must be a list.")

    if len(captions) > 20000:
        raise ValueError("Too many subtitle captions.")

    validated = []

    for caption in captions:

        start = float(caption["start"])
        end = float(caption["end"])

        text = str(caption["text"]).strip()

        text = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f]",
            "",
            text,
        )

        if not (
            math.isfinite(start)
            and math.isfinite(end)
            and 0 <= start < end <= 7200
        ):
            raise ValueError("Invalid caption timing.")

        if not text or len(text) > 2000:
            raise ValueError("Invalid caption text.")

        validated.append({
            "start": start,
            "end": end,
            "text": text,
        })

    validated.sort(
        key=lambda item: (
            item["start"],
            item["end"],
        )
    )

    for index, caption in enumerate(validated, 1):
        caption["id"] = index

    return validated


def create_srt(captions):

    blocks = []

    for caption in validate_captions(captions):

        start = timestamp(caption["start"])
        end = timestamp(caption["end"])

        blocks.append(
            f'{caption["id"]}\n'
            f'{start} --> {end}\n'
            f'{caption["text"]}'
        )

    return "\n\n".join(blocks) + "\n"


def create_vtt(captions):

    blocks = ["WEBVTT"]

    for caption in validate_captions(captions):

        start = timestamp(caption["start"], ".")
        end = timestamp(caption["end"], ".")

        blocks.append(
            f'{start} --> {end}\n'
            f'{caption["text"]}'
        )

    return "\n\n".join(blocks) + "\n"


def extract_segment(
    captions,
    start,
    end,
    speed=1,
):

    start = float(start)
    end = float(end)
    speed = float(speed)

    if not all(
        math.isfinite(value)
        for value in (start, end, speed)
    ):
        raise ValueError("Invalid segment settings.")

    if not (
        0 <= start < end <= 7200
        and 0.5 <= speed <= 2
    ):
        raise ValueError("Invalid segment settings.")

    result = []

    for caption in validate_captions(captions):

        left = max(start, caption["start"])
        right = min(end, caption["end"])

        if right <= left:
            continue

        result.append({
            "start": (left - start) / speed,
            "end": (right - start) / speed,
            "text": caption["text"],
        })

    return validate_captions(result)


def write_subtitles(
    captions,
    output,
    output_format="srt",
):

    output = Path(output)

    if output_format == "srt":
        content = create_srt(captions)

    elif output_format == "vtt":
        content = create_vtt(captions)

    else:
        raise ValueError("Unsupported subtitle format.")

    with output.open("x", encoding="utf-8") as file:
        output.chmod(0o600)
        file.write(content)

    return output
