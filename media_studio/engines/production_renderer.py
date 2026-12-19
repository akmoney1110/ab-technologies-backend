import shutil

from pathlib import Path
from tempfile import TemporaryDirectory

from .sequence_editor import render_sequence, mix_audio
from .creative_renderer import render_creative_video
from .subtitle_renderer import burn_subtitles
from .probe import probe_media


def render_production(
    source,
    output,
    options=None,
    clips=None,
    overlays=None,
    intro=None,
    outro=None,
    audio_tracks=None,
    original_volume=1,
    captions=None,
    subtitle_style=None,
):

    output = Path(output)

    if output.exists():
        raise FileExistsError("Output already exists.")

    options = dict(options or {})

    with TemporaryDirectory(
        prefix="production-",
        dir=output.parent,
    ) as temporary:

        folder = Path(temporary)

        main = Path(source)

        if clips:

            sequence = folder / "sequence.mp4"

            render_sequence(clips, sequence)

            main = sequence

            options.pop("start", None)
            options.pop("end", None)

        creative = folder / "creative.mp4"

        render_creative_video(
            main,
            creative,
            options=options,
            overlays=overlays,
            intro=intro,
            outro=outro,
        )

        final_media = creative

        if audio_tracks or original_volume != 1:

            mixed = folder / "mixed.mp4"

            mix_audio(
                creative,
                mixed,
                audio_tracks or [],
                original_volume=original_volume,
            )

            final_media = mixed

        # PERMANENT_SUBTITLE_RENDER_V1

        if captions:

            burn_subtitles(
                final_media,
                output,
                captions,
                subtitle_style,
            )

        else:

            shutil.copyfile(final_media, output)

    return probe_media(output)
