from .registry import inspect_source
from .direct import DirectMediaProvider
from .youtube_download import retrieve_youtube

from media_studio.engines.downloader import DownloadError


def retrieve_media(
    url,
    destination,
    progress=None,
    quality=1080,
    output_format="mp4",
):
    source = inspect_source(url)

    if source["provider"] == "direct":
        return DirectMediaProvider.download(
            source["source_url"],
            destination,
            progress=progress,
        )

    if source["provider"] == "youtube":
        return retrieve_youtube(
            source["video_id"],
            destination,
            progress=progress,
            quality=quality,
            output_format=output_format,
        )

    raise DownloadError("Unsupported media provider.")
