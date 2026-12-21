import io
import os
import re
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings

from media_studio.services.educational_intelligence import (
    configuration,
)

from media_studio.engines.core import run_ffmpeg
from media_studio.engines.probe import probe_media


class NarrationError(Exception):
    pass


VOICES = {
    "Kore": "Firm and clear",
    "Charon": "Informative",
    "Puck": "Upbeat",
    "Aoede": "Conversational",
    "Orus": "Firm",
    "Leda": "Youthful",
    "Sulafat": "Warm",
    "Gacrux": "Mature",
    "Achird": "Friendly",
    "Schedar": "Even and composed",
}

STYLES = {
    "teacher": (
        "Speak like an experienced, patient teacher. "
        "Explain concepts clearly with natural pauses."
    ),
    "documentary": (
        "Use a composed professional documentary voice. "
        "Maintain clarity and measured pacing."
    ),
    "beginner": (
        "Speak slowly and clearly for a complete beginner. "
        "Emphasize important technical terms naturally."
    ),
    "professional": (
        "Use confident professional instructional delivery. "
        "Maintain precise technical pronunciation."
    ),
    "friendly": (
        "Use a warm, encouraging conversational voice. "
        "Avoid exaggerated excitement."
    ),
}


def narration_model():

    return getattr(
        settings,
        "MEDIA_STUDIO_GEMINI_TTS_MODEL",
        os.environ.get(
            "MEDIA_STUDIO_GEMINI_TTS_MODEL",
            "gemini-3.8-flash-tts",
        ),
    )



# FTA_TTS_RATE_LIMIT_V1

def _fta_tts_gate(model, cooldown=None):
    import time
    import fcntl
    import hashlib
    import math
    from media_studio.services.storage import storage_root

    folder = storage_root() / ".tts_rate_limits"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    identifier = hashlib.sha256(str(model).encode()).hexdigest()
    path = folder / (identifier + ".lock")

    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()

    while True:
        fd = os.open(
            path,
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
            0o600
        )

        with os.fdopen(fd, "r+") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)

            now = time.monotonic()
            previous = stream.read().strip().split()

            due = 0.0

            if len(previous) == 2 and previous[0] == boot:
                try:
                    due = float(previous[1])
                    if not math.isfinite(due):
                        due = 0.0
                except ValueError:
                    due = 0.0

            if cooldown is not None:
                deadline = max(due, now + cooldown)
            elif due <= now:
                deadline = now + 7.5
            else:
                deadline = None

            if deadline is not None:
                stream.seek(0)
                stream.truncate()
                stream.write(f"{boot} {deadline}")
                stream.flush()
                return

            delay = due - now

        time.sleep(max(0.1, delay))


def _fta_tts_generate(client, **kwargs):
    import re
    import logging

    logger = logging.getLogger(__name__)
    model = kwargs["model"]

    for attempt in range(5):
        _fta_tts_gate(model)

        try:
            return client.models.generate_content(**kwargs)

        except Exception as exc:
            response = getattr(exc, "response", None)

            status = (
                getattr(exc, "code", None)
                or getattr(exc, "status_code", None)
                or getattr(response, "status_code", None)
            )

            if str(status) != "429":
                raise

            message = str(exc)

            if (
                "per day" in message.lower()
                or "perday" in message.lower()
                or "daily quota" in message.lower()
            ):
                raise NarrationError(
                    "Daily Gemini TTS quota exhausted."
                ) from exc

            matches = re.findall(
                r"(?:retry\s+in\s+|retryDelay['\"]?\s*:\s*['\"]?)"
                r"(\d+(?:\.\d+)?)\s*s",
                message,
                flags=re.I
            )

            delays = [float(value) for value in matches]

            delay = max(
                20 * (2 ** attempt),
                max(delays, default=0) + 3
            )

            if delay > 300:
                raise NarrationError(
                    "Gemini requires a longer quota cooldown."
                ) from exc

            _fta_tts_gate(model, cooldown=delay)

            if attempt == 4:
                raise NarrationError(
                    "Gemini TTS quota remains exhausted after retries."
                ) from exc

            logger.warning(
                "Gemini TTS rate limit reached. "
                "Waiting %.1f seconds before retry %s/4.",
                delay,
                attempt + 1
            )


def generate_narration(
    output,
    text,
    voice="Charon",
    style="teacher",
    language="English",
    *,
    exact_text=False,
):

    from google import genai
    from google.genai import types

    text = str(text).strip()
    output = Path(output)

    if not text or len(text) > 10000:
        raise NarrationError(
            "Narration must contain 1 to 10000 characters."
        )

    if voice not in VOICES:
        raise NarrationError("Unsupported voice.")

    if style not in STYLES:
        raise NarrationError("Unsupported teaching style.")

    if output.exists():
        raise NarrationError("Output already exists.")

    key, _ = configuration()

    if not key:
        raise NarrationError("Gemini credentials missing.")

    prompt = f"""
Read the supplied narration exactly as written.

Language: {language}
Delivery instructions: {STYLES[style]}

Use natural pronunciation and appropriate pauses.
Do not add introductions, explanations or commentary.
Do not read the delivery instructions aloud.

NARRATION:

{text}
"""

    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            timeout=180000,
        ),
    )

    try:

        response = _fta_tts_generate(client,
            model=narration_model(),
            contents=text if exact_text else prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=(
                            types.PrebuiltVoiceConfig(
                                voice_name=voice
                            )
                        )
                    )
                ),
            ),
        )

        audio = None
        mime = ""

        for candidate in response.candidates or []:

            if not candidate.content:
                continue

            for part in candidate.content.parts or []:

                inline = part.inline_data

                if (
                    inline
                    and inline.data
                    and (inline.mime_type or "").startswith(
                        "audio/"
                    )
                ):

                    audio = inline.data
                    mime = inline.mime_type
                    break

            if audio:
                break

        if not audio:
            raise NarrationError(
                "The model returned no audio."
            )

        if len(audio) > 100_000_000:
            raise NarrationError(
                "Generated audio exceeds size limit."
            )

        with TemporaryDirectory(
            prefix="fta-narration-"
        ) as temp:

            raw = Path(temp) / "speech.wav"

            if audio.startswith(b"RIFF"):

                raw.write_bytes(audio)

            else:

                if not mime.lower().startswith(
                    ("audio/l16", "audio/pcm")
                ):
                    raise NarrationError(
                        "Unsupported generated audio format."
                    )

                rate_match = re.search(
                    r"rate=(\d+)", mime
                )

                rate = (
                    int(rate_match.group(1))
                    if rate_match else 24000
                )

                if not 8000 <= rate <= 96000:
                    raise NarrationError(
                        "Unsupported sample rate."
                    )

                if len(audio) % 2:
                    raise NarrationError(
                        "Invalid PCM audio length."
                    )

                with wave.open(str(raw), "wb") as wav:

                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(rate)
                    wav.writeframes(audio)

            run_ffmpeg([
                "-i", raw,
                "-vn",
                "-af",
                "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ar", "48000",
                "-ac", "1",
                "-c:a", "aac",
                "-b:a", "192k",
                "-f", "ipod",
                output,
            ])

        os.chmod(output, 0o600)

        result = probe_media(output)

        if (
            not result["has_audio"]
            or result["duration"] <= 0
        ):
            raise NarrationError(
                "Invalid generated narration."
            )

        result.update({
            "voice": voice,
            "style": style,
            "language": language,
            "model": narration_model(),
        })

        return result

    except NarrationError:

        output.unlink(missing_ok=True)
        raise

    except Exception as exc:

        output.unlink(missing_ok=True)

        raise NarrationError(
            "Voice generation failed. Check TTS model "
            "availability, supported voices and API quota."
        ) from exc

    finally:

        client.close()
