import json

from pathlib import Path
from django.conf import settings

from .direct import DirectMediaProvider
from media_studio.engines.downloader import DownloadError


def retrieve_authorized_video(
    video_id,
    destination,
    progress=None,
):

    registry = (
        Path(settings.MEDIA_STUDIO_ROOT)
        / "authorized_sources.json"
    )

    if not registry.exists():
        raise DownloadError(
            "Authorized source registry unavailable."
        )

    sources = json.loads(registry.read_text())
    source = sources.get(video_id)

    if not source or not source.get("source_url"):
        raise DownloadError(
            "No authorized downloadable file is registered "
            "for this video."
        )

    return DirectMediaProvider.download(
        source["source_url"],
        destination,
        progress=progress,
    )
