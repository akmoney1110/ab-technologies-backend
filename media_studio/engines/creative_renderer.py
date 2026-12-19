from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

from .enhanced_editor import edit_video
from .creative_overlays import apply_overlays
from .branding import create_title_video
from .video_editor import merge_videos
from .probe import probe_media


def render_creative_video(
    source,
    output,
    options=None,
    overlays=None,
    intro=None,
    outro=None,
):
    output = Path(output)
    options = options or {}
    overlays = overlays or []

    if output.exists():
        raise FileExistsError("Output already exists.")

    with TemporaryDirectory(
        prefix="studio-render-",
        dir=output.parent,
    ) as temporary:

        folder = Path(temporary)

        edited = folder / "edited.mp4"

        edit_video(source, edited, options)

        main = edited

        if overlays:
            branded = folder / "branded.mp4"

            apply_overlays(
                edited,
                branded,
                overlays,
            )

            main = branded

        info = probe_media(main)

        segments = []

        if intro and intro.get("enabled"):

            opening = folder / "intro.mp4"

            create_title_video(
                opening,
                duration=float(intro.get("duration", 5)),
                title=intro.get("title", "Welcome"),
                organization=intro.get(
                    "organization",
                    "FIRST TECH ACADEMY",
                ),
                subtitle=intro.get("subtitle", ""),
                tagline=intro.get(
                    "tagline",
                    "Education. simplified.",
                ),
                primary=intro.get("primary", "#101D35"),
                secondary=intro.get("secondary", "#D5B36A"),
            )

            segments.append(opening)

        segments.append(main)

        if outro and outro.get("enabled"):

            closing = folder / "outro.mp4"

            create_title_video(
                closing,
                duration=float(outro.get("duration", 5)),
                title=outro.get(
                    "title", "Lesson Complete"
                ),
                organization=outro.get(
                    "organization",
                    "FIRST TECH ACADEMY",
                ),
                subtitle=outro.get("subtitle", ""),
                tagline=outro.get(
                    "tagline",
                    "Education. simplified.",
                ),
                primary=outro.get("primary", "#101D35"),
                secondary=outro.get("secondary", "#D5B36A"),
            )

            segments.append(closing)

        if len(segments) == 1:
            shutil.copyfile(main, output)

        else:
            merge_videos(
                segments,
                output,
                width=info["width"],
                height=info["height"],
                fps=30,
            )

    return probe_media(output)
