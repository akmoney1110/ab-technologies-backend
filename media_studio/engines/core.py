import shutil
import subprocess
from pathlib import Path


class MediaProcessingError(Exception):
    pass


def require_binary(name):
    executable = shutil.which(name)

    if not executable:
        raise MediaProcessingError(
            f"{name} is not installed."
        )

    return executable


def run_ffmpeg(arguments, timeout=1800):
    executable = require_binary("ffmpeg")

    command = [
        executable,
        "-hide_banner",
        "-loglevel", "error",
        "-nostdin",
        "-n",
        *[str(value) for value in arguments],
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=True,
        )

        return result

    except subprocess.TimeoutExpired:
        raise MediaProcessingError(
            "Media processing timed out."
        )

    except subprocess.CalledProcessError as error:
        raise MediaProcessingError(
            error.stderr[-2000:] or
            "Media processing failed."
        )


def require_file(path):
    path = Path(path).resolve()

    if not path.is_file():
        raise MediaProcessingError(
            "Source media file does not exist."
        )

    return path
