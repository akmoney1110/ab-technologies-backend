import logging
from html import escape

import mailchimp_transactional as Mailchimp
from django.conf import settings

from .mailchimp_service import EmailDeliveryError

logger = logging.getLogger(__name__)


def send_password_reset_email(user, code=None):
    name = escape(user.first_name or "Academy Member")

    if code is not None:
        subject = "First Tech Academy — Password recovery"
        title = "Reset your password"

        content = f"""
            <p>Hello {name},</p>

            <p>We received a request to reset the password
            associated with your First Tech Academy account.</p>

            <div style="background:#F3F5F8;
                        border:1px solid #E2E8F0;
                        border-radius:12px;
                        padding:28px;
                        margin:28px 0;
                        text-align:center;">

                <p style="font-size:12px;color:#64748B;
                          letter-spacing:2px;">
                    PASSWORD RECOVERY CODE
                </p>

                <div style="font-size:38px;
                            font-weight:bold;
                            letter-spacing:9px;
                            color:#10254C;">
                    {code}
                </div>

                <p style="color:#64748B;font-size:13px;">
                    Valid for 5 minutes
                </p>
            </div>

            <p>Enter this code on the Academy password
            recovery screen to continue.</p>

            <p>If you did not request a password reset,
            you can safely ignore this email.</p>
        """

        plain = (
            f"Your First Tech Academy password recovery "
            f"code is {code}. Valid for 5 minutes. "
            "Never share this code."
        )

    else:
        subject = "First Tech Academy — Password changed"
        title = "Password successfully updated"

        content = f"""
            <p>Hello {name},</p>

            <p>Your First Tech Academy account password
            has been successfully changed.</p>

            <p>You can now sign in using your new password.</p>

            <p>If you did not authorize this change,
            contact the Academy immediately.</p>
        """

        plain = (
            "Your First Tech Academy password has been changed. "
            "Contact the Academy if you did not authorize this."
        )

    html = f"""
        <html>
        <body style="margin:0;padding:24px;
                     background:#F3F5F8;
                     font-family:Arial,sans-serif;
                     color:#10254C;">

            <div style="max-width:600px;margin:auto;
                        background:white;border-radius:12px;
                        overflow:hidden;">

                <div style="background:#10254C;
                            padding:36px 24px;
                            text-align:center;">

                    <h1 style="color:white;font-size:25px;">
                        FIRST TECH ACADEMY
                    </h1>

                    <p style="color:#C4A265;
                              letter-spacing:3px;
                              font-size:11px;">
                        ACCOUNT SECURITY
                    </p>
                </div>

                <div style="height:4px;background:#C4A265;"></div>

                <div style="padding:32px;
                            line-height:1.8;">

                    <h2>{title}</h2>

                    {content}

                    <div style="background:#F8F3E9;
                                border-left:3px solid #C4A265;
                                padding:16px;margin:24px 0;">

                        <strong>Protect your account</strong>

                        <p style="font-size:13px;">
                            Never disclose your password or
                            security codes to anyone.
                        </p>
                    </div>

                    <p>
                        Kind regards,<br>
                        <strong>First Tech Academy</strong><br>
                        Account Security
                    </p>
                </div>

                <div style="background:#F3F5F8;
                            padding:24px;
                            text-align:center;
                            font-size:12px;color:#64748B;">
                    This is an automated security notification.
                    <br>First Tech Academy
                </div>
            </div>
        </body>
        </html>
    """

    message = {
        "from_email": settings.MAILCHIMP_FROM_EMAIL,
        "from_name": "First Tech Academy",
        "subject": subject,
        "html": html,
        "text": plain,
        "to": [{"email": user.email, "type": "to"}],
        "track_opens": False,
        "track_clicks": False,
        "important": True,
    }

    try:
        client = Mailchimp.Client(settings.MAILCHIMP_API_KEY)
        result = client.messages.send({"message": message})

        if not result or result[0].get("status") not in (
            "sent", "queued", "scheduled"
        ):
            raise EmailDeliveryError("Email delivery rejected.")

    except Exception:
        logger.error(
            "Password security email failed for user %s",
            user.pk,
        )
        raise EmailDeliveryError(
            "Unable to deliver security email."
        ) from None