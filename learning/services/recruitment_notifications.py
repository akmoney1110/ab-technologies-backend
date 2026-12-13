from django.conf import settings
from django.utils import timezone
from django.utils.html import escape

from learning.recruitment_notification_models import (
    RecruitmentNotification,
)


MESSAGES = {

    "PENDING": (
        "Your faculty application has been received",
        "Your email has been verified and your application "
        "is now under review by our recruitment team.",
    ),

    "SHORTLISTED": (
        "You have been selected for faculty assessment",
        "Congratulations. Your application has been "
        "shortlisted. Sign in to your application portal "
        "to view your assigned examinations, examination "
        "instructions and completion deadlines.",
    ),

    "QUALIFIED": (
        "You have qualified for final faculty review",
        "Congratulations. You have successfully met "
        "the faculty assessment requirements. Your "
        "application is awaiting final administrative "
        "approval. This is not yet an appointment.",
    ),

    "NOT_QUALIFIED": (
        "Your faculty assessment outcome",
        "Your assessment results are available. "
        "You have not currently met the required "
        "qualification criteria. Please visit your "
        "application portal for further information.",
    ),

    "INTERVIEW": (
        "Your faculty interview has been scheduled",
        "An interview has been scheduled as part of "
        "your faculty recruitment process. Please "
        "review the details in your application portal.",
    ),

    "APPROVED": (
        "Welcome to the First Tech Academy faculty",
        "Congratulations. Your faculty application "
        "has received final approval. Your teacher "
        "account has been activated. You may now "
        "sign in to the academy teacher portal.",
    ),

    "REJECTED": (
        "An update on your faculty application",
        "The recruitment team has completed its review "
        "of your application. Please visit your "
        "application portal to view the decision.",
    ),
}


def queue_recruitment_notification(
    application,
    event_key,
    event=None,
):

    event = event or application.status

    if event not in MESSAGES:
        return None

    subject, message = MESSAGES[event]

    name = (
        f"{application.first_name} "
        f"{application.last_name}"
    ).strip()

    tracking_url = getattr(
        settings,
        "FTA_RECRUITMENT_TRACKING_URL",
        "https://firsttechacademy.abtechbridge.com"
        "/teacher/application",
    )

    if event == "APPROVED":
        tracking_url = getattr(
            settings,
            "FTA_TEACHER_LOGIN_URL",
            "https://firsttechacademy.abtechbridge.com"
            "/academy/login",
        )

    if event == "INTERVIEW" and application.interview_at:
        message += (
            "\n\nInterview date: "
            + application.interview_at.isoformat()
        )

    body = (
        f"Dear {name},\n\n"
        f"{message}\n\n"
        f"Application reference: {application.reference}\n\n"
        f"Access your portal:\n{tracking_url}\n\n"
        "Faculty Recruitment Office\n"
        "First Tech Academy\n"
        "Education. simplified."
    )

    suppressed = (
        application.email.lower().endswith("@example.com")
        or not getattr(
            settings,
            "FTA_RECRUITMENT_EMAIL_ENABLED",
            False,
        )
    )

    notification, created = (
        RecruitmentNotification.objects.get_or_create(
            event_key=event_key,
            defaults={
                "application": application,
                "event": event,
                "recipient": application.email,
                "subject": subject,
                "body": body,
                "status": (
                    "SUPPRESSED" if suppressed else "PENDING"
                ),
            },
        )
    )

    return notification


def deliver_notification(notification):

    import mailchimp_transactional as Mailchimp

    html_body = escape(notification.body).replace(
        "\n", "<br>"
    )

    html = f"""
    <div style="background:#F3F5F8;padding:30px;
                font-family:Arial,sans-serif;">
      <div style="max-width:620px;margin:auto;
                  background:white;color:#10254C;">
        <div style="background:#10254C;color:white;
                    padding:30px;
                    border-bottom:4px solid #C4A265;">
          <h1 style="margin:0;font-size:25px;">
            First Tech Academy
          </h1>
          <p>Faculty Recruitment Office</p>
        </div>
        <div style="padding:30px;line-height:1.8;">
          <h2>{escape(notification.subject)}</h2>
          <p>{html_body}</p>
        </div>
        <div style="padding:20px;background:#10254C;
                    color:white;text-align:center;">
          Education. simplified.
        </div>
      </div>
    </div>
    """

    message = {
        "from_email": settings.MAILCHIMP_FROM_EMAIL,
        "from_name": "First Tech Academy",
        "subject": notification.subject,
        "to": [
            {
                "email": notification.recipient,
                "type": "to",
            }
        ],
        "text": notification.body,
        "html": html,
        "track_opens": False,
        "track_clicks": False,
    }

    result = Mailchimp.Client(
        settings.MAILCHIMP_API_KEY
    ).messages.send({"message": message})

    if not result or result[0].get("status") not in (
        "sent",
        "queued",
        "scheduled",
    ):
        raise RuntimeError(
            "Email provider did not accept the message."
        )

    return result[0].get("_id", "")
