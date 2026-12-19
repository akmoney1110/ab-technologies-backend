from media_studio.engines.downloader import (
    validate_source,
    download_media,
)


class DirectMediaProvider:

    name = "direct"

    @staticmethod
    def validate(url):
        return validate_source(url)

    @staticmethod
    def download(url, destination, progress=None):

        return download_media(
            url,
            destination,
            progress=progress,
        )
