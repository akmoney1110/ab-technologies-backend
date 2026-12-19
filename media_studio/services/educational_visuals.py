import io
import os

from pathlib import Path

from PIL import Image, ImageOps
from django.conf import settings

from media_studio.services.educational_intelligence import (
    configuration,
)


class EducationalVisualError(Exception):
    pass


def image_model():

    return getattr(
        settings,
        "MEDIA_STUDIO_GEMINI_IMAGE_MODEL",
        os.environ.get(
            "MEDIA_STUDIO_GEMINI_IMAGE_MODEL",
            "gemini-3.1-flash-image",
        ),
    )


def visual_prompt(
    lesson_title,
    scene_title,
    visual_direction,
    curriculum=None,
):

    return f"""
Create a premium educational illustration for
First Tech Academy.

Lesson: {lesson_title}
Scene: {scene_title}
Curriculum: {curriculum or {}}

VISUAL DIRECTION:
{visual_direction}

PRODUCTION REQUIREMENTS:

- Landscape composition, 16:9.
- Extremely realistic technical visualization.
- Accurate hardware components and connections.
- Premium product photography or realistic 3D rendering.
- Deep navy and restrained calm gold accents.
- Clean, professional educational composition.
- No human presenters, faces or unnecessary people.
- No fictional hardware components.
- No unnecessary decorative objects.
- Avoid generated lettering, logos and watermarks.
- Leave sufficient space for editable educational labels.
- Make the subject immediately understandable.
- Prioritize educational accuracy over artistic effects.

Return an image, not a written explanation.
"""


def generate_visual(
    output,
    lesson_title,
    scene_title,
    visual_direction,
    curriculum=None,
):

    from google import genai
    from google.genai import types

    key, _ = configuration()

    if not key:
        raise EducationalVisualError(
            "Gemini credentials are missing."
        )

    output = Path(output)

    if output.exists():
        raise EducationalVisualError(
            "Output already exists."
        )

    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            timeout=180000,
        ),
    )

    try:

        response = client.models.generate_content(
            model=image_model(),
            contents=visual_prompt(
                lesson_title,
                scene_title,
                visual_direction,
                curriculum,
            ),
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio="16:9",
                ),
            ),
        )

        for candidate in response.candidates or []:

            content = candidate.content

            if not content:
                continue

            for part in content.parts or []:

                inline = part.inline_data

                if not inline:
                    continue

                if not (inline.mime_type or "").startswith(
                    "image/"
                ):
                    continue

                data = inline.data

                if not data or len(data) > 30_000_000:
                    continue

                with Image.open(io.BytesIO(data)) as source:

                    if source.width * source.height > 16_000_000:
                        raise EducationalVisualError(
                            "Generated image is too large."
                        )

                    image = ImageOps.exif_transpose(
                        source
                    ).convert("RGB")

                    image.thumbnail((4096, 4096))

                    with output.open("xb") as destination:
                        image.save(
                            destination,
                            format="PNG",
                            optimize=True,
                        )

                    os.chmod(output, 0o600)

                    return {
                        "width": image.width,
                        "height": image.height,
                        "format": "png",
                        "file_size": output.stat().st_size,
                        "model": image_model(),
                        "generated": True,
                    }

        raise EducationalVisualError(
            "The model did not return an image."
        )

    except EducationalVisualError:
        raise

    except Exception as exc:

        raise EducationalVisualError(
            "Image generation failed. "
            "Check model availability, API access and quota."
        ) from exc

    finally:
        client.close()
