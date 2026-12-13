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


# FTA_DIRECTOR_OVERVIEW_V1
from .director_overview_api import DirectorOverview

urlpatterns += [
    path(
        "director/overview/",
        DirectorOverview.as_view(),
        name="director-institutional-overview",
    ),
]


# FTA_DIRECTOR_FINANCIAL_RECORDS_V1

from .director_records_api import (
    DirectorPayments,
    DirectorEarnings,
    DirectorTermEntitlements,
    DirectorLedger,
)

urlpatterns += [
    path(
        "director/payments/",
        DirectorPayments.as_view(),
        name="director-payment-records",
    ),
    path(
        "director/earnings/",
        DirectorEarnings.as_view(),
        name="director-earning-records",
    ),
    path(
        "director/term-entitlements/",
        DirectorTermEntitlements.as_view(),
        name="director-term-entitlements",
    ),
    path(
        "director/ledger/",
        DirectorLedger.as_view(),
        name="director-financial-ledger",
    ),
]


# FTA_DIRECTOR_PEOPLE_V1

from .director_people_api import (
    DirectorPeople,
    DirectorStudentDetail,
    DirectorTeacherDetail,
)

urlpatterns += [
    path(
        "director/people/",
        DirectorPeople.as_view(),
        name="director-people",
    ),
    path(
        "director/students/<int:user_id>/",
        DirectorStudentDetail.as_view(),
        name="director-student-detail",
    ),
    path(
        "director/teachers/<int:user_id>/",
        DirectorTeacherDetail.as_view(),
        name="director-teacher-detail",
    ),
]


# FTA_DIRECTOR_APPROVAL_CENTRE_V1

from .director_approval_api import (
    DirectorTeacherApplications,
    DirectorTeacherApplicationDetail,
    DirectorTeacherCV,
    DirectorTeacherDecision,
    DirectorPartners,
    DirectorPartnerDetail,
    DirectorPartnerStudents,
    DirectorPartnerDecision,
    DirectorDecisionHistory,
)

urlpatterns += [
    path(
        "director/recruitment/",
        DirectorTeacherApplications.as_view(),
        name="director-recruitment",
    ),
    path(
        "director/recruitment/<int:application_id>/",
        DirectorTeacherApplicationDetail.as_view(),
        name="director-recruitment-detail",
    ),
    path(
        "director/recruitment/<int:application_id>/cv/",
        DirectorTeacherCV.as_view(),
        name="director-recruitment-cv",
    ),
    path(
        "director/recruitment/<int:application_id>/decision/",
        DirectorTeacherDecision.as_view(),
        name="director-recruitment-decision",
    ),
    path(
        "director/partners/",
        DirectorPartners.as_view(),
        name="director-partners",
    ),
    path(
        "director/partners/<int:partner_id>/",
        DirectorPartnerDetail.as_view(),
        name="director-partner-detail",
    ),
    path(
        "director/partners/<int:partner_id>/students/",
        DirectorPartnerStudents.as_view(),
        name="director-partner-students",
    ),
    path(
        "director/partners/<int:partner_id>/decision/",
        DirectorPartnerDecision.as_view(),
        name="director-partner-decision",
    ),
    path(
        "director/decisions/",
        DirectorDecisionHistory.as_view(),
        name="director-decision-history",
    ),
]


# FTA_DIRECTOR_APPOINTMENTS_V1

from .director_appointments_api import (
    DirectorAppointmentOptions,
    DirectorAcademicAppointments,
    DirectorProfessionalAssignments,
    DirectorReplacementImpact,
)

urlpatterns += [
    path(
        "director/appointments/options/",
        DirectorAppointmentOptions.as_view(),
        name="director-appointment-options",
    ),
    path(
        "director/appointments/academic/",
        DirectorAcademicAppointments.as_view(),
        name="director-academic-appointments",
    ),
    path(
        "director/appointments/professional/",
        DirectorProfessionalAssignments.as_view(),
        name="director-professional-assignments",
    ),
    path(
        "director/appointments/academic/<int:appointment_id>/impact/",
        DirectorReplacementImpact.as_view(),
        name="director-replacement-impact",
    ),
]


# FTA_DIRECTOR_REPLACEMENT_ROUTE_V1

from .director_appointments_api import (
    DirectorAcademicReplacement,
)

urlpatterns += [
    path(
        "director/appointments/academic/<int:appointment_id>/replace/",
        DirectorAcademicReplacement.as_view(),
        name="director-academic-replacement",
    ),
]


# FTA_DIRECTOR_MEMBERSHIP_V1

from .director_membership_api import (
    DirectorMembershipOptions,
    DirectorTeacherMemberships,
)

urlpatterns += [
    path(
        "director/memberships/options/",
        DirectorMembershipOptions.as_view(),
        name="director-membership-options",
    ),
    path(
        "director/memberships/",
        DirectorTeacherMemberships.as_view(),
        name="director-teacher-memberships",
    ),
]


# FTA_DIRECTOR_TIMETABLE_V1

from .director_timetable_api import (
    DirectorTimetableOptions,
    DirectorTimetables,
    DirectorTimetableDetail,
    DirectorTimetableDecision,
)

urlpatterns += [
    path(
        "director/timetable/options/",
        DirectorTimetableOptions.as_view(),
        name="director-timetable-options",
    ),
    path(
        "director/timetable/",
        DirectorTimetables.as_view(),
        name="director-timetable-directory",
    ),
    path(
        "director/timetable/<int:timetable_id>/",
        DirectorTimetableDetail.as_view(),
        name="director-timetable-detail",
    ),
    path(
        "director/timetable/<int:timetable_id>/decision/",
        DirectorTimetableDecision.as_view(),
        name="director-timetable-decision",
    ),
]


# FTA_DIRECTOR_CURRICULUM_V1

from .director_curriculum_api import (
    DirectorCurriculumOverview,
    DirectorFormCurriculum,
    DirectorLessonDetail,
    DirectorLessonContentDecision,
)

urlpatterns += [
    path(
        "director/curriculum/",
        DirectorCurriculumOverview.as_view(),
        name="director-curriculum-overview",
    ),
    path(
        "director/curriculum/forms/<int:level_id>/",
        DirectorFormCurriculum.as_view(),
        name="director-form-curriculum",
    ),
    path(
        "director/curriculum/lessons/<int:lesson_id>/",
        DirectorLessonDetail.as_view(),
        name="director-lesson-detail",
    ),
    path(
        "director/curriculum/lessons/<int:lesson_id>/decision/",
        DirectorLessonContentDecision.as_view(),
        name="director-lesson-content-decision",
    ),
]


# FTA_DIRECTOR_MEDIA_V1

from .director_media_api import DirectorAcademicMedia

urlpatterns += [
    path(
        "director/curriculum/lessons/<int:lesson_id>/media/",
        DirectorAcademicMedia.as_view(),
        name="director-academic-media",
    ),
]


# FTA_DIRECTOR_PROFESSIONAL_V1

from .director_professional_api import (
    DirectorProfessionalOverview,
    DirectorProfessionalCourses,
    DirectorProfessionalCourseDetail,
    DirectorProfessionalStudents,
    DirectorProfessionalLesson,
    DirectorProfessionalCourseDecision,
    DirectorProfessionalLessonDecision,
)

urlpatterns += [
    path(
        "director/professional/overview/",
        DirectorProfessionalOverview.as_view(),
        name="director-professional-overview",
    ),
    path(
        "director/professional/courses/",
        DirectorProfessionalCourses.as_view(),
        name="director-professional-courses",
    ),
    path(
        "director/professional/courses/<int:course_id>/",
        DirectorProfessionalCourseDetail.as_view(),
        name="director-professional-course-detail",
    ),
    path(
        "director/professional/courses/<int:course_id>/students/",
        DirectorProfessionalStudents.as_view(),
        name="director-professional-students",
    ),
    path(
        "director/professional/courses/<int:course_id>/decision/",
        DirectorProfessionalCourseDecision.as_view(),
        name="director-professional-course-decision",
    ),
    path(
        "director/professional/lessons/<int:lesson_id>/",
        DirectorProfessionalLesson.as_view(),
        name="director-professional-lesson",
    ),
    path(
        "director/professional/lessons/<int:lesson_id>/decision/",
        DirectorProfessionalLessonDecision.as_view(),
        name="director-professional-lesson-decision",
    ),
]


# FTA_DIRECTOR_MULTIPLE_RESOURCES_V1

from .director_resources_api import (
    DirectorLessonResources,
    DirectorResourceDecision,
)

urlpatterns += [
    path(
        "director/resources/<str:programme>/<int:lesson_id>/",
        DirectorLessonResources.as_view(),
        name="director-lesson-resources",
    ),
    path(
        "director/resources/<str:programme>/<int:lesson_id>/<int:resource_id>/decision/",
        DirectorResourceDecision.as_view(),
        name="director-resource-decision",
    ),
]


# FTA_DIRECTOR_PRICING_V1

from .director_pricing_api import (
    DirectorProfessionalPricing,
    DirectorProfessionalPriceDetail,
)

urlpatterns += [
    path(
        "director/pricing/professional/",
        DirectorProfessionalPricing.as_view(),
        name="director-professional-pricing",
    ),
    path(
        "director/pricing/professional/<int:course_id>/",
        DirectorProfessionalPriceDetail.as_view(),
        name="director-professional-price-detail",
    ),
]


# FTA_DIRECTOR_TUITION_V1

from .director_tuition_api import (
    DirectorAcademicPricing,
    DirectorTuitionDecision,
)

urlpatterns += [
    path(
        "director/pricing/academic/",
        DirectorAcademicPricing.as_view(),
        name="director-academic-pricing",
    ),
    path(
        "director/pricing/<str:programme>/<int:object_id>/decision/",
        DirectorTuitionDecision.as_view(),
        name="director-tuition-decision",
    ),
]


# FTA_DIRECTOR_EXAMINATIONS_V1

from .director_examination_api import (
    DirectorExaminationOverview,
    DirectorExaminationDirectory,
    DirectorExaminationDetail,
)

urlpatterns += [
    path(
        "director/examinations/",
        DirectorExaminationOverview.as_view(),
        name="director-examination-overview",
    ),
    path(
        "director/examinations/<str:category>/",
        DirectorExaminationDirectory.as_view(),
        name="director-examination-directory",
    ),
    path(
        "director/examinations/<str:category>/<int:examination_id>/",
        DirectorExaminationDetail.as_view(),
        name="director-examination-detail",
    ),
]


# FTA_DIRECTOR_QUESTION_BANK_V1

from .director_question_bank_api import (
    DirectorAcademicQuestionBank,
)

urlpatterns += [
    path(
        "director/examinations/academic/<int:examination_id>/questions/",
        DirectorAcademicQuestionBank.as_view(),
        name="director-academic-question-bank",
    ),
]


# FTA_DIRECTOR_QUESTION_EDITOR_V1

from .director_question_editor_api import (
    DirectorAcademicQuestionDecision,
)

urlpatterns += [
    path(
        "director/examinations/academic/<int:examination_id>/questions/decision/",
        DirectorAcademicQuestionDecision.as_view(),
        name="director-academic-question-decision",
    ),
]


# FTA_DIRECTOR_EXAM_CONFIGURATION_V1

from .director_exam_configuration_api import (
    DirectorExamConfiguration,
)

urlpatterns += [
    path(
        "director/examinations/academic/<int:examination_id>/configuration/",
        DirectorExamConfiguration.as_view(),
        name="director-exam-configuration",
    ),
]


# FTA_DIRECTOR_EXAM_RESULTS_V1

from .director_exam_results_api import (
    DirectorAcademicExamResults,
    DirectorAcademicExamResultDetail,
)

urlpatterns += [
    path(
        "director/examination-results/academic/",
        DirectorAcademicExamResults.as_view(),
        name="director-academic-exam-results",
    ),
    path(
        "director/examination-results/academic/<int:attempt_id>/",
        DirectorAcademicExamResultDetail.as_view(),
        name="director-academic-exam-result-detail",
    ),
]

# FTA_EXAM_CENTRE_V1
from .director_exam_centre_api import DirectorExamRecords, DirectorExamValidation
urlpatterns += [
 path("director/exam-records/<str:category>/", DirectorExamRecords.as_view()),
 path("director/exam-validation/<str:category>/<int:examination_id>/", DirectorExamValidation.as_view()),
]

# FTA_REMOVE_TEACHER_V1
from .director_removal_api import DirectorRemoveTeacher
urlpatterns += [path("director/appointments/<str:programme>/<int:appointment_id>/remove/", DirectorRemoveTeacher.as_view())]

from .institutional_announcements import DirectorAnnouncements, RecipientAnnouncements
urlpatterns += [path("director/announcements/", DirectorAnnouncements.as_view()), path("announcements/", RecipientAnnouncements.as_view())]

from .director_financial_control import DirectorFinancialControl
urlpatterns += [path("director/financial-control/", DirectorFinancialControl.as_view())]

from .director_waiver_api import DirectorWaivers
urlpatterns += [path("director/tuition-waivers/", DirectorWaivers.as_view())]

from .director_profile_api import DirectorProfile
urlpatterns += [path("director/profile/", DirectorProfile.as_view())]

# FTA_USD_INTERNAL_V1
from .usd_withdrawal_api import urlpatterns as usd_withdrawal_urls
urlpatterns += usd_withdrawal_urls
from .usd_policy_api import DirectorUSDPolicy
urlpatterns += [path('director/usd-policy/', DirectorUSDPolicy.as_view())]

# FTA_CAMEROON_BENEFICIARY_V1
from .flutterwave_recipient_api import urlpatterns as flutterwave_recipient_urls
urlpatterns += flutterwave_recipient_urls

from .conversion_api import urlpatterns as conversion_urls
urlpatterns += conversion_urls
