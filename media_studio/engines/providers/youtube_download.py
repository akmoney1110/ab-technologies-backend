import traceback
import math
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import yt_dlp

from django.conf import settings

from media_studio.engines.downloader import DownloadError
from media_studio.engines.probe import probe_media


VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def retrieve_youtube(
    video_id,
    destination,
    progress=None,
    quality=1080,
    output_format="mp4",
):
    if not VIDEO_ID.fullmatch(video_id):
        raise DownloadError("Invalid YouTube video ID.")

    if not shutil.which("ffmpeg"):
        raise DownloadError("FFmpeg is unavailable.")

    destination = Path(destination)

    max_size = settings.MEDIA_STUDIO_MAX_UPLOAD_BYTES
    max_duration = settings.MEDIA_STUDIO_MAX_DURATION_SECONDS

    quality = int(quality)

    if quality not in (360, 480, 720, 1080, 2160):
        raise DownloadError("Unsupported video resolution.")

    url = f"https://www.youtube.com/watch?v={video_id}"

    def validate_media(info, *, incomplete=False):
        duration = info.get("duration")

        if info.get("is_live"):
            return "Live streams are not supported."

        if info.get("has_drm"):
            return "Protected media is not supported."

        availability = info.get("availability")

        if availability in (
            "private",
            "premium_only",
            "subscriber_only",
            "needs_auth",
        ):
            return "Restricted media is not supported."

        if duration is not None:
            if not math.isfinite(duration):
                return "Invalid media duration."

            if duration > max_duration:
                return "Video exceeds the duration limit."

        return None

    def report(data):
        downloaded = int(data.get("downloaded_bytes") or 0)

        total = int(
            data.get("total_bytes")
            or data.get("total_bytes_estimate")
            or 0
        )

        if downloaded > max_size:
            raise DownloadError("Media exceeds the file size limit.")

        percentage = (
            min(90, downloaded / total * 90)
            if total else 0
        )

        if progress:
            progress(
                downloaded_bytes=downloaded,
                total_bytes=total,
                speed=float(data.get("speed") or 0),
                eta_seconds=int(data.get("eta") or 0),
                progress=percentage,
            )

    with TemporaryDirectory(
        prefix="youtube-",
        dir=destination.parent,
    ) as temporary:

        folder = Path(temporary)

        if output_format == "mp4":
            selection = (
                f"bestvideo[height<={quality}]+bestaudio/"
                f"best[height<={quality}]"
            )
        else:
            selection = "bestaudio/best"

        options = {
            "format": selection,
            "outtmpl": str(folder / "source.%(ext)s"),
            "merge_output_format": "mp4",
            "noplaylist": True,
            "max_filesize": max_size,
            "match_filter": validate_media,
            "progress_hooks": [report],
            "socket_timeout": 30,
            "retries": 2,
            "fragment_retries": 2,
            "cachedir": False,
            "quiet": True,
            "overwrites": False,
            "restrictfilenames": True,
            "allow_unplayable_formats": False,
        }

        # MEDIA_STUDIO_RUNTIME_CONFIGURATION_V1
        node = shutil.which("node")

        if node:
            options["js_runtimes"] = {
                "node": {"path": node}
            }

        try:
            with yt_dlp.YoutubeDL(options) as engine:
                info = engine.extract_info(
                    url,
                    download=True,
                )

            if not info:
                raise DownloadError(
                    "No downloadable media was returned."
                )

            candidates = [
                path for path in folder.glob("source.*")
                if path.is_file()
                and path.suffix.lower() in (
                    ".mp4", ".webm", ".mkv",
                    ".m4a", ".mp3", ".opus",
                    ".wav", ".flac", ".mov",
                )
                and path.stat().st_size > 0
            ]

            if len(candidates) != 1:
                raise DownloadError(
                    "Unable to identify a completed media file."
                )

            source = candidates[0]

            if source.stat().st_size > max_size:
                raise DownloadError(
                    "Media exceeds the file size limit."
                )

            metadata = probe_media(source)

            duration = float(metadata.get("duration") or 0)

            if (
                not math.isfinite(duration)
                or duration <= 0
                or duration > max_duration
            ):
                raise DownloadError(
                    "Invalid or unsupported media duration."
                )

            if not (
                metadata.get("has_video")
                or metadata.get("has_audio")
            ):
                raise DownloadError(
                    "No playable media streams were found."
                )

            shutil.move(str(source), str(destination))
            destination.chmod(0o600)

            metadata["title"] = info.get("title")
            metadata["uploader"] = info.get("uploader")
            metadata["source_url"] = url
            metadata["license"] = info.get("license")
            metadata["thumbnail"] = info.get("thumbnail")

            return metadata

        except DownloadError:
            destination.unlink(missing_ok=True)
            raise

        except yt_dlp.utils.DownloadError as exc:
            destination.unlink(missing_ok=True)

            reason = str(exc).lower()

            if (
                "confirm" in reason and "bot" in reason
                or "login_required" in reason
                or "sign in" in reason
            ):
                raise DownloadError(
                    "YouTube requires verification for this "
                    "request. Import an authorized media file "
                    "instead."
                ) from exc

            raise DownloadError(
                "YouTube retrieval failed. The video may be "
                "unavailable, restricted, or unsupported."
            ) from exc

        except Exception as exc:
            traceback.print_exc()
            destination.unlink(missing_ok=True)

            raise DownloadError(
                "Unable to complete YouTube media retrieval."
            ) from exc
