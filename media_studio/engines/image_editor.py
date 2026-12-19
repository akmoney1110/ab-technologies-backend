import math
from pathlib import Path

from PIL import (
    Image,
    ImageOps,
    ImageEnhance,
    ImageFilter,
    ImageColor,
)

MAX_PIXELS = 16000000
MAX_DIMENSION = 4096

FORMATS = {
    "png": "PNG",
    "jpeg": "JPEG",
    "webp": "WEBP",
}

FILTERS = {
    "original",
    "grayscale",
    "sepia",
    "vivid",
    "cinematic",
    "warm",
    "cool",
    "soft",
    "monochrome",
    "high-contrast",
    "negative",
}


def number(value, minimum, maximum):
    value = float(value)

    if not math.isfinite(value):
        raise ValueError("Invalid numeric value.")

    if not minimum <= value <= maximum:
        raise ValueError("Value outside supported range.")

    return value


def dimensions(width, height):
    width = int(number(width, 1, MAX_DIMENSION))
    height = int(number(height, 1, MAX_DIMENSION))

    if width * height > MAX_PIXELS:
        raise ValueError("Image dimensions exceed limit.")

    return width, height


def load_image(source):
    with Image.open(source) as original:

        if original.format not in FORMATS.values():
            raise ValueError("Unsupported image format.")

        if original.width * original.height > MAX_PIXELS:
            raise ValueError("Image exceeds pixel limit.")

        return ImageOps.exif_transpose(
            original
        ).convert("RGBA")


def tint(image, color, strength):
    return Image.blend(
        image,
        Image.new("RGB", image.size, color),
        strength,
    )


def apply_filter(image, name):
    if name not in FILTERS:
        raise ValueError("Unsupported image filter.")

    if name == "original":
        return image

    if name == "grayscale":
        return ImageOps.grayscale(image).convert("RGB")

    if name == "sepia":
        return ImageOps.colorize(
            ImageOps.grayscale(image),
            "#302015",
            "#F5DEB3",
        )

    if name == "vivid":
        image = ImageEnhance.Color(image).enhance(1.5)
        return ImageEnhance.Contrast(image).enhance(1.12)

    if name == "cinematic":
        image = ImageEnhance.Color(image).enhance(.75)
        image = ImageEnhance.Contrast(image).enhance(1.2)
        return tint(image, "#17354C", .08)

    if name == "warm":
        return tint(image, "#FFBD75", .12)

    if name == "cool":
        return tint(image, "#85BFFF", .12)

    if name == "soft":
        image = ImageEnhance.Contrast(image).enhance(.85)
        return ImageEnhance.Brightness(image).enhance(1.08)

    if name == "monochrome":
        image = ImageOps.grayscale(image)
        return ImageOps.autocontrast(image).convert("RGB")

    if name == "high-contrast":
        return ImageEnhance.Contrast(image).enhance(1.6)

    if name == "negative":
        return ImageOps.invert(image)

    return image


def edit_image(source, output, options=None):
    options = dict(options or {})
    source = Path(source)
    output = Path(output)

    if output.exists():
        raise ValueError("Output already exists.")

    image = load_image(source)

    original_width, original_height = image.size
    original_size = source.stat().st_size

    crop = options.get("crop")

    if crop:
        x = number(crop.get("x", 0), 0, 1)
        y = number(crop.get("y", 0), 0, 1)
        w = number(crop.get("width", 1), .01, 1)
        h = number(crop.get("height", 1), .01, 1)

        if x + w > 1.000001 or y + h > 1.000001:
            raise ValueError("Crop exceeds image boundaries.")

        left = round(x * image.width)
        top = round(y * image.height)
        right = round((x + w) * image.width)
        bottom = round((y + h) * image.height)

        if right <= left or bottom <= top:
            raise ValueError("Crop is too small.")

        image = image.crop((left, top, right, bottom))

    if options.get("flip_horizontal"):
        image = ImageOps.mirror(image)

    if options.get("flip_vertical"):
        image = ImageOps.flip(image)

    rotation = number(options.get("rotation", 0), -360, 360)

    if rotation:
        radians = math.radians(rotation)

        estimated_width = math.ceil(
            abs(image.width * math.cos(radians)) +
            abs(image.height * math.sin(radians))
        )

        estimated_height = math.ceil(
            abs(image.width * math.sin(radians)) +
            abs(image.height * math.cos(radians))
        )

        if estimated_width * estimated_height > MAX_PIXELS:
            raise ValueError("Rotated image exceeds pixel limit.")

        image = image.rotate(
            -rotation,
            expand=True,
            resample=Image.Resampling.BICUBIC,
            fillcolor=(0, 0, 0, 0),
        )

    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image exceeds pixel limit.")

    alpha = image.getchannel("A")
    rgb = image.convert("RGB")

    rgb = ImageEnhance.Brightness(rgb).enhance(
        number(options.get("brightness", 1), 0, 3)
    )

    rgb = ImageEnhance.Contrast(rgb).enhance(
        number(options.get("contrast", 1), 0, 3)
    )

    rgb = ImageEnhance.Color(rgb).enhance(
        number(options.get("saturation", 1), 0, 3)
    )

    rgb = ImageEnhance.Sharpness(rgb).enhance(
        number(options.get("sharpness", 1), 0, 4)
    )

    exposure = number(options.get("exposure", 0), -2, 2)

    if exposure:
        rgb = ImageEnhance.Brightness(rgb).enhance(
            2 ** exposure
        )

    warmth = number(options.get("warmth", 0), -1, 1)

    if warmth:
        rgb = tint(
            rgb,
            "#FFB366" if warmth > 0 else "#80B8FF",
            abs(warmth) * .2,
        )

    rgb = apply_filter(
        rgb,
        options.get("filter", "original"),
    )

    blur = number(options.get("blur", 0), 0, 30)

    image = rgb.convert("RGBA")
    image.putalpha(alpha)

    if blur:
        image = image.filter(
            ImageFilter.GaussianBlur(blur)
        )

    opacity = number(options.get("opacity", 1), 0, 1)

    if opacity != 1:
        image.putalpha(
            image.getchannel("A").point(
                lambda value: round(value * opacity)
            )
        )

    width = options.get("width")
    height = options.get("height")

    if width is not None or height is not None:

        if width is None:
            width = round(
                image.width * float(height) / image.height
            )

        if height is None:
            height = round(
                image.height * float(width) / image.width
            )

        width, height = dimensions(width, height)

        mode = options.get("resize_mode", "contain")

        if mode == "stretch":
            image = image.resize(
                (width, height),
                Image.Resampling.LANCZOS,
            )

        elif mode == "cover":
            image = ImageOps.fit(
                image,
                (width, height),
                Image.Resampling.LANCZOS,
            )

        elif mode == "contain":
            image = ImageOps.contain(
                image,
                (width, height),
                Image.Resampling.LANCZOS,
            )

            canvas = Image.new(
                "RGBA",
                (width, height),
                (0, 0, 0, 0),
            )

            canvas.alpha_composite(
                image,
                (
                    (width - image.width) // 2,
                    (height - image.height) // 2,
                ),
            )

            image = canvas

        else:
            raise ValueError("Invalid resize mode.")

    dimensions(*image.size)

    background = options.get("background")

    if background:
        color = ImageColor.getcolor(background, "RGBA")
        canvas = Image.new("RGBA", image.size, color)
        canvas.alpha_composite(image)
        image = canvas

    output_format = options.get("format", "png")

    if output_format not in FORMATS:
        raise ValueError("Unsupported output format.")

    quality = int(number(
        options.get("quality", 95),
        10,
        100,
    ))

    save_options = {}

    if output_format == "jpeg":
        canvas = Image.new("RGB", image.size, "#FFFFFF")

        canvas.paste(
            image,
            (0, 0),
            image.getchannel("A"),
        )

        image = canvas

        save_options = {
            "quality": quality,
            "optimize": True,
            "subsampling": 0,
        }

    elif output_format == "webp":
        save_options = {
            "quality": quality,
            "method": 4,
            "lossless": bool(options.get("lossless", False)),
        }

    elif output_format == "png":
        save_options = {
            "compress_level": 6,
        }

    try:
        with output.open("xb") as handle:
            image.save(
                handle,
                format=FORMATS[output_format],
                **save_options,
            )

        output.chmod(0o600)

    except Exception:
        output.unlink(missing_ok=True)
        raise

    output_size = output.stat().st_size

    return {
        "width": image.width,
        "height": image.height,
        "original_width": original_width,
        "original_height": original_height,
        "format": output_format,
        "file_size": output_size,
        "original_size": original_size,
        "has_transparency": (
            image.mode == "RGBA" and
            image.getchannel("A").getextrema()[0] < 255
        ),
        "space_saved_percent": round(
            (1 - output_size / max(original_size, 1)) * 100,
            2,
        ),
    }
