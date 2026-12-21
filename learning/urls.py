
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

# FTA_LOCAL_PRO_PREVIEW_V1
from . import professional_preview_api
urlpatterns += [
    path('professional/preview/', professional_preview_api.Workspace.as_view()),
    path('professional/preview/lessons/<int:lesson_id>/', professional_preview_api.PreviewLesson.as_view()),
]


# FTA_PROFESSIONAL_QUIZ_API_V1
from . import professional_quiz_api

urlpatterns += [
    path(
        'professional/preview/lessons/<int:lesson_id>/assessment/',
        professional_quiz_api.AssessmentStatus.as_view(),
        name='professional-preview-quiz-status',
    ),
    path(
        'professional/preview/lessons/<int:lesson_id>/assessment/start/',
        professional_quiz_api.AssessmentStart.as_view(),
        name='professional-preview-quiz-start',
    ),
    path(
        'professional/preview/lessons/<int:lesson_id>/assessment/<int:attempt_id>/submit/',
        professional_quiz_api.AssessmentSubmit.as_view(),
        name='professional-preview-quiz-submit',
    ),
    path(
        'professional/preview/lessons/<int:lesson_id>/assessment/<int:attempt_id>/result/',
        professional_quiz_api.AssessmentResult.as_view(),
        name='professional-preview-quiz-result',
    ),
]


# FTA_PROFESSIONAL_QUIZ_DRAFT_V1
from .professional_quiz_draft_api import AssessmentDraft

urlpatterns += [
    path(
        'professional/preview/lessons/<int:lesson_id>/assessment/<int:attempt_id>/draft/',
        AssessmentDraft.as_view(),
        name='professional-preview-quiz-draft',
    ),
]


# FTA_PROFESSIONAL_RESULTS_V1
from learning.professional_results_api import AcademicResults

urlpatterns += [
    path(
        "professional/preview/results/",
        AcademicResults.as_view(),
        name="professional-preview-results",
    ),
]


# FTA_PROFESSIONAL_FINAL_API_V1
from learning import professional_final_api

urlpatterns += [
    path(
        "professional/preview/final-examination/",
        professional_final_api.FinalExaminationStatus.as_view(),
        name="professional-preview-final-status",
    ),
]


# FTA_FINAL_SESSION_URLS_V1

urlpatterns += [
    path(
        "professional/preview/final-examination/start/",
        professional_final_api.FinalExaminationStart.as_view(),
        name="professional-preview-final-start",
    ),
    path(
        "professional/preview/final-examination/<uuid:reference>/resume/",
        professional_final_api.FinalExaminationResume.as_view(),
        name="professional-preview-final-resume",
    ),
    path(
        "professional/preview/final-examination/<uuid:reference>/submit/",
        professional_final_api.FinalExaminationSubmit.as_view(),
        name="professional-preview-final-submit",
    ),
]


# FTA_FINAL_DRAFT_URL_V1

urlpatterns += [
    path(
        "professional/preview/final-examination/<uuid:reference>/draft/",
        professional_final_api.FinalExaminationDraft.as_view(),
        name="professional-preview-final-draft",
    ),
]


# FTA_PROFESSIONAL_PROJECT_API_V1

from django.urls import path
from django.db import transaction

from .professional_project_api import (
    ProjectStatusAPIView,
    ProjectStartAPIView,
    ProjectDetailAPIView,
    ProjectAttachmentAPIView,
    ProjectAttachmentDetailAPIView,
    ProjectSubmitAPIView,
    ProjectRevisionAPIView,
)

urlpatterns += [

    path(
        "professional/preview/project/",
        ProjectStatusAPIView.as_view(),
        name="professional-preview-project",
    ),

    path(
        "professional/preview/project/start/",
        ProjectStartAPIView.as_view(),
        name="professional-preview-project-start",
    ),

    path(
        "professional/preview/project/revision/",
        ProjectRevisionAPIView.as_view(),
        name="professional-preview-project-revision",
    ),

    path(
        "professional/preview/project/<uuid:reference>/",
        ProjectDetailAPIView.as_view(),
        name="professional-preview-project-detail",
    ),

    path(
        "professional/preview/project/"
        "<uuid:reference>/attachments/",
        transaction.non_atomic_requests(
            ProjectAttachmentAPIView.as_view()
        ),
        name="professional-preview-project-attachments",
    ),

    path(
        "professional/preview/project/"
        "<uuid:reference>/attachments/"
        "<uuid:attachment_reference>/",
        ProjectAttachmentDetailAPIView.as_view(),
        name="professional-preview-project-attachment",
    ),

    path(
        "professional/preview/project/"
        "<uuid:reference>/submit/",
        ProjectSubmitAPIView.as_view(),
        name="professional-preview-project-submit",
    ),

]


# FTA_PROJECT_HISTORY_ROUTE_V1

from .professional_project_api import ProjectHistoryAPIView

urlpatterns += [

    path(
        "professional/preview/project/history/",
        ProjectHistoryAPIView.as_view(),
        name="professional-preview-project-history",
    ),

]


# FTA_GRADUATION_PREVIEW_ROUTE_V1
urlpatterns += [
    path(
        'professional/preview/graduation/',
        professional_completion_api.PreviewGraduation.as_view(),
        name='professional-preview-graduation',
    ),
]


# FTA_PROFESSIONAL_DOCUMENT_ROUTES_V1
urlpatterns += [
    path(
        'professional/preview/graduation/<uuid:reference>/documents/<str:document_type>/',
        professional_completion_api.PreviewGraduationDocument.as_view(),
        name='professional-preview-graduation-document',
    ),
]


# FTA_PROFESSIONAL_NOTES_V1
from . import professional_notes_api

urlpatterns += [
    path(
        "professional/preview/lessons/<int:lesson_id>/notes/",
        professional_notes_api.Notes.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/notes/<int:note_id>/",
        professional_notes_api.NoteDetail.as_view(),
    ),
]


# FTA_PROFESSIONAL_COMMUNITY_API_V1
from . import professional_community_api as pro_community

urlpatterns += [
    path(
        "professional/preview/lessons/<int:lesson_id>/discussions/",
        pro_community.Discussions.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/discussions/<int:discussion_id>/replies/",
        pro_community.DiscussionReplies.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/reviews/",
        pro_community.Reviews.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/announcements/",
        pro_community.Announcements.as_view(),
    ),
]


# FTA_PROFESSIONAL_ACTIVITY_API_V1
from .professional_activity_api import (
    ProfessionalLabs,
    ProfessionalLabWorkspace,
    ProfessionalClassrooms,
    ProfessionalClassroomJoin,
)

urlpatterns += [
    path(
        "professional/preview/lessons/<int:lesson_id>/labs/",
        ProfessionalLabs.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/labs/<int:exercise_id>/",
        ProfessionalLabWorkspace.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/classrooms/",
        ProfessionalClassrooms.as_view(),
    ),
    path(
        "professional/preview/lessons/<int:lesson_id>/classrooms/<int:session_id>/join/",
        ProfessionalClassroomJoin.as_view(),
    ),
]


# FTA_UNIFIED_FACULTY_API_V1
from .faculty_api import FacultyOverview

urlpatterns += [
    path(
        "faculty/overview/",
        FacultyOverview.as_view(),
        name="faculty-overview",
    ),
]


# FTA_PROFESSIONAL_FACULTY_LIVE_V1

from .professional_faculty_live_api import (
    FacultyProfessionalCourses,
    FacultyProfessionalLessons,
    FacultyProfessionalClassrooms,
    FacultyProfessionalStart,
    FacultyProfessionalJoin,
)

urlpatterns += [
    path(
        "faculty/professional/courses/",
        FacultyProfessionalCourses.as_view(),
        name="faculty-professional-courses",
    ),
    path(
        "faculty/professional/courses/<int:course_id>/lessons/",
        FacultyProfessionalLessons.as_view(),
        name="faculty-professional-lessons",
    ),
    path(
        "faculty/professional/classrooms/",
        FacultyProfessionalClassrooms.as_view(),
        name="faculty-professional-classrooms",
    ),
    path(
        "faculty/professional/classrooms/<int:session_id>/start/",
        FacultyProfessionalStart.as_view(),
        name="faculty-professional-classroom-start",
    ),
    path(
        "faculty/professional/classrooms/<int:session_id>/join/",
        FacultyProfessionalJoin.as_view(),
        name="faculty-professional-classroom-join",
    ),
]


# FTA_PROFESSIONAL_CLASSROOM_END_ROUTE

from .professional_faculty_live_api import (
    FacultyProfessionalEnd,
)

urlpatterns += [
    path(
        "faculty/professional/classrooms/<int:session_id>/end/",
        FacultyProfessionalEnd.as_view(),
        name="faculty-professional-classroom-end",
    ),
]


# FTA_PROFESSIONAL_CLASSROOM_DASHBOARD_V1
from .professional_classroom_dashboard_api import (
    ProfessionalClassroomDashboard,
)

urlpatterns += [
    path(
        "professional/preview/classrooms/",
        ProfessionalClassroomDashboard.as_view(),
        name="professional-classroom-dashboard",
    ),
]


# FTA_PROFESSIONAL_PORTAL_V1
from .professional_portal_api import ProfessionalPortal

urlpatterns += [
    path(
        "professional/portal/",
        ProfessionalPortal.as_view(),
        name="professional-portal",
    ),
]


# FTA_SIGNATURE_DISCOVERY_V1
from .professional_discovery_api import ProfessionalDiscovery

urlpatterns += [
    path(
        "professional/preview/discovery/",
        ProfessionalDiscovery.as_view(),
        name="professional-signature-discovery",
    ),
]


# FTA_PROFESSIONAL_IDENTITY_V1
from .professional_identity_api import ProfessionalIdentity

urlpatterns += [
    path(
        "professional/identity/",
        ProfessionalIdentity.as_view(),
        name="professional-identity",
    ),
]

# FTA_RECRUITMENT_URLS
from django.urls import path
from . import recruitment_api
urlpatterns += [path("recruitment/register/", recruitment_api.Register.as_view()), path("recruitment/track/", recruitment_api.Track.as_view())]


# FTA_FACULTY_ACADEMIC_WORKSPACE_V1

from .faculty_academic_api import FacultyAcademicWorkspace

urlpatterns += [
    path(
        "faculty/academic/workspace/",
        FacultyAcademicWorkspace.as_view(),
        name="faculty-academic-workspace",
    ),
]


# FTA_FACULTY_LESSON_WORKSPACE_V1

from .faculty_lesson_api import (
    FacultyLessonWorkspace,
    FacultyLessonResourceUpload,
    FacultyLessonDiscussionReply,
)

urlpatterns += [
    path(
        "faculty/academic/lessons/<int:lesson_id>/",
        FacultyLessonWorkspace.as_view(),
    ),
    path(
        "faculty/academic/lessons/<int:lesson_id>/resources/",
        FacultyLessonResourceUpload.as_view(),
    ),
    path(
        "faculty/academic/lessons/<int:lesson_id>/discussions/<int:question_id>/reply/",
        FacultyLessonDiscussionReply.as_view(),
    ),
]


# FTA_TEACHER_DISCUSSION_CREATE_V1

from .faculty_lesson_api import FacultyLessonDiscussionCreate

urlpatterns += [
    path(
        "faculty/academic/lessons/<int:lesson_id>/discussions/",
        FacultyLessonDiscussionCreate.as_view(),
        name="faculty-lesson-discussion-create",
    ),
]


# FTA_FACULTY_PRACTICAL_V1

from .faculty_practical_api import (
    FacultyLessonPracticals,
    FacultyLessonPracticalResults,
    FacultyTermPracticalResults,
)

urlpatterns += [
    path(
        "faculty/academic/lessons/<int:lesson_id>/practicals/",
        FacultyLessonPracticals.as_view(),
        name="faculty-lesson-practicals",
    ),
    path(
        "faculty/academic/lessons/<int:lesson_id>/practicals/<int:exercise_id>/results/",
        FacultyLessonPracticalResults.as_view(),
        name="faculty-lesson-practical-results",
    ),
    path(
        "faculty/academic/lessons/<int:lesson_id>/practical-exam-results/",
        FacultyTermPracticalResults.as_view(),
        name="faculty-term-practical-results",
    ),
]


# FTA_FACULTY_PROFILE_V1

from .faculty_profile_api import FacultyProfile

urlpatterns += [
    path(
        "faculty/profile/",
        FacultyProfile.as_view(),
        name="faculty-profile",
    ),
]


# FTA_FACULTY_TIMETABLE_V1
from .student_schedule_api import StudentSchedule
from .faculty_timetable_api import FacultyTimetable

urlpatterns += [
    path(
        "faculty/timetable/",
        FacultyTimetable.as_view(),
        name="faculty-timetable",
    ),
]


# FTA_OFFICIAL_CLASSROOM_PREPARATION_ROUTE
from .faculty_timetable_api import (
    FacultyPrepareOfficialClassroom,
)

urlpatterns += [
    path(
        "faculty/timetable/<int:occurrence_id>/prepare/",
        FacultyPrepareOfficialClassroom.as_view(),
        name="faculty-timetable-prepare",
    ),
]


# FTA_RECRUITMENT_CURRICULUM_V1
from .recruitment_curriculum_api import RecruitmentCurriculum

urlpatterns += [
    path(
        "recruitment/curriculum/",
        RecruitmentCurriculum.as_view(),
        name="recruitment-curriculum",
    ),
]


# FTA_FACULTY_RECRUITMENT_ASSESSMENT_API_V1

from .faculty_recruitment_assessment_api import (
    FacultyRecruitmentAssessment,
)

urlpatterns += [
    path(
        "recruitment/assessments/",
        FacultyRecruitmentAssessment.as_view(),
        name="faculty-recruitment-assessments",
    ),
]


# FTA_FACULTY_QUALIFICATIONS_API_V1
from .faculty_qualifications_api import FacultyQualifications

urlpatterns += [
    path(
        "faculty/qualifications/",
        FacultyQualifications.as_view(),
        name="faculty-qualifications",
    ),
]

urlpatterns += [path("student/schedule/", StudentSchedule.as_view())]

# FTA_FACTORY_STUDENT_DELIVERY_V1
from learning.services.factory_delivery import factory_media, wrap_lesson_view

_fta_delivery_routes = {
    "student/lessons/<int:lesson_id>/": "academic",
    "professional/learning/enrollments/<int:enrollment_id>/lessons/<int:lesson_id>/": "professional",
    "professional/preview/lessons/<int:lesson_id>/": "professional",
}
for _fta_pattern in urlpatterns:
    _fta_programme = _fta_delivery_routes.get(str(_fta_pattern.pattern))
    if _fta_programme and hasattr(_fta_pattern, "callback"):
        _fta_pattern.callback = wrap_lesson_view(_fta_pattern.callback, _fta_programme)
urlpatterns += [
    path("factory-media/<str:programme>/<int:lesson_id>/<str:kind>/<int:entry_id>/",
         factory_media, name="fta-factory-media"),
]
