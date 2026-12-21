"""Word evidence adapter around the existing private faster-whisper worker.

Runs only in a dedicated subprocess, preserving the installed model, device,
cache and decoding configuration. The shared transcription worker is unchanged.
"""
import argparse
import inspect
import json
import math
import os
from pathlib import Path
import runpy
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("legacy_worker")
    parser.add_argument("audio")
    parser.add_argument("output")
    parser.add_argument("--model", required=True)
    parser.add_argument("--language")
    args = parser.parse_args()
    from faster_whisper import WhisperModel

    original = WhisperModel.transcribe
    if "word_timestamps" not in inspect.signature(original).parameters:
        raise RuntimeError("Installed transcription engine lacks word timestamps.")
    captured = []

    def transcribe_with_words(self, *positional, **keywords):
        # Keep every existing caller option except this explicit evidence switch.
        bound = inspect.signature(original).bind(self, *positional, **keywords)
        bound.arguments["word_timestamps"] = True
        segments, info = original(*bound.args, **bound.kwargs)

        def collect():
            for segment in segments:
                for word in segment.words or ():
                    start, end = float(word.start), float(word.end)
                    probability = getattr(word, "probability", None)
                    if probability is not None:
                        probability = float(probability)
                        if not math.isfinite(probability):
                            probability = None
                    if not math.isfinite(start) or not math.isfinite(end):
                        raise ValueError("Invalid word timestamps.")
                    captured.append({
                        "start": start, "end": end,
                        "text": str(word.word),
                        "probability": probability,
                    })
                yield segment
        return collect(), info

    WhisperModel.transcribe = transcribe_with_words
    original_argv = sys.argv
    try:
        sys.argv = [args.legacy_worker, args.audio, args.output, "--model", args.model]
        if args.language:
            sys.argv += ["--language", args.language]
        try:
            runpy.run_path(args.legacy_worker, run_name="__main__")
        except SystemExit as exc:
            if exc.code not in (0, None):
                raise
    finally:
        WhisperModel.transcribe = original
        sys.argv = original_argv

    output = Path(args.output)
    if not captured or not output.is_file() or output.stat().st_size > 50 * 1024 * 1024:
        raise RuntimeError("No valid word evidence was produced.")
    result = json.loads(output.read_text())
    result["words"] = captured
    fd, name = tempfile.mkstemp(dir=output.parent, prefix=".word-evidence-")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(result, stream, ensure_ascii=False, allow_nan=False)
        os.replace(name, output)
    finally:
        Path(name).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
