import re

from urllib.parse import urlsplit, parse_qs

from media_studio.engines.downloader import validate_source


YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
}

VIDEO_ID_PATTERN = re.compile(
    r"^[A-Za-z0-9_-]{11}$"
)


def inspect_source(url):

    parsed = urlsplit(url.strip())

    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Enter a valid HTTPS URL.")

    host = parsed.hostname.lower()

    if host in YOUTUBE_HOSTS:

        video_id = None

        if host == "youtu.be":
            video_id = parsed.path.strip("/")

        elif parsed.path == "/watch":
            video_id = parse_qs(
                parsed.query
            ).get("v", [""])[0]

        elif parsed.path.startswith(
            ("/shorts/", "/embed/")
        ):
            video_id = parsed.path.split("/")[2]

        if not VIDEO_ID_PATTERN.fullmatch(
            video_id or ""
        ):
            raise ValueError(
                "Invalid YouTube video URL."
            )

        return {
            "provider": "youtube",
            "video_id": video_id,
            "source_url": (
                "https://www.youtube.com/watch?v="
                + video_id
            ),
            "embed_url": (
                "https://www.youtube-nocookie.com/embed/"
                + video_id
            ),
            "thumbnail_url": (
                "https://i.ytimg.com/vi/"
                + video_id
                + "/hqdefault.jpg"
            ),
            "download_supported": True,
            "upload_supported": True,
            "message": (
                "YouTube video recognized. "
                "Import an authorized local copy "
                "to edit or convert this video."
            ),
        }

    validate_source(url)

    return {
        "provider": "direct",
        "source_url": url,
        "download_supported": True,
        "upload_supported": True,
        "message": "Approved direct media source.",
    }
