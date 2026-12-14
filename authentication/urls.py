from django.urls import path

from .views import (
    ClientDashboardView,
    LoginView,
    MeView,StudentRegistrationAPIView
)


urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("me/", MeView.as_view(), name="me"),
    path(
        "students/register/",
        StudentRegistrationAPIView.as_view(),
        name="student-registration",
    ),
    path(
        "client/dashboard/",
        ClientDashboardView.as_view(),
        name="client-dashboard",
    ),
]

# Email verification endpoints
from .email_verification_api import (
    SendEmailOTPAPIView,
    VerifyEmailOTPAPIView,
    EmailVerificationStatusAPIView,
)

urlpatterns += [
    path(
        "email/send-otp/",
        SendEmailOTPAPIView.as_view(),
        name="email-send-otp",
    ),
    path(
        "email/resend-otp/",
        SendEmailOTPAPIView.as_view(),
        name="email-resend-otp",
    ),
    path(
        "email/verify-otp/",
        VerifyEmailOTPAPIView.as_view(),
        name="email-verify-otp",
    ),
    path(
        "email/status/",
        EmailVerificationStatusAPIView.as_view(),
        name="email-verification-status",
    ),
]


from .password_reset_api import (
    AcademyLoginAPIView,
    PasswordRequestAPIView,
    PasswordVerifyAPIView,
    PasswordResetAPIView,
)

urlpatterns += [
    path(
        "academy/login/",
        AcademyLoginAPIView.as_view(),
        name="academy-login",
    ),
    path(
        "academy/password/request/",
        PasswordRequestAPIView.as_view(),
        name="academy-password-request",
    ),
    path(
        "academy/password/verify/",
        PasswordVerifyAPIView.as_view(),
        name="academy-password-verify",
    ),
    path(
        "academy/password/reset/",
        PasswordResetAPIView.as_view(),
        name="academy-password-reset",
    ),
]


from .academy_security_api import AcademyStart, AcademyStep
urlpatterns = [path("academy/login/", AcademyStart.as_view(), name="academy-secure-login"), path("academy/login/verify/", AcademyStep.as_view(), name="academy-secure-verify")] + [p for p in urlpatterns if str(p.pattern) != "academy/login/"]

# Academy document library
from .academy_documents_api import AcademyDocumentList, AcademyDocumentPDF
urlpatterns += [
    path("academy/documents/", AcademyDocumentList.as_view(), name="academy-document-list"),
    path("academy/documents/<uuid:reference>/download/", AcademyDocumentPDF.as_view(), name="academy-document-pdf"),
]


# FTA_SESSION_ENDPOINTS_V1
from django.urls import path
from . import academy_session_api as session_api

urlpatterns += [
    path(
        "academy/session/status/",
        session_api.SessionStatus.as_view(),
    ),
    path(
        "academy/session/activity/",
        session_api.SessionActivity.as_view(),
    ),
    path(
        "academy/session/refresh/",
        session_api.SessionRefresh.as_view(),
    ),
    path(
        "academy/session/lock/",
        session_api.SessionLock.as_view(),
    ),
    path(
        "academy/session/unlock/",
        session_api.SessionUnlock.as_view(),
    ),
    path(
        "academy/session/logout/",
        session_api.SessionLogout.as_view(),
    ),
]

from . import account_api
urlpatterns += [path("academy/account/", account_api.Profile.as_view()), path("academy/account/photo/", account_api.Photo.as_view()), path("academy/account/verify/start/", account_api.Start.as_view()), path("academy/account/verify/finish/", account_api.Finish.as_view()), path("academy/account/sessions/", account_api.Sessions.as_view()), path("academy/account/history/", account_api.History.as_view())]

from .workspace_api import AcademyWorkspaces
urlpatterns += [path("academy/workspaces/", AcademyWorkspaces.as_view())]
