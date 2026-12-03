
"""
First Tech Academy
Official admission welcome email delivery service.
"""

import base64
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.models import AdmissionWelcomeDelivery

from .institutional_confirmations import issue_confirmation
from .institutional_approval import approve_document
from .institutional_official_pdf import render_authorized_pdf
from .institutional_private_assets import private_assets

from .admission_email_template import build_admission_email


def process(delivery_id):

    if not getattr(settings, "ACADEMY_WELCOME_ENABLED", False):
        raise ValidationError("Welcome delivery disabled.")

    director_id = getattr(
        settings,
        "ACADEMY_WELCOME_DIRECTOR_ID",
        None,
    )

    if (
        not director_id
        or director_id not in settings.ACADEMY_DOCUMENT_DIRECTOR_USER_IDS
    ):
        raise ValidationError(
            "Explicit automatic Director authorization required."
        )

    director = get_user_model().objects.get(
        pk=director_id,
        is_active=True,
        is_superuser=True,
    )

    url = getattr(
        settings,
        "ACADEMY_WELCOME_DASHBOARD_URL",
        "",
    )

    parsed = urlsplit(url)

    local_dev = (
        settings.DEBUG
        and parsed.scheme == "http"
        and parsed.hostname in (
            "localhost",
            "127.0.0.1",
            "::1",
        )
    )

    if (
        (parsed.scheme != "https" and not local_dev)
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValidationError(
            "Configure HTTPS dashboard URL."
        )

    # Validate private institutional branding.
    private_assets("ACADEMY")

    if not settings.MAILCHIMP_API_KEY:
        raise ValidationError(
            "Mailchimp API key is not configured."
        )

    if not settings.MAILCHIMP_FROM_EMAIL:
        raise ValidationError(
            "Mailchimp sender email is not configured."
        )

    # Claim delivery atomically.
    with transaction.atomic():

        d = (
            AdmissionWelcomeDelivery.objects
            .select_for_update()
            .get(pk=delivery_id)
        )

        if d.state != "PENDING":
            return d.state

        d.state = "PREPARING"
        d.attempts += 1
        d.error = ""

        d.save(
            update_fields=[
                "state",
                "attempts",
                "error",
                "updated_at",
            ]
        )

    try:

        app = d.application
        user = app.applicant

        if (
            not user.is_active
            or not user.email
            or not user.is_email_verified
        ):
            raise ValidationError(
                "Verified student email required."
            )

        # Generate official institutional document.
        doc = issue_confirmation(
            user=user,
            division="ACADEMY",
            reference=app.reference,
        )

        # Authorize using the configured Director.
        approve_document(
            director=director,
            reference=doc.reference,
        )

        # Generate the actual signed admission letter.
        pdf, digest = render_authorized_pdf(
            director=director,
            reference=doc.reference,
        )

        if not pdf.startswith(b"%PDF"):
            raise ValidationError(
                "Admission letter PDF generation failed."
            )

        # Generate premium institutional email.
        template = build_admission_email(
            doc=doc,
            app=app,
            dashboard_url=url,
        )

        import mailchimp_transactional as Mailchimp

        client = Mailchimp.Client(
            settings.MAILCHIMP_API_KEY
        )

        message = {
            "from_email": settings.MAILCHIMP_FROM_EMAIL,

            "from_name": "First Tech Academy",

            "subject": template["subject"],

            "to": [
                {
                    "email": user.email,
                    "type": "to",
                }
            ],

            "html": template["html"],

            "text": template["text"],

            "important": True,

            "track_opens": False,

            "track_clicks": False,

            "auto_text": False,

            "auto_html": False,

            "preserve_recipients": False,

            "tags": [
                "academy-admissions",
                "admission-confirmation",
                "welcome-email",
            ],

            "metadata": {
                "delivery_id": str(d.pk),
                "application_reference": str(app.reference),
                "document_number": doc.number,
                "document_type": "ADMISSION_CONFIRMATION",
            },

            # Embedded academy logo, crest and watermark.
            "images": template["images"],

            # Official signed PDF attachment.
            "attachments": [
                {
                    "type": "application/pdf",
                    "name": doc.number + ".pdf",
                    "content": base64.b64encode(
                        pdf
                    ).decode("ascii"),
                }
            ],
        }

    except Exception as exc:

        AdmissionWelcomeDelivery.objects.filter(
            pk=d.pk,
            state="PREPARING",
        ).update(
            state="FAILED",
            error=type(exc).__name__,
            updated_at=timezone.now(),
        )

        raise

    # Never automatically resend after an ambiguous
    # provider submission.
    claimed = AdmissionWelcomeDelivery.objects.filter(
        pk=d.pk,
        state="PREPARING",
    ).update(
        state="SENDING",
        updated_at=timezone.now(),
    )

    if not claimed:
        return "REVIEW"

    try:

        result = client.messages.send({
            "message": message,
        })

        if not isinstance(result, list) or len(result) != 1:
            raise RuntimeError(
                "Unexpected Mailchimp response."
            )

        row = result[0]

        status = str(
            row.get("status") or ""
        ).lower()

        provider_id = str(
            row.get("_id") or ""
        )[:128]

        if status in (
            "sent",
            "queued",
            "scheduled",
        ):
            state = "ACCEPTED"
            error = ""

        else:
            state = "REVIEW"

            error = str(
                row.get("reject_reason")
                or status
                or "Unknown provider response"
            )[:200]

        AdmissionWelcomeDelivery.objects.filter(
            pk=d.pk,
            state="SENDING",
        ).update(
            state=state,
            provider_id=provider_id,
            error=error,
            updated_at=timezone.now(),
        )

        return state

    except Exception:

        AdmissionWelcomeDelivery.objects.filter(
            pk=d.pk,
            state="SENDING",
        ).update(
            state="REVIEW",
            error="Provider outcome uncertain",
            updated_at=timezone.now(),
        )

        raise
