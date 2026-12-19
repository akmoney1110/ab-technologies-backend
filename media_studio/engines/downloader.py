import os
import time
import math
import ipaddress
import socket

from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import (
    Request,
    build_opener,
    HTTPRedirectHandler,
)

from django.conf import settings

from .probe import probe_media


class DownloadError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):

    def redirect_request(self, *args, **kwargs):
        raise DownloadError(
            "Redirects are not supported."
        )


def validate_source(url):

    parsed = urlsplit(url)

    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port not in {None, 443}
    ):
        raise DownloadError("A valid HTTPS URL is required.")

    host = parsed.hostname.lower()

    allowed = {
        item.strip().lower()
        for item in os.environ.get(
            "MEDIA_STUDIO_DOWNLOAD_HOSTS", ""
        ).split(",")
        if item.strip()
    }

    if host not in allowed:
        raise DownloadError(
            "This media provider is not approved."
        )

    addresses = socket.getaddrinfo(
        host, 443, type=socket.SOCK_STREAM
    )

    if not addresses:
        raise DownloadError("Unable to resolve provider.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])

        if not ip.is_global:
            raise DownloadError(
                "Private network destinations are blocked."
            )

    return url


def download_media(url, destination, progress=None):

    url = validate_source(url)
    destination = Path(destination)

    maximum = settings.MEDIA_STUDIO_MAX_UPLOAD_BYTES

    opener = build_opener(NoRedirect())

    request = Request(
        url,
        headers={
            "User-Agent": "AB-Tech-Media-Studio/1.0",
            "Accept": "video/*, audio/*, application/octet-stream",
        },
    )

    downloaded = 0
    started = time.monotonic()
    last_update = 0

    try:

        with opener.open(request, timeout=30) as response:

            total = int(
                response.headers.get("Content-Length") or 0
            )

            if total > maximum:
                raise DownloadError(
                    "Media exceeds maximum file size."
                )

            with destination.open("xb") as output:

                while True:

                    if time.monotonic() - started > 1800:
                        raise DownloadError("Download timed out.")

                    chunk = response.read(256 * 1024)

                    if not chunk:
                        break

                    downloaded += len(chunk)

                    if downloaded > maximum:
                        raise DownloadError(
                            "Download exceeds size limit."
                        )

                    output.write(chunk)

                    now = time.monotonic()

                    if progress and now - last_update >= 1:

                        elapsed = max(now - started, 0.01)
                        speed = downloaded / elapsed

                        progress({
                            "downloaded_bytes": downloaded,
                            "total_bytes": total,
                            "speed": speed,
                            "progress": (
                                min(95, downloaded / total * 100)
                                if total else 0
                            ),
                            "eta_seconds": (
                                max(0, int((total - downloaded) / speed))
                                if total and speed else 0
                            ),
                        })

                        last_update = now

            if total and downloaded != total:
                raise DownloadError("Incomplete download.")

        destination.chmod(0o600)

        info = probe_media(destination)

        if (
            not math.isfinite(info["duration"])
            or not 0 < info["duration"] <=
            settings.MEDIA_STUDIO_MAX_DURATION_SECONDS
        ):
            raise DownloadError("Invalid media duration.")

        if not (info["has_video"] or info["has_audio"]):
            raise DownloadError("Invalid media content.")

        if info["width"] > 4096 or info["height"] > 4096:
            raise DownloadError("Unsupported media resolution.")

        return info

    except Exception:
        destination.unlink(missing_ok=True)
        raise
