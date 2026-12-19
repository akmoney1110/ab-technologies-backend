import shutil
import yt_dlp


class YouTubeProviderError(Exception):
    pass


def inspect_youtube(video_id):

    url = (
        "https://www.youtube.com/watch?v="
        + video_id
    )

    options = {
        "quiet": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 2,
        "cachedir": False,
    }

    node = shutil.which("node")

    if node:
        options["js_runtimes"] = {
            "node": {"path": node}
        }

    try:
        with yt_dlp.YoutubeDL(options) as engine:
            info = engine.extract_info(
                url,
                download=False,
            )

    except Exception as exc:
        raise YouTubeProviderError(
            "Unable to retrieve video information."
        ) from exc

    formats = info.get("formats") or []

    resolutions = sorted({
        item["height"]
        for item in formats
        if item.get("height")
        and item.get("vcodec") != "none"
        and not item.get("has_drm")
    })

    languages = sorted({
        item["language"]
        for item in formats
        if item.get("language")
        and item.get("acodec") != "none"
    })

    return {
        "provider": "youtube",
        "video_id": video_id,
        "title": info.get("title"),
        "uploader": info.get("uploader"),
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "license": info.get("license"),
        "resolutions": resolutions,
        "languages": languages,
        "source_url": url,
        "embed_url": (
            "https://www.youtube-nocookie.com/embed/"
            + video_id
        ),
        "download_supported": True,
        "upload_supported": True,
    }
