from django.urls import path

from .api import (
    ReferralApply,
    ReferralSummary,
    ReferralValidate,
    ReferralStudents,
)

urlpatterns = [
    path(
        "referrals/apply/",
        ReferralApply.as_view()
    ),
    path(
        "referrals/summary/",
        ReferralSummary.as_view()
    ),
    path(
        "referrals/validate/",
        ReferralValidate.as_view()
    ),
    path(
        "referrals/students/",
        ReferralStudents.as_view()
    ),
]


# FTA_FINANCE_DASHBOARDS_V1

from .dashboard_api import (
    ReferralDashboardView,
    TeacherDashboardView,
    AcademyDashboardView,
)

urlpatterns += [

    path(
        "dashboard/referral/",
        ReferralDashboardView.as_view(),
        name="referral-finance-dashboard",
    ),

    path(
        "dashboard/teacher/",
        TeacherDashboardView.as_view(),
        name="teacher-finance-dashboard",
    ),

    path(
        "dashboard/academy/",
        AcademyDashboardView.as_view(),
        name="academy-finance-dashboard",
    ),
]


# FTA_PARTNER_REGISTRATION_V1

from .partner_registration import PartnerRegistrationView

urlpatterns += [
    path(
        "referrals/register/",
        PartnerRegistrationView.as_view(),
        name="referral-partner-registration",
    ),
]


# FTA_LIVE_WITHDRAWAL_API_V1
from .withdrawal_api import urlpatterns as withdrawal_urls

urlpatterns += withdrawal_urls

# FTA_DIRECTOR_QUEUE_V1
from .director_queue import urlpatterns as director_queue_urls
urlpatterns += director_queue_urls

# FTA_FULFILLMENT_V1
from .fulfillment_api import urlpatterns as fulfillment_urls
urlpatterns += fulfillment_urls
