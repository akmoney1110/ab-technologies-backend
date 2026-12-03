
from django.urls import path, include
from .views import AcademicLiveChatAPIView
from .views import StudentAssessmentStatusAPIView
from .term_exam_views import (
    StudentTermExaminationsAPIView,
)
from .term_practical_api import (
    StudentPracticalExamWorkspaceAPIView,
    StudentPracticalExamSubmitAPIView,
    TeacherPracticalExamGradeAPIView,
    StudentPracticalExamTimeoutAPIView,
)

from .form_specialization_views import (
    StudentFormSpecializationOptionsAPIView,
    StudentFormSpecializationSelectAPIView,
)
from .student_academic_journey_views import StudentAcademicJourneyAPIView
from .views import ( 
    AcademicEnrollmentListCreateAPIView,StudentLabSubmitAPIView,StudentAcademicLiveSessionsAPIView,TeacherEndAcademicLiveSessionAPIView,TeacherRemoveLiveParticipantAPIView,
    StudentEnrollmentOptionsAPIView,StudentAssessmentStartAPIView,StudentAssessmentSubmitAPIView,
    LiveKitWebhookAPIView,StudentAcademicLessonAnnouncementsAPIView,StudentLessonQuestionsAPIView,
StudentQuestionAnswersAPIView,StudentAcademicLessonReviewsAPIView,LiveKitRecordingWebhookAPIView,
StudentAcademicLessonReviewDetailAPIView,TeacherStartAcademicLiveSessionAPIView,
StudentAcademicLessonReviewHelpfulAPIView,StudentLessonNotesAPIView,
StudentLessonNoteDetailAPIView,TeacherCreateAcademicLiveSessionAPIView,TeacherStartLiveRecordingAPIView,
    TeacherStopLiveRecordingAPIView,
    TeacherLiveRecordingListAPIView,
TeacherAcademicLessonReviewResponseAPIView,
TeacherAcademicLessonReviewModerationAPIView,TeacherJoinAcademicLiveSessionAPIView,
    StudentSelfEnrollmentAPIView,StudentLabLaunchAPIView,StudentLabWorkspaceAPIView,StudentJoinAcademicLiveSessionAPIView,
    MyAcademicEnrollmentAPIView,StudentAcademicLessonDetailAPIView,StudentAcademicLessonProgressAPIView,StudentLeaveAcademicLiveSessionAPIView
)
from .views import (
    StudentPracticalLaboratoriesAPIView,
    StudentTermLaboratoryAPIView,
    StudentPracticalExerciseDetailAPIView,
)
from .academic_dashboard import (
    StudentAcademicPerformanceAPIView,
    StudentAcademicDocumentDownloadAPIView,
)
from .views import TeacherAssessmentGradeAPIView
from .views import (
    StudentAcademicEligibilityAPIView,
)





urlpatterns = [
    # Administrator enrollment
    path(
        "academic-enrollments/",
        AcademicEnrollmentListCreateAPIView.as_view(),
        name="academic-enrollment-list-create",
    ),
    path(
    "student/lessons/<int:lesson_id>/announcements/",
    StudentAcademicLessonAnnouncementsAPIView.as_view(),
    name="student-academic-lesson-announcements",
),
    # ============================================================
# STUDENT DEDICATED PRACTICAL LABORATORIES
# ============================================================

    path(
    "student/labs/",
    StudentPracticalLaboratoriesAPIView.as_view(),
    name="student-practical-laboratories",
),

    path(
    "student/labs/terms/<int:term_id>/",
    StudentTermLaboratoryAPIView.as_view(),
    name="student-term-laboratory",
),

    path(
    "student/labs/terms/<int:term_id>/exercises/<int:exercise_id>/",
    StudentPracticalExerciseDetailAPIView.as_view(),
    name="student-practical-exercise-detail",
),
    path(
    "student/academic-journey/",
    StudentAcademicJourneyAPIView.as_view(),
    name="student-academic-journey",
),
# ============================================================
# STUDENT ACADEMIC PERFORMANCE
# ============================================================
    path(
    "student/assessments/<int:assessment_id>/status/",
    StudentAssessmentStatusAPIView.as_view(),
    name="student-assessment-status",
),
    path(
    "student/form-4-specializations/",
    StudentFormSpecializationOptionsAPIView.as_view(),
    name="student-form-4-specializations",
),
    path(
        "enrollment/",
        include("learning.enrollment_urls"),
    ),
    path(
    "student/form-4-specializations/select/",
    StudentFormSpecializationSelectAPIView.as_view(),
    name="student-form-4-specializations-select",
),
    path('academic/practical-exams/<int:attempt_id>/workspace/', StudentPracticalExamWorkspaceAPIView.as_view(), name='student-practical-exam-workspace'),
    path('academic/practical-exams/<int:attempt_id>/submit/', StudentPracticalExamSubmitAPIView.as_view(), name='student-practical-exam-submit'),
    path('academic/practical-exams/<int:attempt_id>/timeout/', StudentPracticalExamTimeoutAPIView.as_view(), name='student-practical-exam-timeout'),
    path('academic/practical-exams/<int:attempt_id>/grade/', TeacherPracticalExamGradeAPIView.as_view(), name='teacher-practical-exam-grade'),
    path(
    "student/enrollments/<int:enrollment_id>/academic-performance/",
    StudentAcademicPerformanceAPIView.as_view(),
    name="student-academic-performance",
),

# ============================================================
# SECURE ACADEMIC DOCUMENT DOWNLOAD
# ============================================================

    path(
    "student/academic-documents/<str:kind>/<int:document_id>/download/",
    StudentAcademicDocumentDownloadAPIView.as_view(),
    name="student-academic-document-download",
),

    path(
    "student/enrollments/<int:enrollment_id>/eligibility/",
    StudentAcademicEligibilityAPIView.as_view(),
    name="student-academic-eligibility",
),
    # Student enrollment journey
    path(
        "student/enrollment-options/",
        StudentEnrollmentOptionsAPIView.as_view(),
        name="student-enrollment-options",
    ),
    path(
        "student/enroll/",
        StudentSelfEnrollmentAPIView.as_view(),
        name="student-self-enroll",
    ),
    path(
    "student/enrollments/<int:enrollment_id>/term-examinations/",
    StudentTermExaminationsAPIView.as_view(),
    name="student-term-examinations",
),
    path(
    "teacher/assessments/attempts/<int:attempt_id>/grade/",
    TeacherAssessmentGradeAPIView.as_view(),
    name="teacher-assessment-grade",
),
    path(
    "livekit/webhook/",
    LiveKitWebhookAPIView.as_view(),
    name="livekit-webhook",
),


    path(
    "teacher/live-sessions/<int:session_id>/end/",
    TeacherEndAcademicLiveSessionAPIView.as_view(),
    name="teacher-live-session-end",
),
    path(
    "teacher/live-sessions/<int:session_id>/start/",
    TeacherStartAcademicLiveSessionAPIView.as_view(),
    name="teacher-live-session-start",
),
    path(
    "teacher/live-sessions/<int:session_id>/participants/<int:participant_id>/remove/",
    TeacherRemoveLiveParticipantAPIView.as_view(),
    name="teacher-live-participant-remove",
),
    path(
    "student/lessons/<int:lesson_id>/notes/",
    StudentLessonNotesAPIView.as_view(),
    name="student-lesson-notes",
),
    path(
    "teacher/live-sessions/<int:session_id>/chat/",
    AcademicLiveChatAPIView.as_view(),
    name="teacher-live-session-chat",
),

    path(
    "student/live-sessions/<int:session_id>/chat/",
    AcademicLiveChatAPIView.as_view(),
    name="student-live-session-chat",
),
    path(
    "teacher/live-sessions/",
    TeacherCreateAcademicLiveSessionAPIView.as_view(),
    name="teacher-live-session-create",
),
    path(
    "teacher/live-sessions/",
    TeacherCreateAcademicLiveSessionAPIView.as_view(),
    name="teacher-live-session-create",
),

    path(
        "teacher/live-sessions/<int:session_id>/chat/",
        AcademicLiveChatAPIView.as_view(),
        name="teacher-live-session-chat",
    ),

    path(
        "student/live-sessions/<int:session_id>/chat/",
        AcademicLiveChatAPIView.as_view(),
        name="student-live-session-chat",
    ),
    path(
    "student/notes/<int:note_id>/",
    StudentLessonNoteDetailAPIView.as_view(),
    name="student-lesson-note-detail",
),
    path(
    "student/lessons/<int:lesson_id>/progress/",
    StudentAcademicLessonProgressAPIView.as_view(),
    name="student-academic-lesson-progress",
),
    # ============================================================
# ACADEMIC LESSON REVIEWS
# ============================================================

    path(
    "student/lessons/<int:lesson_id>/reviews/",
    StudentAcademicLessonReviewsAPIView.as_view(),
    name="student-academic-lesson-reviews",
),
    path(
    "teacher/live-sessions/<int:session_id>/join/",
    TeacherJoinAcademicLiveSessionAPIView.as_view(),
    name="teacher-live-session-join",
),

    path(
    "student/reviews/<int:review_id>/",
    StudentAcademicLessonReviewDetailAPIView.as_view(),
    name="student-academic-lesson-review-detail",
),

    path(
    "student/reviews/<int:review_id>/helpful/",
    StudentAcademicLessonReviewHelpfulAPIView.as_view(),
    name="student-academic-lesson-review-helpful",
),
    path(
        "teacher/live-sessions/<int:session_id>/recording/start/",
        TeacherStartLiveRecordingAPIView.as_view(),
        name="teacher-live-recording-start",
    ),

    path(
        "teacher/live-sessions/<int:session_id>/recording/stop/",
        TeacherStopLiveRecordingAPIView.as_view(),
        name="teacher-live-recording-stop",
    ),

    path(
        "teacher/live-sessions/<int:session_id>/recordings/",
        TeacherLiveRecordingListAPIView.as_view(),
        name="teacher-live-recording-list",
    ),

    path(
        "livekit/recording-webhook/",
        LiveKitRecordingWebhookAPIView.as_view(),
        name="livekit-recording-webhook",
    ),

    path(
    "teacher/reviews/<int:review_id>/respond/",
    TeacherAcademicLessonReviewResponseAPIView.as_view(),
    name="teacher-academic-lesson-review-response",
),

    path(
    "teacher/reviews/<int:review_id>/moderate/",
    TeacherAcademicLessonReviewModerationAPIView.as_view(),
    name="teacher-academic-lesson-review-moderation",
),
    
    path(
        "student/my-enrollment/",
        MyAcademicEnrollmentAPIView.as_view(),
        name="student-my-enrollment",
    ),
    path(
    "student/assessments/<int:assessment_id>/start/",
    StudentAssessmentStartAPIView.as_view(),
    name="student-assessment-start",
),




    path(
    "teacher/live-sessions/<int:session_id>/end/",
    TeacherEndAcademicLiveSessionAPIView.as_view(),
    name="teacher-live-session-end",
),

    path(
    "teacher/live-sessions/<int:session_id>/participants/<int:participant_id>/remove/",
    TeacherRemoveLiveParticipantAPIView.as_view(),
    name="teacher-live-participant-remove",
),  
    path(
    "student/assessments/attempts/<int:attempt_id>/submit/",
    StudentAssessmentSubmitAPIView.as_view(),
    name="student-assessment-submit",
),
    path(
    "student/labs/<int:exercise_id>/launch/",
    StudentLabLaunchAPIView.as_view(),
    name="student-lab-launch",
),

    path(
    "student/labs/sessions/<int:session_id>/workspace/",
    StudentLabWorkspaceAPIView.as_view(),
    name="student-lab-workspace",
),

    path(
    "student/labs/sessions/<int:session_id>/submit/",
    StudentLabSubmitAPIView.as_view(),
    name="student-lab-submit",
),
    path(
    "student/live-sessions/",
    StudentAcademicLiveSessionsAPIView.as_view(),
    name="student-live-sessions",
),
    path(
    "student/live-sessions/<int:session_id>/leave/",
    StudentLeaveAcademicLiveSessionAPIView.as_view(),
    name="student-live-session-leave",
),



    path(
    "student/live-sessions/<int:session_id>/join/",
    StudentJoinAcademicLiveSessionAPIView.as_view(),
    name="student-join-live-session",
),
    path(
    "student/lessons/<int:lesson_id>/questions/",
    StudentLessonQuestionsAPIView.as_view(),
    name="student-lesson-questions",
),

    path(
    "student/questions/<int:question_id>/answers/",
    StudentQuestionAnswersAPIView.as_view(),
    name="student-question-answers",
),
    path(
    "student/lessons/<int:lesson_id>/",
    StudentAcademicLessonDetailAPIView.as_view(),
    name="student-academic-lesson-detail",
),
]

from django.urls import include as admission_include
urlpatterns += [path("academic/admission/", admission_include("learning.admission_urls"))]

from .pathway_api import PathwayPreference
urlpatterns += [path("admission/pathway/", PathwayPreference.as_view(), name="learning-admission-pathway")]

from . import professional_admission_api as professional_api
urlpatterns += [
    path('professional/admission/catalog/', professional_api.Catalog.as_view()),
    path('professional/admission/profile/', professional_api.Profile.as_view()),
    path('professional/admission/applications/', professional_api.Applications.as_view()),
    path('professional/admission/applications/<uuid:reference>/', professional_api.Detail.as_view()),
    path('professional/admission/applications/<uuid:reference>/cancel/', professional_api.Cancel.as_view()),
]

from . import professional_exam_api
urlpatterns += [
    path('professional/admission/applications/<uuid:reference>/entrance/', professional_exam_api.Entrance.as_view()),
    path('professional/admission/applications/<uuid:reference>/entrance/<uuid:attempt>/submit/', professional_exam_api.Submit.as_view()),
]

from . import professional_billing_api
urlpatterns += [
    path('professional/admission/applications/<uuid:reference>/quote/', professional_billing_api.Quote.as_view()),
    path('professional/admission/applications/<uuid:reference>/invoices/', professional_billing_api.Invoices.as_view()),
]

from . import professional_payment_api
urlpatterns += [
    path('professional/admission/invoices/<uuid:reference>/checkout/', professional_payment_api.Checkout.as_view()),
    path('professional/admission/payments/<uuid:reference>/verify/', professional_payment_api.Verify.as_view()),
]

from . import professional_learning_api
urlpatterns += [
    path('professional/learning/enrollments/', professional_learning_api.Enrollments.as_view()),
    path('professional/learning/enrollments/<int:enrollment_id>/curriculum/', professional_learning_api.Curriculum.as_view()),
    path('professional/learning/enrollments/<int:enrollment_id>/lessons/<int:lesson_id>/', professional_learning_api.LessonDetail.as_view()),
]

from . import professional_progress_api
urlpatterns += [
    path('professional/learning/enrollments/<int:enrollment_id>/progress/', professional_progress_api.Progress.as_view()),
    path('professional/learning/enrollments/<int:enrollment_id>/lessons/<int:lesson_id>/progress/', professional_progress_api.Progress.as_view()),
]

from . import professional_assessment_api
urlpatterns += [
    path('professional/learning/enrollments/<int:enrollment_id>/assessments/', professional_assessment_api.Catalog.as_view()),
    path('professional/learning/enrollments/<int:enrollment_id>/assessments/<int:assessment_id>/start/', professional_assessment_api.Start.as_view()),
    path('professional/learning/enrollments/<int:enrollment_id>/assessment-attempts/<uuid:reference>/submit/', professional_assessment_api.Submit.as_view()),
]

from . import professional_completion_api
urlpatterns += [
    path('professional/learning/enrollments/<int:enrollment_id>/completion/', professional_completion_api.Completion.as_view()),
]

from . import institutional_verification_api
urlpatterns += [
    path('documents/verify/', institutional_verification_api.VerifyDocument.as_view()),
]

from . import institutional_download_api
urlpatterns += [
    path('documents/<uuid:reference>/download/', institutional_download_api.DocumentDownload.as_view()),
    path('documents/invoices/<str:division>/<uuid:reference>/download/', institutional_download_api.InvoiceDownload.as_view()),
]
