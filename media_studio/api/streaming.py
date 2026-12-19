import mimetypes
import re

from django.core import signing
from django.contrib.auth import get_user_model
from django.http import StreamingHttpResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from media_studio.models import MediaAsset
from media_studio.permissions import IsMediaStudioAdministrator
from media_studio.services.storage import resolve_storage_key


STREAM_SALT = "ab-media-studio-stream-v1"
STREAM_EXPIRY = 3600
CHUNK_SIZE = 256 * 1024


def file_chunks(path, start, length):
    with path.open("rb") as handle:
        handle.seek(start)

        remaining = length

        while remaining > 0:
            data = handle.read(
                min(CHUNK_SIZE, remaining)
            )

            if not data:
                break

            remaining -= len(data)
            yield data


class MediaStreamTicketView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def post(self, request, asset_id):
        asset = get_object_or_404(
            MediaAsset,
            id=asset_id,
            owner=request.user,
        )

        ticket = signing.dumps(
            {
                "asset": str(asset.id),
                "owner": str(request.user.pk),
            },
            salt=STREAM_SALT,
        )

        namespace = request.resolver_match.namespace

        route_name = (
            f"{namespace}:media-studio-stream"
            if namespace
            else "media-studio-stream"
        )

        url = reverse(
            route_name,
            kwargs={"asset_id": asset.id},
        )

        from urllib.parse import urlencode

        return Response({
            "url": url + "?" + urlencode({
                "ticket": ticket
            }),
            "expires_in": STREAM_EXPIRY,
        })


class MediaStreamView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, asset_id):
        return self.serve(request, asset_id)

    def head(self, request, asset_id):
        return self.serve(request, asset_id, head=True)

    def serve(self, request, asset_id, head=False):
        try:
            payload = signing.loads(
                request.query_params.get("ticket", ""),
                salt=STREAM_SALT,
                max_age=STREAM_EXPIRY,
            )

            if payload["asset"] != str(asset_id):
                raise ValueError("Invalid asset.")

            user = get_user_model().objects.get(
                pk=payload["owner"],
                is_active=True,
            )

            if not (user.is_staff or user.is_superuser):
                raise ValueError("Invalid permission.")

        except Exception:
            return HttpResponse(status=403)

        asset = get_object_or_404(
            MediaAsset,
            id=asset_id,
            owner=user,
        )

        path = resolve_storage_key(asset.storage_key)

        if not path.is_file():
            return HttpResponse(status=404)

        size = path.stat().st_size

        if size <= 0:
            return HttpResponse(status=404)

        mime = (
            mimetypes.guess_type(path.name)[0]
            or "application/octet-stream"
        )

        start = 0
        end = size - 1
        status_code = 200

        range_header = request.headers.get("Range")

        if range_header:
            match = re.fullmatch(
                r"bytes=(\d*)-(\d*)",
                range_header.strip(),
            )

            try:
                if not match:
                    raise ValueError()

                first, last = match.groups()

                if not first and not last:
                    raise ValueError()

                if not first:
                    suffix = int(last)

                    if suffix <= 0:
                        raise ValueError()

                    start = max(0, size - suffix)
                else:
                    start = int(first)

                    if last:
                        end = min(int(last), size - 1)

                if start >= size or end < start:
                    raise ValueError()

                status_code = 206

            except ValueError:
                response = HttpResponse(status=416)
                response["Content-Range"] = f"bytes */{size}"
                return response

        length = end - start + 1

        if head:
            response = HttpResponse(
                status=status_code,
                content_type=mime,
            )
        else:
            response = StreamingHttpResponse(
                file_chunks(path, start, length),
                status=status_code,
                content_type=mime,
            )

        response["Accept-Ranges"] = "bytes"
        response["Content-Length"] = str(length)
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "no-referrer"

        if status_code == 206:
            response["Content-Range"] = (
                f"bytes {start}-{end}/{size}"
            )

        return response
