import logging
from html import escape

import mailchimp_transactional as Mailchimp

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


def send_verification_email(user, code):

    if not settings.MAILCHIMP_API_KEY:
        raise ImproperlyConfigured(
            "Mailchimp API key is missing."
        )

    if not settings.MAILCHIMP_FROM_EMAIL:
        raise ImproperlyConfigured(
            "Mailchimp sender email is missing."
        )

    name = escape(user.first_name or "Student")

    html = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:24px;background:#F3F5F8;
                 font-family:Arial,sans-serif;color:#10254C;">

        <div style="max-width:600px;margin:auto;
                    background:#FFFFFF;border-radius:12px;
                    overflow:hidden;">

            <div style="background:#10254C;padding:36px 24px;
                        text-align:center;">

                <h1 style="color:#FFFFFF;font-size:26px;margin:0;">
                    FIRST TECH ACADEMY
                </h1>

                <p style="color:#C4A265;font-size:12px;
                          letter-spacing:3px;">
                    TECHNOLOGY. SIMPLIFIED.
                </p>

            </div>

            <div style="height:4px;background:#C4A265;"></div>

            <div style="padding:36px 30px;">

                <p style="color:#64748B;font-size:11px;
                          letter-spacing:2px;">
                    STUDENT ACCOUNT SECURITY
                </p>

                <h2 style="font-size:26px;color:#10254C;">
                    Verify your email address
                </h2>

                <p>Hello {name},</p>

                <p style="line-height:1.8;color:#475569;">
                    Welcome to First Tech Academy.
                    Please use the verification code below
                    to confirm your email address and continue
                    your student registration.
                </p>

                <div style="background:#F3F5F8;
                            border:1px solid #E2E8F0;
                            border-radius:10px;padding:28px 12px;
                            text-align:center;margin:30px 0;">

                    <p style="font-size:12px;color:#64748B;
                              letter-spacing:2px;">
                        YOUR VERIFICATION CODE
                    </p>

                    <div style="font-size:38px;font-weight:bold;
                                letter-spacing:8px;color:#10254C;">
                        {code}
                    </div>

                    <p style="font-size:13px;color:#64748B;">
                        Valid for 5 minutes
                    </p>

                </div>

                <div style="border-left:3px solid #C4A265;
                            background:#F8F3E9;padding:16px;">

                    <strong>Protect your account</strong>

                    <p style="font-size:13px;line-height:1.7;">
                        Never share this verification code with
                        anyone, including academy representatives.
                    </p>

                </div>

                <p style="font-size:14px;line-height:1.8;
                          color:#64748B;">
                    If you did not request this verification,
                    you may safely ignore this email.
                </p>

                <p>
                    Kind regards,<br><br>
                    <strong>First Tech Academy</strong><br>
                    Student Admissions &amp; Account Security
                </p>

            </div>

            <div style="background:#F3F5F8;padding:24px;
                        text-align:center;color:#64748B;
                        font-size:12px;line-height:1.8;">

                This is an automated security email.<br>
                Please do not reply.<br><br>

                First Tech Academy<br>
                Technology. Simplified.

            </div>

        </div>

    </body>
    </html>
    """

    message = {
        "from_email": settings.MAILCHIMP_FROM_EMAIL,
        "from_name": "First Tech Academy",
        "subject": "Verify your First Tech Academy account",
        "html": html,
        "text": (
            f"Hello {user.first_name or 'Student'},\n\n"
            f"Your First Tech Academy verification code is: "
            f"{code}\n\n"
            "This code expires in 5 minutes.\n"
            "Never share your verification code.\n\n"
            "First Tech Academy"
        ),
        "to": [
            {
                "email": user.email,
                "type": "to",
            }
        ],
        "track_opens": False,
        "track_clicks": False,
        "important": True,
    }

    try:
        client = Mailchimp.Client(
            settings.MAILCHIMP_API_KEY
        )

        result = client.messages.send({
            "message": message
        })

    except Exception:
        logger.error(
            "Mailchimp verification request failed for user %s",
            user.pk,
        )

        raise EmailDeliveryError(
            "Unable to send verification email. Please try again."
        ) from None

    if not result or result[0].get("status") not in (
        "sent",
        "queued",
        "scheduled",
    ):
        logger.warning(
            "Mailchimp rejected verification email for user %s",
            user.pk,
        )

        raise EmailDeliveryError(
            "Verification email was not accepted for delivery."
        )

    return True
