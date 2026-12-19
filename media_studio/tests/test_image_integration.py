import hashlib
import io
import tempfile
import uuid

from pathlib import Path
from PIL import Image

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile

from rest_framework.test import APIClient

from media_studio.models import MediaAsset
from media_studio.api.assets import serialize_asset


class ImageStudioIntegrationTests(TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.settings_override = override_settings(
            MEDIA_STUDIO_ROOT=Path(self.directory.name)
        )

        self.settings_override.enable()

        self.addCleanup(self.directory.cleanup)
        self.addCleanup(self.settings_override.disable)

        User = get_user_model()

        def make_user(label, staff):

            value = f"{label}-{uuid.uuid4().hex[:8]}"

            identifier = (
                f"{value}@example.test"
                if User.USERNAME_FIELD == "email"
                else value
            )

            return User.objects.create(
                **{User.USERNAME_FIELD: identifier},
                is_active=True,
                is_staff=staff,
            )

        self.owner = make_user("owner", True)
        self.other = make_user("other", True)
        self.student = make_user("student", False)

        self.client = APIClient(HTTP_HOST="localhost")
        self.client.force_authenticate(user=self.owner)

        self.asset = self.upload_image()

    def upload_image(self):

        buffer = io.BytesIO()

        Image.new(
            "RGBA",
            (320, 240),
            (25, 50, 80, 160)
        ).save(buffer, format="PNG")

        uploaded = SimpleUploadedFile(
            "integration-test.png",
            buffer.getvalue(),
            content_type="image/png",
        )

        response = self.client.post(
            "/api/media/graphics/upload/",
            {"file": uploaded},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data
        )

        return MediaAsset.objects.get(
            id=response.data["id"]
        )

    def payload(self):

        return {
            "asset_id": str(self.asset.id),
            "title": "Integration result",
            "options": {
                "width": 640,
                "height": 480,
                "format": "png",
                "brightness": 1.2,
            },
        }

    def test_01_capabilities(self):

        response = self.client.get(
            "/api/media/images/capabilities/"
        )

        self.assertEqual(response.status_code, 200)

    def test_02_upload(self):

        self.assertEqual(self.asset.width, 320)
        self.assertEqual(self.asset.height, 240)
        self.assertEqual(self.asset.owner, self.owner)

    def test_03_preview(self):

        before = MediaAsset.objects.count()

        response = self.client.post(
            "/api/media/images/preview/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response["Content-Type"],
            "image/png"
        )

        with Image.open(io.BytesIO(response.content)) as image:

            self.assertEqual(image.size, (640, 480))

        self.assertEqual(
            MediaAsset.objects.count(),
            before
        )

    def test_04_edit_and_save(self):

        response = self.client.post(
            "/api/media/images/edit/",
            self.payload(),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data
        )

        edited = MediaAsset.objects.get(
            id=response.data["asset"]["id"]
        )

        self.assertEqual(edited.width, 640)
        self.assertEqual(edited.height, 480)
        self.assertEqual(edited.owner, self.owner)

        self.assertNotEqual(
            edited.id,
            self.asset.id
        )

        self.assertTrue(
            serialize_asset(edited)["is_edited_image"]
        )

    def test_05_original_preserved(self):

        from media_studio.services.storage import (
            resolve_storage_key
        )

        path = resolve_storage_key(
            self.asset.storage_key
        )

        before = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        response = self.client.post(
            "/api/media/images/edit/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        after = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        self.assertEqual(before, after)

    def test_06_transparency_preserved(self):

        response = self.client.post(
            "/api/media/images/edit/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            response.data["result"]["has_transparency"]
        )

    def test_07_other_owner_blocked(self):

        self.client.force_authenticate(
            user=self.other
        )

        for endpoint in ["preview", "edit"]:

            response = self.client.post(
                f"/api/media/images/{endpoint}/",
                self.payload(),
                format="json",
            )

            self.assertEqual(
                response.status_code,
                404
            )

    def test_08_non_admin_blocked(self):

        self.client.force_authenticate(
            user=self.student
        )

        response = self.client.get(
            "/api/media/images/capabilities/"
        )

        self.assertEqual(response.status_code, 403)

    def test_09_anonymous_blocked(self):

        self.client.force_authenticate(user=None)

        response = self.client.get(
            "/api/media/images/capabilities/"
        )

        self.assertIn(
            response.status_code,
            [401, 403]
        )

    def test_10_invalid_dimensions(self):

        payload = self.payload()

        payload["options"]["width"] = 100000

        response = self.client.post(
            "/api/media/images/edit/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_11_invalid_crop(self):

        payload = self.payload()

        payload["options"]["crop"] = {
            "x": .9,
            "y": .9,
            "width": .5,
            "height": .5,
        }

        response = self.client.post(
            "/api/media/images/edit/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_12_modification_permission(self):

        self.asset.modification_authorized = False

        self.asset.save(
            update_fields=["modification_authorized"]
        )

        response = self.client.post(
            "/api/media/images/edit/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 404)
