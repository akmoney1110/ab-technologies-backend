import argparse
import json
import math
import os
from pathlib import Path

from faster_whisper import WhisperModel


MODELS = {
    "tiny",
    "base",
    "small",
    "medium",
}


def transcribe(
    source,
    model_name="base",
    language=None,
):

    source = Path(source).resolve()

    if not source.is_file():
        raise FileNotFoundError("Audio source unavailable.")

    if model_name not in MODELS:
        raise ValueError("Unsupported transcription model.")

    model = WhisperModel(
        model_name,
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        num_workers=1,
    )

    segments, info = model.transcribe(
        str(source),
        language=language,
        beam_size=5,
        vad_filter=True,
        word_timestamps=True,
        condition_on_previous_text=False,
    )

    captions = []

    for segment in segments:

        text = segment.text.strip()

        start = float(segment.start)
        end = float(segment.end)

        if not text:
            continue

        if not (
            math.isfinite(start)
            and math.isfinite(end)
            and end > start >= 0
        ):
            continue

        words = []

        for word in segment.words or []:

            if word.start is None or word.end is None:
                continue

            words.append({
                "text": word.word.strip(),
                "start": round(float(word.start), 3),
                "end": round(float(word.end), 3),
                "confidence": round(
                    float(word.probability), 4
                ),
            })

        captions.append({
            "id": len(captions) + 1,
            "start": round(start, 3),
            "end": round(end, 3),
            "text": text,
            "words": words,
        })

    return {
        "model": model_name,
        "language": info.language,
        "language_probability": float(
            info.language_probability
        ),
        "duration": float(info.duration),
        "caption_count": len(captions),
        "captions": captions,
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--model", default="base")
    parser.add_argument("--language", default=None)

    args = parser.parse_args()

    output = Path(args.output).resolve()

    if output.exists():
        raise FileExistsError("Output already exists.")

    result = transcribe(
        args.source,
        model_name=args.model,
        language=args.language,
    )

    with output.open("x", encoding="utf-8") as file:

        os.chmod(output, 0o600)

        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )

    print(
        "TRANSCRIPTION COMPLETE:",
        result["caption_count"],
        "captions"
    )


if __name__ == "__main__":
    main()
