import argparse
import json
import math
import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")

from PIL import (
    Image,
    ImageOps,
    ImageEnhance,
    ImageFilter,
    ImageColor,
)

MAX_PIXELS = 16000000
MAX_DIMENSION = 4096


def load_image(source):

    with Image.open(source) as image:

        if image.format not in ("PNG", "JPEG", "WEBP"):
            raise ValueError("Unsupported image format.")

        if image.width * image.height > MAX_PIXELS:
            raise ValueError("Image exceeds pixel limit.")

        return ImageOps.exif_transpose(
            image
        ).convert("RGBA")


def remove_background(image):

    from rembg import remove, new_session

    session = new_session(
        "u2net",
        providers=["CPUExecutionProvider"],
    )

    result = remove(
        image,
        session=session,
        alpha_matting=False,
        post_process_mask=True,
    )

    return result.convert("RGBA")


def replace_background(image, color):

    background = Image.new(
        "RGBA",
        image.size,
        ImageColor.getcolor(color, "RGBA"),
    )

    background.alpha_composite(image)

    return background


def enhance_image(image, strength=1):

    strength = float(strength)

    if not math.isfinite(strength) or not 0 <= strength <= 2:
        raise ValueError("Invalid enhancement strength.")

    alpha = image.getchannel("A")

    original = image.convert("RGB")

    enhanced = ImageOps.autocontrast(
        original,
        cutoff=1,
    )

    enhanced = ImageEnhance.Color(
        enhanced
    ).enhance(1.12)

    enhanced = ImageEnhance.Contrast(
        enhanced
    ).enhance(1.08)

    enhanced = ImageEnhance.Sharpness(
        enhanced
    ).enhance(1.25)

    if strength <= 1:
        result = Image.blend(
            original,
            enhanced,
            strength,
        )
    else:
        result = ImageEnhance.Contrast(
            enhanced
        ).enhance(1 + (strength - 1) * .15)

    result = result.convert("RGBA")

    result.putalpha(alpha)

    return result


def upscale_image(image, scale=2):

    scale = int(scale)

    if scale not in (2, 3, 4):
        raise ValueError("Unsupported upscale factor.")

    width = image.width * scale
    height = image.height * scale

    if (
        width > MAX_DIMENSION or
        height > MAX_DIMENSION or
        width * height > MAX_PIXELS
    ):
        raise ValueError(
            "Upscaled image exceeds supported dimensions."
        )

    result = image.resize(
        (width, height),
        Image.Resampling.LANCZOS,
    )

    alpha = result.getchannel("A")

    rgb = result.convert("RGB").filter(
        ImageFilter.UnsharpMask(
            radius=1.4,
            percent=110,
            threshold=3,
        )
    )

    result = rgb.convert("RGBA")
    result.putalpha(alpha)

    return result


def process_image(source, output, operation, options):

    source = Path(source)
    output = Path(output)

    if output.exists():
        raise ValueError("Output already exists.")

    image = load_image(source)

    original_width, original_height = image.size

    if operation == "remove-background":

        image = remove_background(image)

    elif operation == "replace-background":

        image = remove_background(image)

        image = replace_background(
            image,
            options.get("background", "#101D35"),
        )

    elif operation == "enhance":

        image = enhance_image(
            image,
            options.get("strength", 1),
        )

    elif operation == "upscale":

        image = upscale_image(
            image,
            options.get("scale", 2),
        )

    else:

        raise ValueError("Unsupported image operation.")

    if (
        image.width > MAX_DIMENSION or
        image.height > MAX_DIMENSION or
        image.width * image.height > MAX_PIXELS
    ):
        raise ValueError("Output exceeds supported dimensions.")

    try:

        with output.open("xb") as handle:

            image.save(
                handle,
                format="PNG",
                compress_level=6,
            )

        output.chmod(0o600)

    except Exception:

        output.unlink(missing_ok=True)

        raise

    return {
        "operation": operation,
        "width": image.width,
        "height": image.height,
        "original_width": original_width,
        "original_height": original_height,
        "file_size": output.stat().st_size,
        "has_transparency": (
            image.getchannel("A").getextrema()[0] < 255
        ),
        "format": "png",
        "engine": (
            "u2net"
            if operation in (
                "remove-background",
                "replace-background",
            )
            else "pillow"
        ),
    }


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("source")
    parser.add_argument("output")

    parser.add_argument(
        "--operation",
        required=True,
        choices=[
            "remove-background",
            "replace-background",
            "enhance",
            "upscale",
        ],
    )

    parser.add_argument(
        "--options",
        default="{}",
    )

    args = parser.parse_args()

    result = process_image(
        args.source,
        args.output,
        args.operation,
        json.loads(args.options),
    )

    print(json.dumps(result))
