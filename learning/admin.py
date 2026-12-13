
from django.contrib import admin
from django.utils import timezone
from django.contrib import admin

from .models import TermPracticalLab
from .models import (
    # Professional training
    TrainingCategory,
    Course,
    CourseModule,
    Lesson,
    Enrollment,
    LessonProgress,
    Quiz,
    Question,
    QuestionOption,
    QuizAttempt,
    QuizAnswer,
    LiveSession,
    Certificate,
    CorporateTrainingRequest,

    # School and academic structure
    SchoolProfile,
    SchoolMembership,
    AcademicProgramme,
    CurriculumVersion,
    AcademicLevel,
    AcademicYear,
    AcademicClass,
    AcademicTerm,
    AcademicSubject,
    AcademicModule,
    AcademicLesson,

    # Academic enrolment and progress
    AcademicEnrollment,
    AcademicLessonProgress,
    AcademicProgression,

    # Attendance
    AcademicAttendanceSession,
    AcademicAttendanceRecord,

    # Assessments and examinations
    AcademicAssessment,
    AcademicGrade,
    AcademicQuestion,
    AcademicQuestionOption,
    AcademicAssessmentAttempt,
    AcademicStudentAnswer,

    # Teaching and assignments
    AcademicTeachingAssignment,
    AcademicAssignment,
    AcademicSubmission,
    AcademicClassAnnouncement,
    AcademicLessonResource,

    # Grading and results
    AcademicGradingScale,
    AcademicGradeBoundary,
    AcademicReportCard,
    AcademicTranscript,

    # Timetable and live learning
    AcademicTimetableEntry,
    AcademicLiveSession,

    # Certificates
    AcademicCertificate,

    # Virtual practice lab
    LabEnvironment,
    LabExercise,
    LabSession,
    LabSubmission,
)


# ============================================================
# ADMIN SITE
# ============================================================

admin.site.site_header = "AB Tech Bridge Academy"
admin.site.site_title = "AB Tech Bridge Academy Admin"
admin.site.index_title = "Academy Management Portal"


# ============================================================
# REUSABLE ADMIN ACTIONS
# ============================================================

@admin.action(description="Publish selected records")
def publish_selected(modeladmin, request, queryset):
    queryset.update(is_published=True)


@admin.action(description="Unpublish selected records")
def unpublish_selected(modeladmin, request, queryset):
    queryset.update(is_published=False)


@admin.action(description="Activate selected records")
def activate_selected(modeladmin, request, queryset):
    queryset.update(is_active=True)


@admin.action(description="Deactivate selected records")
def deactivate_selected(modeladmin, request, queryset):
    queryset.update(is_active=False)


@admin.action(description="Mark selected certificates as valid")
def validate_certificates(modeladmin, request, queryset):
    queryset.update(is_valid=True)


@admin.action(description="Revoke selected certificates")
def revoke_certificates(modeladmin, request, queryset):
    queryset.update(is_valid=False)


# ============================================================
# PROFESSIONAL TRAINING
# ============================================================

class CourseModuleInline(admin.TabularInline):
    model = CourseModule
    extra = 1
    fields = (
        "title",
        "order",
        "is_published",
    )
    show_change_link = True


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1
    fields = (
        "title",
        "lesson_type",
        "duration_minutes",
        "order",
        "is_free_preview",
        "is_published",
    )
    show_change_link = True


class QuestionOptionInline(admin.TabularInline):
    model = QuestionOption
    extra = 2
    fields = (
        "text",
        "is_correct",
        "order",
    )


class QuizQuestionInline(admin.StackedInline):
    model = Question
    extra = 1
    fields = (
        "question",
        "question_type",
        "points",
        "order",
        "explanation",
    )
    show_change_link = True


class QuizAnswerInline(admin.TabularInline):
    model = QuizAnswer
    extra = 0
    readonly_fields = (
        "question",
        "selected_option",
        "answer_text",
        "is_correct",
        "points_awarded",
    )
    can_delete = False


@admin.register(TrainingCategory)
class TrainingCategoryAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "is_active",
        "course_total",
        "created_at",
        "updated_at",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at", "updated_at")
    actions = [activate_selected, deactivate_selected]

    @admin.display(description="Courses")
    def course_total(self, obj):
        return obj.courses.count()


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "instructor",
        "difficulty",
        "course_type",
        "price",
        "is_free",
        "status",
        "is_featured",
        "module_total",
        "student_total",
        "created_at",
    )
    list_filter = (
        "category",
        "difficulty",
        "course_type",
        "status",
        "is_free",
        "is_featured",
    )
    search_fields = (
        "title",
        "description",
        "short_description",
        "instructor__email",
        "instructor__first_name",
        "instructor__last_name",
    )
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = (
        "created_at",
        "updated_at",
        "module_total",
        "lesson_total",
        "student_total",
    )
    autocomplete_fields = ("category", "instructor")
    inlines = [CourseModuleInline]
    list_per_page = 30

    fieldsets = (
        ("Course Information", {
            "fields": (
                "title",
                "slug",
                "category",
                "short_description",
                "description",
                "thumbnail",
            )
        }),
        ("Instructor and Delivery", {
            "fields": (
                "instructor",
                "difficulty",
                "course_type",
                "duration_hours",
            )
        }),
        ("Pricing and Enrolment", {
            "fields": (
                "price",
                "is_free",
                "enrollment_limit",
            )
        }),
        ("Publishing", {
            "fields": (
                "status",
                "is_featured",
                "published_at",
            )
        }),
        ("Course Statistics", {
            "fields": (
                "module_total",
                "lesson_total",
                "student_total",
            )
        }),
        ("Timestamps", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )

    @admin.display(description="Modules")
    def module_total(self, obj):
        return obj.modules.count()

    @admin.display(description="Lessons")
    def lesson_total(self, obj):
        return obj.lesson_count

    @admin.display(description="Students")
    def student_total(self, obj):
        return obj.enrollments.count()


@admin.register(CourseModule)
class CourseModuleAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "course",
        "order",
        "is_published",
        "lesson_total",
        "created_at",
    )
    list_filter = (
        "is_published",
        "course",
    )
    search_fields = (
        "title",
        "description",
        "course__title",
    )
    autocomplete_fields = ("course",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [LessonInline]
    actions = [publish_selected, unpublish_selected]
    list_per_page = 30

    @admin.display(description="Lessons")
    def lesson_total(self, obj):
        return obj.lessons.count()


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "module",
        "course_name",
        "lesson_type",
        "duration_minutes",
        "order",
        "is_free_preview",
        "is_published",
    )
    list_filter = (
        "lesson_type",
        "is_free_preview",
        "is_published",
        "module__course",
    )
    search_fields = (
        "title",
        "description",
        "module__title",
        "module__course__title",
    )
    autocomplete_fields = ("module",)
    readonly_fields = ("created_at", "updated_at")
    actions = [publish_selected, unpublish_selected]
    list_per_page = 40

    fieldsets = (
        ("Lesson Information", {
            "fields": (
                "module",
                "title",
                "description",
                "lesson_type",
                "order",
            )
        }),
        ("Learning Content", {
            "fields": (
                "content",
                "video_url",
                "resource_file",
                "duration_minutes",
            )
        }),
        ("Access and Publishing", {
            "fields": (
                "is_free_preview",
                "is_published",
            )
        }),
        ("Timestamps", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )

    @admin.display(description="Course")
    def course_name(self, obj):
        return obj.module.course


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "course",
        "status",
        "progress_percentage",
        "enrolled_at",
        "started_at",
        "completed_at",
    )
    list_filter = (
        "status",
        "course",
        "enrolled_at",
    )
    search_fields = (
        "user__email",
        "user__first_name",
        "user__last_name",
        "course__title",
    )
    readonly_fields = (
        "enrolled_at",
        "started_at",
        "completed_at",
    )
    autocomplete_fields = ("user", "course")
    date_hierarchy = "enrolled_at"
    list_per_page = 50


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = (
        "enrollment",
        "student_name",
        "course_name",
        "lesson",
        "progress_percentage",
        "completed",
        "last_position_seconds",
        "updated_at",
    )
    list_filter = (
        "completed",
        "lesson__module__course",
        "updated_at",
    )
    search_fields = (
        "enrollment__user__email",
        "enrollment__user__first_name",
        "enrollment__user__last_name",
        "lesson__title",
    )
    readonly_fields = (
        "started_at",
        "completed_at",
        "updated_at",
    )
    autocomplete_fields = ("enrollment", "lesson")
    date_hierarchy = "updated_at"

    @admin.display(description="Student")
    def student_name(self, obj):
        return obj.enrollment.user

    @admin.display(description="Course")
    def course_name(self, obj):
        return obj.enrollment.course


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "lesson",
        "passing_score",
        "max_attempts",
        "time_limit_minutes",
        "question_total",
        "is_published",
    )
    list_filter = (
        "is_published",
        "lesson__module__course",
    )
    search_fields = (
        "title",
        "description",
        "lesson__title",
    )
    autocomplete_fields = ("lesson",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [QuizQuestionInline]
    actions = [publish_selected, unpublish_selected]

    @admin.display(description="Questions")
    def question_total(self, obj):
        return obj.questions.count()


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        "question_preview",
        "quiz",
        "question_type",
        "points",
        "order",
        "option_total",
    )
    list_filter = (
        "question_type",
        "quiz",
    )
    search_fields = (
        "question",
        "quiz__title",
    )
    autocomplete_fields = ("quiz",)
    inlines = [QuestionOptionInline]

    @admin.display(description="Question")
    def question_preview(self, obj):
        return obj.question[:100]

    @admin.display(description="Options")
    def option_total(self, obj):
        return obj.options.count()


@admin.register(QuestionOption)
class QuestionOptionAdmin(admin.ModelAdmin):
    list_display = (
        "text",
        "question",
        "quiz_name",
        "is_correct",
        "order",
    )
    list_filter = (
        "is_correct",
        "question__quiz",
    )
    search_fields = (
        "text",
        "question__question",
        "question__quiz__title",
    )
    autocomplete_fields = ("question",)

    @admin.display(description="Quiz")
    def quiz_name(self, obj):
        return obj.question.quiz


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "enrollment",
        "quiz",
        "attempt_number",
        "score",
        "status",
        "started_at",
        "completed_at",
    )
    list_filter = (
        "status",
        "quiz",
        "started_at",
    )
    search_fields = (
        "enrollment__user__email",
        "enrollment__user__first_name",
        "enrollment__user__last_name",
        "quiz__title",
    )
    readonly_fields = ("started_at", "completed_at")
    inlines = [QuizAnswerInline]
    date_hierarchy = "started_at"


@admin.register(QuizAnswer)
class QuizAnswerAdmin(admin.ModelAdmin):
    list_display = (
        "attempt",
        "question",
        "selected_option",
        "is_correct",
        "points_awarded",
    )
    list_filter = (
        "is_correct",
        "attempt__quiz",
    )
    search_fields = (
        "attempt__enrollment__user__email",
        "question__question",
    )
    autocomplete_fields = (
        "attempt",
        "question",
        "selected_option",
    )


@admin.register(LiveSession)
class LiveSessionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "course",
        "scheduled_start",
        "scheduled_end",
        "is_recorded",
    )
    list_filter = (
        "course",
        "is_recorded",
        "scheduled_start",
    )
    search_fields = (
        "title",
        "description",
        "course__title",
    )
    autocomplete_fields = ("course",)
    date_hierarchy = "scheduled_start"


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = (
        "certificate_number",
        "enrollment",
        "issued_at",
        "is_valid",
    )
    list_filter = (
        "is_valid",
        "issued_at",
    )
    search_fields = (
        "certificate_number",
        "verification_code",
        "enrollment__user__email",
    )
    readonly_fields = ("issued_at",)
    autocomplete_fields = ("enrollment",)
    actions = [validate_certificates, revoke_certificates]
    date_hierarchy = "issued_at"


@admin.register(CorporateTrainingRequest)
class CorporateTrainingRequestAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "organization",
        "course",
        "number_of_participants",
        "preferred_start_date",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "course",
        "created_at",
    )
    search_fields = (
        "title",
        "description",
        "organization__name",
        "requested_by__email",
    )
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = (
        "organization",
        "course",
        "requested_by",
    )
    date_hierarchy = "created_at"


# ============================================================
# ACADEMIC INLINE CLASSES
# ============================================================

class CurriculumVersionInline(admin.TabularInline):
    model = CurriculumVersion
    extra = 1
    fields = (
        "version",
        "is_active",
    )
    show_change_link = True


class AcademicLevelInline(admin.TabularInline):
    model = AcademicLevel
    extra = 1
    fields = (
        "name",
        "code",
        "order",
        "is_active",
    )
    show_change_link = True


class AcademicTermInline(admin.TabularInline):
    model = AcademicTerm
    extra = 1
    fields = (
        "name",
        "term_number",
    )
    show_change_link = True


class AcademicSubjectInline(admin.TabularInline):
    model = AcademicSubject
    extra = 1
    fields = (
        "name",
        "code",
        "order",
        "is_required",
    )
    show_change_link = True


class AcademicModuleInline(admin.TabularInline):
    model = AcademicModule
    extra = 1
    fields = (
        "title",
        "order",
        "is_published",
    )
    show_change_link = True


class AcademicLessonInline(admin.TabularInline):
    model = AcademicLesson
    extra = 1
    fields = (
        "title",
        "lesson_type",
        "duration_minutes",
        "order",
        "is_published",
    )
    show_change_link = True


class AcademicLessonResourceInline(admin.TabularInline):
    model = AcademicLessonResource
    extra = 1
    fields = (
        "title",
        "resource_type",
        "file",
        "external_url",
        "order",
        "is_downloadable",
        "is_published",
    )
    show_change_link = True


class AcademicGradeBoundaryInline(admin.TabularInline):
    model = AcademicGradeBoundary
    extra = 1
    fields = (
        "grade_letter",
        "minimum_score",
        "maximum_score",
        "remark",
        "order",
    )


class AcademicQuestionOptionInline(admin.TabularInline):
    model = AcademicQuestionOption
    extra = 2
    fields = (
        "text",
        "is_correct",
        "order",
    )


class AcademicAssessmentQuestionInline(admin.StackedInline):
    model = AcademicQuestion
    extra = 1
    fields = (
        "question",
        "question_type",
        "points",
        "order",
        "explanation",
    )
    show_change_link = True


class AcademicStudentAnswerInline(admin.TabularInline):
    model = AcademicStudentAnswer
    extra = 0
    readonly_fields = (
        "question",
        "answer_text",
        "is_correct",
        "points_awarded",
        "teacher_feedback",
    )
    can_delete = False


class AcademicAttendanceRecordInline(admin.TabularInline):
    model = AcademicAttendanceRecord
    extra = 0
    fields = (
        "enrollment",
        "status",
        "remarks",
        "recorded_at",
    )
    readonly_fields = ("recorded_at",)
    show_change_link = True


class AcademicSubmissionInline(admin.TabularInline):
    model = AcademicSubmission
    extra = 0
    fields = (
        "enrollment",
        "submitted_at",
        "status",
        "marks_obtained",
        "graded_by",
        "graded_at",
    )
    readonly_fields = (
        "submitted_at",
        "graded_at",
    )
    show_change_link = True


class LabSubmissionInline(admin.TabularInline):
    model = LabSubmission
    extra = 0
    fields = (
        "score",
        "feedback",
        "submitted_at",
    )
    readonly_fields = ("submitted_at",)
    show_change_link = True


# ============================================================
# SCHOOL SETUP
# ============================================================

@admin.register(SchoolProfile)
class SchoolProfileAdmin(admin.ModelAdmin):
    list_display = (
        "organization",
        "is_abtechbridge_school",
        "created_at",
    )
    list_filter = ("is_abtechbridge_school",)
    search_fields = (
        "organization__name",
    )
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("organization",)
    inlines = [ ]


@admin.register(SchoolMembership)
class SchoolMembershipAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "organization",
        "role",
        "is_active",
        "joined_at",
    )
    list_filter = (
        "role",
        "is_active",
        "organization",
    )
    search_fields = (
        "user__email",
        "user__first_name",
        "user__last_name",
        "organization__name",
    )
    readonly_fields = ("joined_at",)
    autocomplete_fields = ("organization", "user")
    list_per_page = 50


# ============================================================
# PROGRAMMES AND CURRICULUM
# ============================================================

@admin.register(AcademicProgramme)
class AcademicProgrammeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "programme_type",
        "school",
        "is_active",
        "level_total",
        "curriculum_total",
        "created_at",
    )
    list_filter = (
        "programme_type",
        "is_active",
        "school",
    )
    search_fields = (
        "name",
        "description",
        "school__organization__name",
    )
    autocomplete_fields = ("school",)
    readonly_fields = ("created_at",)
    inlines = [
        CurriculumVersionInline,
        AcademicLevelInline,
    ]
    actions = [activate_selected, deactivate_selected]

    @admin.display(description="Levels")
    def level_total(self, obj):
        return obj.levels.count()

    @admin.display(description="Curriculum versions")
    def curriculum_total(self, obj):
        return obj.curriculum_versions.count()


@admin.register(CurriculumVersion)
class CurriculumVersionAdmin(admin.ModelAdmin):
    list_display = (
        "programme",
        "version",
        "is_active",
        "term_total",
        "created_at",
    )
    list_filter = (
        "is_active",
        "programme",
    )
    search_fields = (
        "version",
        "description",
        "programme__name",
    )
    autocomplete_fields = ("programme",)
    readonly_fields = ("created_at",)
    inlines = [AcademicTermInline]
    actions = [activate_selected, deactivate_selected]

    @admin.display(description="Terms")
    def term_total(self, obj):
        return obj.terms.count()


@admin.register(AcademicLevel)
class AcademicLevelAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "programme",
        "code",
        "order",
        "is_active",
        "term_total",
        "class_total",
    )
    list_filter = (
        "programme",
        "is_active",
    )
    search_fields = (
        "name",
        "code",
        "programme__name",
    )
    autocomplete_fields = ("programme",)

    @admin.display(description="Terms")
    def term_total(self, obj):
        return obj.terms.count()

    @admin.display(description="Classes")
    def class_total(self, obj):
        return obj.classes.count()


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "organization",
        "start_date",
        "end_date",
        "status",
        "class_total",
        "enrollment_total",
    )
    list_filter = (
        "status",
        "organization",
        "start_date",
    )
    search_fields = (
        "name",
        "organization__name",
    )
    readonly_fields = ("created_at",)
    autocomplete_fields = ("organization",)
    date_hierarchy = "start_date"

    @admin.display(description="Classes")
    def class_total(self, obj):
        return obj.classes.count()

    @admin.display(description="Enrolments")
    def enrollment_total(self, obj):
        return obj.enrollments.count()


@admin.register(AcademicClass)
class AcademicClassAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "organization",
        "academic_year",
        "level",
        "curriculum",
        "class_teacher",
        "capacity",
        "student_total",
        "is_active",
    )
    list_filter = (
        "organization",
        "academic_year",
        "level__programme",
        "level",
        "is_active",
    )
    search_fields = (
        "name",
        "organization__name",
        "level__name",
        "class_teacher__email",
        "class_teacher__first_name",
        "class_teacher__last_name",
    )
    autocomplete_fields = (
        "organization",
        "academic_year",
        "level",
        "curriculum",
        "class_teacher",
    )
    readonly_fields = ("created_at",)
    list_per_page = 40

    @admin.display(description="Students")
    def student_total(self, obj):
        return obj.students.count()


@admin.register(AcademicTerm)
class AcademicTermAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "level",
        "curriculum",
        "term_number",
        "subject_total",
    )
    list_filter = (
        "curriculum__programme",
        "level",
        "curriculum",
        "term_number",
    )
    search_fields = (
        "name",
        "level__name",
        "curriculum__version",
    )
    autocomplete_fields = ("curriculum", "level")
    inlines = [AcademicSubjectInline]

    @admin.display(description="Subjects")
    def subject_total(self, obj):
        return obj.subjects.count()


@admin.register(AcademicSubject)
class AcademicSubjectAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "term",
        "level_name",
        "code",
        "order",
        "is_required",
        "module_total",
    )
    list_filter = (
        "term__curriculum__programme",
        "term__level",
        "term",
        "is_required",
    )
    search_fields = (
        "name",
        "code",
        "term__name",
        "term__level__name",
    )
    autocomplete_fields = ("term",)
    inlines = [AcademicModuleInline]

    @admin.display(description="Level")
    def level_name(self, obj):
        return obj.term.level

    @admin.display(description="Modules")
    def module_total(self, obj):
        return obj.modules.count()


@admin.register(AcademicModule)
class AcademicModuleAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "subject",
        "level_name",
        "order",
        "is_published",
        "lesson_total",
    )
    list_filter = (
        "is_published",
        "subject__term__level",
        "subject__term__curriculum__programme",
    )
    search_fields = (
        "title",
        "description",
        "subject__name",
    )
    autocomplete_fields = ("subject",)
    inlines = [AcademicLessonInline]
    actions = [publish_selected, unpublish_selected]

    @admin.display(description="Level")
    def level_name(self, obj):
        return obj.subject.term.level

    @admin.display(description="Lessons")
    def lesson_total(self, obj):
        return obj.lessons.count()


@admin.register(AcademicLesson)
class AcademicLessonAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "module",
        "subject_name",
        "level_name",
        "lesson_type",
        "duration_minutes",
        "order",
        "is_published",
        "resource_total",
        "lab_total",
    )
    list_filter = (
        "lesson_type",
        "is_published",
        "module__subject__term__level",
        "module__subject__term__curriculum__programme",
    )
    search_fields = (
        "title",
        "description",
        "content",
        "module__title",
        "module__subject__name",
    )
    autocomplete_fields = ("module",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [AcademicLessonResourceInline]
    actions = [publish_selected, unpublish_selected]
    list_per_page = 40

    fieldsets = (
        ("Lesson Details", {
            "fields": (
                "module",
                "title",
                "description",
                "lesson_type",
                "order",
            )
        }),
        ("Learning Materials", {
            "fields": (
                "content",
                "video_url",
                "resource_file",
                "duration_minutes",
            )
        }),
        ("Publishing", {
            "fields": ("is_published",)
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at")
        }),
    )

    @admin.display(description="Subject")
    def subject_name(self, obj):
        return obj.module.subject

    @admin.display(description="Level")
    def level_name(self, obj):
        return obj.module.subject.term.level

    @admin.display(description="Resources")
    def resource_total(self, obj):
        return obj.resources.count()

    @admin.display(description="Lab exercises")
    def lab_total(self, obj):
        return obj.lab_exercises.count()


# ============================================================
# ACADEMIC ENROLMENT AND STUDENT PROGRESS
# ============================================================

@admin.register(AcademicEnrollment)
class AcademicEnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "organization",
        "level",
        "academic_class",
        "academic_year",
        "learning_mode",
        "status",
        "progress_percentage",
        "completed_lessons",
        "total_lessons",
        "enrolled_at",
    )
    list_filter = (
        "organization",
        "level__programme",
        "level",
        "academic_year",
        "learning_mode",
        "status",
    )
    search_fields = (
        "student__email",
        "student__first_name",
        "student__last_name",
        "organization__name",
        "academic_class__name",
        "level__name",
    )
    autocomplete_fields = (
        "organization",
        "student",
        "level",
        "curriculum",
        "academic_year",
        "academic_class",
    )
    readonly_fields = (
        "enrolled_at",
        "last_activity_at",
        "completed_at",
    )
    date_hierarchy = "enrolled_at"
    list_per_page = 50

    fieldsets = (
        ("Student", {
            "fields": (
                "organization",
                "student",
                "level",
                "curriculum",
                "academic_year",
                "academic_class",
            )
        }),
        ("Learning Configuration", {
            "fields": (
                "learning_mode",
                "status",
            )
        }),
        ("Learning Progress", {
            "fields": (
                "progress_percentage",
                "total_lessons",
                "completed_lessons",
                "total_learning_minutes",
                "last_activity_at",
            )
        }),
        ("Enrolment Dates", {
            "fields": (
                "enrolled_at",
                "completed_at",
            )
        }),
    )


@admin.register(AcademicLessonProgress)
class AcademicLessonProgressAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "level",
        "lesson",
        "progress_percentage",
        "completed",
        "time_spent_seconds",
        "last_position_seconds",
        "updated_at",
    )
    list_filter = (
        "completed",
        "lesson__module__subject__term__level",
        "updated_at",
    )
    search_fields = (
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "lesson__title",
    )
    autocomplete_fields = ("enrollment", "lesson")
    readonly_fields = (
        "started_at",
        "completed_at",
        "updated_at",
    )
    date_hierarchy = "updated_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student

    @admin.display(description="Level")
    def level(self, obj):
        return obj.enrollment.level


@admin.register(AcademicProgression)
class AcademicProgressionAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "from_enrollment",
        "to_enrollment",
        "decision",
        "previous_average",
        "approved_by",
        "decision_date",
    )
    list_filter = (
        "decision",
        "decision_date",
        "from_enrollment__level",
    )
    search_fields = (
        "from_enrollment__student__email",
        "from_enrollment__student__first_name",
        "from_enrollment__student__last_name",
        "remarks",
    )
    autocomplete_fields = (
        "from_enrollment",
        "to_enrollment",
        "approved_by",
    )
    readonly_fields = ("created_at",)
    date_hierarchy = "decision_date"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.from_enrollment.student


# ============================================================
# ATTENDANCE
# ============================================================

@admin.register(AcademicAttendanceSession)
class AcademicAttendanceSessionAdmin(admin.ModelAdmin):
    list_display = (
        "academic_class",
        "subject",
        "date",
        "topic",
        "marked_by",
        "attendance_total",
        "created_at",
    )
    list_filter = (
        "date",
        "academic_class__organization",
        "academic_class__academic_year",
        "academic_class__level",
        "subject",
    )
    search_fields = (
        "academic_class__name",
        "subject__name",
        "topic",
        "marked_by__email",
    )
    autocomplete_fields = (
        "academic_class",
        "subject",
        "marked_by",
    )
    readonly_fields = ("created_at",)
    date_hierarchy = "date"
    inlines = [AcademicAttendanceRecordInline]

    @admin.display(description="Records")
    def attendance_total(self, obj):
        return obj.records.count()


@admin.register(AcademicAttendanceRecord)
class AcademicAttendanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "academic_class",
        "date",
        "status",
        "recorded_at",
    )
    list_filter = (
        "status",
        "session__date",
        "session__academic_class__organization",
        "session__academic_class__level",
    )
    search_fields = (
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "session__academic_class__name",
    )
    autocomplete_fields = ("session", "enrollment")
    readonly_fields = ("recorded_at",)
    date_hierarchy = "recorded_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student

    @admin.display(description="Class")
    def academic_class(self, obj):
        return obj.session.academic_class

    @admin.display(description="Attendance date")
    def date(self, obj):
        return obj.session.date


# ============================================================
# ACADEMIC ASSESSMENTS AND EXAMINATIONS
# ============================================================

@admin.register(AcademicAssessment)
class AcademicAssessmentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "subject",
        "level_name",
        "assessment_type",
        "total_marks",
        "passing_score",
        "time_limit_minutes",
        "is_published",
        "attempt_total",
        "created_at",
    )
    list_filter = (
        "assessment_type",
        "is_published",
        "subject__term__level",
        "subject__term__curriculum__programme",
        "created_at",
    )
    search_fields = (
        "title",
        "description",
        "subject__name",
        "lesson__title",
    )
    autocomplete_fields = ("subject", "lesson")
    readonly_fields = ("created_at", "updated_at")
    inlines = [AcademicAssessmentQuestionInline]
    actions = [publish_selected, unpublish_selected]
    date_hierarchy = "created_at"

    fieldsets = (
        ("Assessment Details", {
            "fields": (
                "subject",
                "lesson",
                "title",
                "description",
                "instructions",
                "assessment_type",
            )
        }),
        ("Marking and Attempts", {
            "fields": (
                "total_marks",
                "passing_score",
                "time_limit_minutes",
                "max_attempts",
            )
        }),
        ("Availability", {
            "fields": (
                "available_from",
                "available_until",
                "is_published",
            )
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at")
        }),
    )

    @admin.display(description="Level")
    def level_name(self, obj):
        return obj.subject.term.level

    @admin.display(description="Attempts")
    def attempt_total(self, obj):
        return obj.attempts.count()


@admin.register(AcademicQuestion)
class AcademicQuestionAdmin(admin.ModelAdmin):
    list_display = (
        "question_preview",
        "assessment",
        "question_type",
        "points",
        "order",
        "option_total",
    )
    list_filter = (
        "question_type",
        "assessment__assessment_type",
        "assessment",
    )
    search_fields = (
        "question",
        "assessment__title",
    )
    autocomplete_fields = ("assessment",)
    inlines = [AcademicQuestionOptionInline]

    @admin.display(description="Question")
    def question_preview(self, obj):
        return obj.question[:100]

    @admin.display(description="Options")
    def option_total(self, obj):
        return obj.options.count()


@admin.register(AcademicQuestionOption)
class AcademicQuestionOptionAdmin(admin.ModelAdmin):
    list_display = (
        "text",
        "question",
        "assessment_name",
        "is_correct",
        "order",
    )
    list_filter = (
        "is_correct",
        "question__assessment",
    )
    search_fields = (
        "text",
        "question__question",
        "question__assessment__title",
    )
    autocomplete_fields = ("question",)

    @admin.display(description="Assessment")
    def assessment_name(self, obj):
        return obj.question.assessment


@admin.register(AcademicAssessmentAttempt)
class AcademicAssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "assessment",
        "attempt_number",
        "score",
        "status",
        "started_at",
        "submitted_at",
        "graded_at",
        "graded_by",
    )
    list_filter = (
        "status",
        "assessment__assessment_type",
        "assessment",
        "started_at",
    )
    search_fields = (
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "assessment__title",
    )
    autocomplete_fields = (
        "enrollment",
        "assessment",
        "graded_by",
    )
    readonly_fields = (
        "started_at",
        "submitted_at",
        "graded_at",
    )
    inlines = [AcademicStudentAnswerInline]
    date_hierarchy = "started_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student


@admin.register(AcademicStudentAnswer)
class AcademicStudentAnswerAdmin(admin.ModelAdmin):
    list_display = (
        "attempt",
        "question",
        "is_correct",
        "points_awarded",
    )
    list_filter = (
        "is_correct",
        "attempt__assessment",
    )
    search_fields = (
        "attempt__enrollment__student__email",
        "question__question",
        "attempt__assessment__title",
    )
    autocomplete_fields = ("attempt", "question")
    filter_horizontal = ("selected_options",)


# ============================================================
# TEACHERS AND TEACHING ASSIGNMENTS
# ============================================================

@admin.register(AcademicTeachingAssignment)
class AcademicTeachingAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "teacher",
        "academic_class",
        "subject",
        "assigned_by",
        "assigned_at",
        "is_active",
    )
    list_filter = (
        "is_active",
        "academic_class__organization",
        "academic_class__academic_year",
        "academic_class__level",
        "subject",
    )
    search_fields = (
        "teacher__email",
        "teacher__first_name",
        "teacher__last_name",
        "academic_class__name",
        "subject__name",
    )
    autocomplete_fields = (
        "academic_class",
        "subject",
        "teacher",
        "assigned_by",
    )
    readonly_fields = ("assigned_at",)
    list_per_page = 50


# ============================================================
# ASSIGNMENTS AND SUBMISSIONS
# ============================================================

@admin.register(AcademicAssignment)
class AcademicAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "academic_class",
        "subject",
        "teacher",
        "assignment_type",
        "total_marks",
        "due_date",
        "status",
        "submission_total",
        "created_at",
    )
    list_filter = (
        "status",
        "assignment_type",
        "academic_class__organization",
        "academic_class__academic_year",
        "academic_class__level",
        "subject",
        "created_at",
    )
    search_fields = (
        "title",
        "description",
        "academic_class__name",
        "subject__name",
        "teacher__email",
    )
    autocomplete_fields = (
        "academic_class",
        "subject",
        "lesson",
        "teacher",
    )
    readonly_fields = (
        "published_at",
        "created_at",
        "updated_at",
    )
    inlines = [AcademicSubmissionInline]
    date_hierarchy = "created_at"
    list_per_page = 40

    fieldsets = (
        ("Assignment Details", {
            "fields": (
                "academic_class",
                "subject",
                "lesson",
                "teacher",
                "title",
                "description",
                "assignment_type",
                "attachment",
            )
        }),
        ("Assessment", {
            "fields": (
                "total_marks",
                "due_date",
                "allow_late_submission",
            )
        }),
        ("Publishing", {
            "fields": (
                "status",
                "published_at",
            )
        }),
        ("Timestamps", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )

    @admin.display(description="Submissions")
    def submission_total(self, obj):
        return obj.submissions.count()


@admin.register(AcademicSubmission)
class AcademicSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "assignment",
        "student",
        "student_class",
        "submitted_at",
        "status",
        "marks_obtained",
        "graded_by",
        "graded_at",
    )
    list_filter = (
        "status",
        "submitted_at",
        "assignment__academic_class__organization",
        "assignment__academic_class__level",
        "assignment",
    )
    search_fields = (
        "assignment__title",
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "teacher_feedback",
    )
    autocomplete_fields = (
        "assignment",
        "enrollment",
        "graded_by",
    )
    readonly_fields = (
        "submitted_at",
        "updated_at",
    )
    date_hierarchy = "submitted_at"

    fieldsets = (
        ("Submission", {
            "fields": (
                "assignment",
                "enrollment",
                "submission_text",
                "attachment",
                "submitted_at",
                "status",
            )
        }),
        ("Marking and Feedback", {
            "fields": (
                "marks_obtained",
                "teacher_feedback",
                "graded_by",
                "graded_at",
            )
        }),
        ("Timestamps", {
            "fields": ("updated_at",)
        }),
    )

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student

    @admin.display(description="Class")
    def student_class(self, obj):
        return obj.assignment.academic_class


# ============================================================
# CLASS ANNOUNCEMENTS AND LESSON RESOURCES
# ============================================================

from django.contrib import admin, messages
from django.utils import timezone

from .models import AcademicClassAnnouncement


# ---------------------------------------------------------
# ADMIN ACTIONS
# ---------------------------------------------------------

@admin.action(description="Publish selected announcements")
def publish_selected(modeladmin, request, queryset):
    updated = queryset.update(is_published=True)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) published successfully.",
        messages.SUCCESS,
    )


@admin.action(description="Unpublish selected announcements")
def unpublish_selected(modeladmin, request, queryset):
    updated = queryset.update(is_published=False)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) unpublished successfully.",
        messages.SUCCESS,
    )


@admin.action(description="Pin selected announcements")
def pin_selected(modeladmin, request, queryset):
    updated = queryset.update(is_pinned=True)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) pinned.",
        messages.SUCCESS,
    )


@admin.action(description="Unpin selected announcements")
def unpin_selected(modeladmin, request, queryset):
    updated = queryset.update(is_pinned=False)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) unpinned.",
        messages.SUCCESS,
    )


# ---------------------------------------------------------
# ANNOUNCEMENT ADMIN
# ---------------------------------------------------------


from django.contrib import admin, messages
from django.utils import timezone

from .models import AcademicClassAnnouncement


@admin.action(description="Publish selected announcements")
def publish_selected(modeladmin, request, queryset):
    now = timezone.now()

    updated = queryset.update(
        is_published=True,
        published_at=now,
    )

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) published.",
        messages.SUCCESS,
    )


@admin.action(description="Unpublish selected announcements")
def unpublish_selected(modeladmin, request, queryset):
    updated = queryset.update(is_published=False)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) unpublished.",
        messages.SUCCESS,
    )


@admin.action(description="Pin selected announcements")
def pin_selected(modeladmin, request, queryset):
    updated = queryset.update(is_pinned=True)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) pinned.",
        messages.SUCCESS,
    )


@admin.action(description="Unpin selected announcements")
def unpin_selected(modeladmin, request, queryset):
    updated = queryset.update(is_pinned=False)

    modeladmin.message_user(
        request,
        f"{updated} announcement(s) unpinned.",
        messages.SUCCESS,
    )


@admin.register(AcademicClassAnnouncement)
class AcademicClassAnnouncementAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "level",
        "academic_year",
        "curriculum",
        "teacher",
        "announcement_type",
        "publication_status",
        "is_pinned",
        "scheduled_at",
        "published_at",
        "expires_at",
    )

    list_filter = (
        "announcement_type",
        "is_published",
        "is_pinned",
        "level",
        "academic_year",
        "curriculum",
        "scheduled_at",
        "published_at",
        "expires_at",
    )

    search_fields = (
        "title",
        "message",
        "teacher__email",
        "teacher__first_name",
        "teacher__last_name",
    )

    autocomplete_fields = (
        "level",
        "academic_year",
        "curriculum",
        "teacher",
    )

    readonly_fields = (
        "published_at",
        "created_at",
        "updated_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 25

    ordering = (
        "-is_pinned",
        "-created_at",
    )

    actions = (
        publish_selected,
        unpublish_selected,
        pin_selected,
        unpin_selected,
    )

    fieldsets = (
        (
            "Announcement",
            {
                "fields": (
                    "title",
                    "announcement_type",
                    "message",
                    "attachment",
                ),
            },
        ),
        (
            "Target Audience",
            {
                "fields": (
                    "level",
                    "academic_year",
                    "curriculum",
                ),
                "description": (
                    "Select the academic level. Academic year and curriculum "
                    "can optionally restrict which enrolled students receive "
                    "this announcement."
                ),
            },
        ),
        (
            "Author",
            {
                "fields": (
                    "teacher",
                ),
            },
        ),
        (
            "Publication",
            {
                "fields": (
                    "is_published",
                    "is_pinned",
                    "scheduled_at",
                    "published_at",
                    "expires_at",
                ),
            },
        ),
        (
            "Record Information",
            {
                "classes": ("collapse",),
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    @admin.display(description="Status")
    def publication_status(self, obj):
        if not obj.is_published:
            return "Draft / Unpublished"

        if obj.is_expired:
            return "Expired"

        if obj.is_scheduled:
            return "Scheduled"

        return "Published"

    def save_model(self, request, obj, form, change):
        if not obj.teacher_id:
            obj.teacher = request.user

        # Record the first actual publication time.
        if obj.is_published and not obj.published_at:
            if not obj.scheduled_at or obj.scheduled_at <= timezone.now():
                obj.published_at = timezone.now()

        super().save_model(request, obj, form, change)



@admin.register(AcademicLessonResource)
class AcademicLessonResourceAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "lesson",
        "resource_type",
        "order",
        "is_downloadable",
        "is_published",
        "created_at",
    )
    list_filter = (
        "resource_type",
        "is_downloadable",
        "is_published",
        "lesson__module__subject__term__level",
    )
    search_fields = (
        "title",
        "description",
        "lesson__title",
    )
    autocomplete_fields = ("lesson",)
    readonly_fields = ("created_at",)
    actions = [publish_selected, unpublish_selected]


# ============================================================
# GRADING SYSTEM AND RESULTS
# ============================================================

@admin.register(AcademicGradingScale)
class AcademicGradingScaleAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "organization",
        "is_default",
        "is_active",
        "boundary_total",
        "created_at",
    )
    list_filter = (
        "organization",
        "is_default",
        "is_active",
    )
    search_fields = (
        "name",
        "description",
        "organization__name",
    )
    autocomplete_fields = ("organization",)
    readonly_fields = ("created_at",)
    inlines = [AcademicGradeBoundaryInline]
    actions = [activate_selected, deactivate_selected]

    @admin.display(description="Grade boundaries")
    def boundary_total(self, obj):
        return obj.boundaries.count()


@admin.register(AcademicGradeBoundary)
class AcademicGradeBoundaryAdmin(admin.ModelAdmin):
    list_display = (
        "grading_scale",
        "grade_letter",
        "minimum_score",
        "maximum_score",
        "remark",
        "order",
    )
    list_filter = (
        "grading_scale__organization",
        "grading_scale",
    )
    search_fields = (
        "grade_letter",
        "remark",
        "grading_scale__name",
    )
    autocomplete_fields = ("grading_scale",)


@admin.register(AcademicGrade)
class AcademicGradeAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "term",
        "subject",
        "assessment",
        "marks_obtained",
        "maximum_marks",
        "grade_letter",
        "grade_boundary",
        "graded_by",
        "graded_at",
    )
    list_filter = (
        "term__level",
        "term",
        "subject",
        "grade_letter",
        "grade_boundary",
    )
    search_fields = (
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "subject__name",
        "assessment__title",
    )
    autocomplete_fields = (
        "enrollment",
        "grade_boundary",
        "term",
        "subject",
        "assessment",
        "graded_by",
    )
    readonly_fields = ("graded_at",)

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student


@admin.register(AcademicReportCard)
class AcademicReportCardAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "level",
        "term",
        "total_marks",
        "average_score",
        "position",
        "attendance_percentage",
        "grading_scale",
        "status",
        "published_at",
    )
    list_filter = (
        "status",
        "term__level",
        "term",
        "enrollment__organization",
        "enrollment__academic_year",
    )
    search_fields = (
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "term__name",
        "teacher_comment",
        "principal_comment",
    )
    autocomplete_fields = (
        "enrollment",
        "term",
        "grading_scale",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "published_at",
    )
    date_hierarchy = "created_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student

    @admin.display(description="Level")
    def level(self, obj):
        return obj.enrollment.level


@admin.register(AcademicTranscript)
class AcademicTranscriptAdmin(admin.ModelAdmin):
    list_display = (
        "transcript_number",
        "student",
        "organization",
        "transcript_type",
        "enrollment",
        "issued_at",
        "issued_by",
        "is_valid",
    )
    list_filter = (
        "transcript_type",
        "is_valid",
        "organization",
        "issued_at",
    )
    search_fields = (
        "transcript_number",
        "verification_code",
        "student__email",
        "student__first_name",
        "student__last_name",
        "organization__organization__name",
    )
    autocomplete_fields = (
        "organization",
        "student",
        "enrollment",
        "issued_by",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    date_hierarchy = "issued_at"
    actions = [validate_certificates, revoke_certificates]

    fieldsets = (
        ("Transcript Identity", {
            "fields": (
                "organization",
                "student",
                "transcript_type",
                "enrollment",
                "transcript_number",
                "verification_code",
            )
        }),
        ("Transcript Content", {
            "fields": (
                "academic_snapshot",
                "file",
                "remarks",
            )
        }),
        ("Issuance", {
            "fields": (
                "issued_at",
                "issued_by",
                "is_valid",
            )
        }),
        ("Timestamps", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )


# ============================================================
# TIMETABLE
# ============================================================

@admin.register(AcademicTimetableEntry)
class AcademicTimetableEntryAdmin(admin.ModelAdmin):
    list_display = (
        "academic_class",
        "subject",
        "teacher",
        "day_of_week",
        "start_time",
        "end_time",
        "term",
        "room",
        "is_active",
    )
    list_filter = (
        "day_of_week",
        "is_active",
        "academic_class__organization",
        "academic_class__academic_year",
        "academic_class__level",
        "term",
    )
    search_fields = (
        "academic_class__name",
        "subject__name",
        "teacher__email",
        "room",
    )
    autocomplete_fields = (
        "academic_class",
        "subject",
        "teacher",
        "term",
    )
    list_per_page = 50


# ============================================================
# ACADEMIC LIVE SESSIONS
# ============================================================
from django import forms
from django.core.exceptions import ValidationError



# FTA_ACADEMIC_CLASSROOM_ADMIN_V2

class AcademicLiveSessionAdminForm(forms.ModelForm):
    class Meta:
        model = AcademicLiveSession
        fields = "__all__"


    # FTA_DEPENDENT_CLASSROOM_FIELDS_V2


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        import json
        from django import forms
        from django.contrib.auth import get_user_model

        from learning.models import (
            AcademicSubject,
            AcademicLesson,
            AcademicTermAppointment,
        )

        subjects = AcademicSubject.objects.select_related(
            "term"
        ).order_by(
            "term__level_id",
            "term__term_number",
            "order",
            "pk",
        )

        lessons = AcademicLesson.objects.select_related(
            "module"
        ).order_by("module_id", "order", "pk")

        teachers = get_user_model().objects.filter(
            role="TEACHER",
            is_active=True,
        )

        self.fields["subject"].queryset = subjects
        self.fields["lesson"].queryset = lessons
        self.fields["teacher"].queryset = teachers

        self.fields["teacher"].required = False
        self.fields["lesson"].required = False

        appointments = {
            (a.level_id, a.term_number): a.teacher_id
            for a in AcademicTermAppointment.objects.filter(
                is_active=True,
                ended_at__isnull=True,
                teacher__role="TEACHER",
                teacher__is_active=True,
            )
        }

        data = {
            "subjects": [
                {
                    "id": str(s.pk),
                    "name": s.name,
                    "level": str(s.term.level_id),
                    "term": s.term.term_number,
                    "teacher": str(
                        appointments.get(
                            (s.term.level_id, s.term.term_number),
                            ""
                        )
                    ),
                }
                for s in subjects
            ],
            "lessons": [
                {
                    "id": str(l.pk),
                    "name": l.title,
                    "subject": str(l.module.subject_id),
                }
                for l in lessons
            ],
            "teachers": [
                {
                    "id": str(t.pk),
                    "name": str(t),
                }
                for t in teachers
            ],
        }

        # Explicit native selects: no Select2 or remote autocomplete.
        for name in ("level", "subject", "lesson", "teacher"):
            field = self.fields[name]

            field.widget = forms.Select(
                choices=field.choices,
                attrs={
                    "class": "fta-classroom-select",
                    "style": "width:100%;max-width:650px;",
                },
            )

        self.fields["level"].widget.attrs[
            "data-classroom"
        ] = json.dumps(data)

        self.fields["subject"].label = "Subject"

        self.fields["teacher"].help_text = (
            "Official teacher for the selected Form and term."
        )

        if "academic_class" in self.fields:
            self.fields["academic_class"].required = False



    def clean(self):
        data = super().clean()
        from learning.models import AcademicTermAppointment
        level, subject, lesson, teacher, classroom = (data.get(k) for k in ("level", "subject", "lesson", "teacher", "academic_class"))
        changed = not self.instance.pk or bool(set(self.changed_data) & {"level", "subject", "teacher", "academic_class"})
        if level and subject:
            if subject.term.level_id != level.pk:
                self.add_error("subject", "Subject must belong to the selected Form.")
            elif changed:
                appointment = AcademicTermAppointment.objects.filter(level=level, term_number=subject.term.term_number, is_active=True, ended_at__isnull=True, teacher__is_active=True, teacher__role="TEACHER").select_related("teacher").first()
                if not appointment:
                    self.add_error("teacher", "Appoint an active teacher to this Form and term first.")
                elif teacher and teacher.pk != appointment.teacher_id:
                    self.add_error("teacher", "Use the official term teacher or leave this blank.")
                else:
                    data["teacher"] = appointment.teacher
        if classroom and level and classroom.level_id != level.pk:
            self.add_error("academic_class", "Class must belong to the selected Form.")
        elif classroom and subject and classroom.curriculum_id != subject.term.curriculum_id:
            self.add_error("academic_class", "Class and subject must use the same curriculum.")
        if lesson and subject and lesson.module.subject_id != subject.pk:
            self.add_error("lesson", "Lesson must belong to the selected subject.")
        start, end = data.get("scheduled_start"), data.get("scheduled_end")
        if start and end and end <= start:
            self.add_error("scheduled_end", "End must be after start.")
        if data.get("provider") == "EXTERNAL" and not data.get("meeting_url"):
            self.add_error("meeting_url", "External sessions require a meeting URL.")
        return data


@admin.register(AcademicLiveSession)
class AcademicLiveSessionAdmin(admin.ModelAdmin):
    change_form_template = "admin/learning/academiclivesession/change_form.html"

    form = AcademicLiveSessionAdminForm

    list_display = (
        "title",
        "level",
        "subject",
        "lesson",
        "teacher",
        "scheduled_start",
        "scheduled_end",
        "status",
        "provider",
        "recording_enabled",
    )

    list_filter = (
        "status",
        "provider",
        "recording_enabled",
        "is_recorded",
        "level",
        "subject",
        "scheduled_start",
    )

    search_fields = (
        "title",
        "description",
        "level__name",
        "subject__name",
        "lesson__title",
        "teacher__email",
        "teacher__first_name",
        "teacher__last_name",
    )

    autocomplete_fields = ()

    readonly_fields = (
        "created_by",
        "actual_started_at",
        "actual_ended_at",
        "recording_status",
        "recording_url",
        "is_recorded",
        "status",
        "room_name",
        "room_sid",
        "created_at",
        "updated_at",
    )

    date_hierarchy = "scheduled_start"
    ordering = ("-scheduled_start",)

    fieldsets = (
        ("Learning Configuration", {
            "fields": (
                "level",
                "academic_class",
                "subject",
                "lesson",
                "teacher",
            )
        }),
        ("Session Information", {
            "fields": (
                "title",
                "description",
                "provider",
                "meeting_url",
            )
        }),
        ("Schedule", {
            "fields": (
                "scheduled_start",
                "scheduled_end",
                "status",
                "actual_started_at",
                "actual_ended_at",
            )
        }),
        ("Classroom Permissions", {
            "fields": (
                "max_participants",
                "allow_student_microphone",
                "allow_student_camera",
                "allow_student_screen_share",
                "chat_enabled",
                "student_chat_enabled",
            )
        }),
        ("Recording", {
            "classes": ("collapse",),
            "fields": (
                "recording_enabled",
                "recording_status",
                "recording_url",
                "is_recorded",
            )
        }),
        ("LiveKit Information", {
            "classes": ("collapse",),
            "fields": ("room_name", "room_sid")
        }),
        ("Administration", {
            "classes": ("collapse",),
            "fields": (
                "created_by",
                "created_at",
                "updated_at",
            )
        }),
    )

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user

        super().save_model(request, obj, form, change)

# ============================================================
# ACADEMIC CERTIFICATES
# ============================================================

@admin.register(AcademicCertificate)
class AcademicCertificateAdmin(admin.ModelAdmin):
    list_display = (
        "certificate_number",
        "student",
        "level",
        "verification_code",
        "issued_at",
        "issued_by",
        "is_valid",
    )
    list_filter = (
        "is_valid",
        "enrollment__organization",
        "enrollment__level",
        "issued_at",
    )
    search_fields = (
        "certificate_number",
        "verification_code",
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
    )
    autocomplete_fields = (
        "enrollment",
        "issued_by",
    )
    readonly_fields = ("issued_at",)
    actions = [validate_certificates, revoke_certificates]
    date_hierarchy = "issued_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student

    @admin.display(description="Level")
    def level(self, obj):
        return obj.enrollment.level


# ============================================================
# VIRTUAL PRACTICE LAB
# ============================================================

@admin.register(LabEnvironment)
class LabEnvironmentAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "environment_type",
        "is_active",
        "exercise_total",
        "created_at",
    )
    list_filter = (
        "environment_type",
        "is_active",
    )
    search_fields = (
        "name",
        "description",
    )
    readonly_fields = ("created_at",)
    actions = [activate_selected, deactivate_selected]

    fieldsets = (
        ("Environment Details", {
            "fields": (
                "name",
                "environment_type",
                "description",
                "is_active",
            )
        }),
        ("React Lab Configuration", {
            "fields": ("configuration",)
        }),
        ("Timestamps", {
            "fields": ("created_at",)
        }),
    )

    @admin.display(description="Exercises")
    def exercise_total(self, obj):
        return obj.exercises.count()


@admin.register(LabExercise)
class LabExerciseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "lesson",
        "environment",
        "order",
        "is_published",
        "session_total",
    )
    list_filter = (
        "is_published",
        "environment__environment_type",
        "environment",
        "lesson__module__subject__term__level",
    )
    search_fields = (
        "title",
        "instructions",
        "lesson__title",
        "environment__name",
    )
    autocomplete_fields = ("lesson", "environment")
    actions = [publish_selected, unpublish_selected]

    fieldsets = (
        ("Exercise Details", {
            "fields": (
                "lesson",
                "environment",
                "title",
                "instructions",
                "order",
                "is_published",
            )
        }),
        ("Exercise Configuration", {
            "fields": (
                "starter_data",
                "expected_outcome",
            )
        }),
    )

    @admin.display(description="Sessions")
    def session_total(self, obj):
        return obj.sessions.count()


@admin.register(LabSession)
class LabSessionAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "exercise",
        "environment",
        "status",
        "started_at",
        "completed_at",
        "submission_total",
    )
    list_filter = (
        "status",
        "exercise__environment",
        "started_at",
        "enrollment__organization",
        "enrollment__level",
    )
    search_fields = (
        "enrollment__student__email",
        "enrollment__student__first_name",
        "enrollment__student__last_name",
        "exercise__title",
    )
    autocomplete_fields = ("enrollment", "exercise")
    readonly_fields = (
        "workspace_state",
        "started_at",
        "completed_at",
    )
    inlines = [LabSubmissionInline]
    date_hierarchy = "started_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.enrollment.student

    @admin.display(description="Environment")
    def environment(self, obj):
        return obj.exercise.environment

    @admin.display(description="Submissions")
    def submission_total(self, obj):
        return obj.submissions.count()


@admin.register(LabSubmission)
class LabSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "session",
        "student",
        "exercise",
        "score",
        "submitted_at",
    )
    list_filter = (
        "submitted_at",
        "session__status",
        "session__exercise__environment",
    )
    search_fields = (
        "session__enrollment__student__email",
        "session__enrollment__student__first_name",
        "session__enrollment__student__last_name",
        "session__exercise__title",
        "feedback",
    )
    autocomplete_fields = ("session",)
    readonly_fields = (
        "submitted_data",
        "submitted_at",
    )
    date_hierarchy = "submitted_at"

    @admin.display(description="Student")
    def student(self, obj):
        return obj.session.enrollment.student

    @admin.display(description="Exercise")
    def exercise(self, obj):
        return obj.session.exercise



# ============================================================
# TERM PRACTICAL LABORATORY ADMIN
# ============================================================

@admin.register(TermPracticalLab)
class TermPracticalLabAdmin(admin.ModelAdmin):

    list_display = [

        "laboratory_title",

        "academic_level",

        "academic_term",

        "exercise_count",

        "is_published",

        "updated_at",
    ]

    list_filter = [

        "is_published",

        "term__level",

        "term__term_number",

        "term__curriculum",
    ]

    search_fields = [

        "title",

        "description",

        "term__name",

        "term__level__name",
    ]

    list_select_related = [

        "term",

        "term__level",

        "term__curriculum",
    ]

    readonly_fields = [

        "created_at",

        "updated_at",

        "exercise_count",

        "lesson_count",
    ]

    list_editable = [

        "is_published",
    ]

    fieldsets = (

        (

            "Academic Laboratory",

            {

                "fields": (

                    "term",

                    "title",

                    "description",

                    "cover_image",

                    "is_published",
                ),
            },
        ),

        (

            "Laboratory Configuration",

            {

                "fields": (

                    "configuration",
                ),
            },
        ),

        (

            "Laboratory Statistics",

            {

                "fields": (

                    "exercise_count",

                    "lesson_count",
                ),
            },
        ),

        (

            "System Information",

            {

                "fields": (

                    "created_at",

                    "updated_at",
                ),

                "classes": (

                    "collapse",
                ),
            },
        ),
    )

    @admin.display(
        description="Laboratory"
    )
    def laboratory_title(self, obj):

        return obj.display_title

    @admin.display(
        description="Form"
    )
    def academic_level(self, obj):

        return obj.term.level.name

    @admin.display(
        description="Term"
    )
    def academic_term(self, obj):

        return obj.term.name

    @admin.display(
        description="Practical exercises"
    )
    def exercise_count(self, obj):

        return obj.total_exercises

    @admin.display(
        description="Practical lessons"
    )
    def lesson_count(self, obj):

        return obj.total_lessons
# ============================================================
# COMPLETE ACADEMY ADMINISTRATION — registry-based coverage
# ============================================================
from django.apps import apps
from django.db import models as django_models


class AcademyRegistryAdmin(admin.ModelAdmin):
    list_per_page = 50
    show_full_result_count = False
    actions = None

    def get_list_display(self, request):
        fields = {f.name for f in self.model._meta.concrete_fields}
        preferred = ('reference', 'number', 'level', 'policy', 'course',
                     'title', 'name', 'application', 'invoice', 'student',
                     'user', 'region', 'learning_mode', 'currency', 'amount',
                     'plan', 'installment', 'provider', 'environment', 'status',
                     'is_active', 'is_open', 'is_published', 'score', 'created_at')
        return (self.model._meta.pk.name,) + tuple(n for n in preferred if n in fields and n != self.model._meta.pk.name)[:10]

    def get_list_filter(self, request):
        return tuple(f.name for f in self.model._meta.concrete_fields
                     if f.choices or isinstance(f, django_models.BooleanField))[:10]

    def get_search_fields(self, request):
        result = ['=' + self.model._meta.pk.name]
        for f in self.model._meta.concrete_fields:
            if f.name in ('reference', 'number', 'title', 'name', 'code', 'provider_reference', 'checkout_reference') and isinstance(f, (django_models.CharField, django_models.UUIDField)):
                result.append(('=' if isinstance(f, django_models.UUIDField) else '') + f.name)
            if f.is_relation and f.many_to_one and f.name in ('user', 'student', 'applicant', 'owner', 'level', 'course', 'application', 'invoice'):
                related = {r.name: r for r in f.related_model._meta.concrete_fields}
                for n in ('email', 'name', 'title', 'reference'):
                    if isinstance(related.get(n), (django_models.CharField, django_models.UUIDField)):
                        result.append(('=' if isinstance(related[n], django_models.UUIDField) else '') + f.name + '__' + n)
        return tuple(result)

    def get_raw_id_fields(self, request):
        return tuple(f.name for f in self.model._meta.concrete_fields if f.is_relation and (f.many_to_one or f.one_to_one))

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name in self.get_raw_id_fields(request):
            kwargs['widget'] = admin.widgets.ForeignKeyRawIdWidget(db_field.remote_field, self.admin_site, using=kwargs.get('using'))
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class AcademyAuditAdmin(AcademyRegistryAdmin):
    # Financial and workflow records must be written by their services.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_view_permission(request, obj)


class AcademyConfigurationAdmin(AcademyRegistryAdmin):
    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_view_permission(request, obj)


class AcademyPriceAdmin(AcademyConfigurationAdmin):
    list_editable = ('amount', 'is_active')
    list_display_links = ('id',)

    def get_list_display(self, request):
        names = {f.name for f in self.model._meta.concrete_fields}
        return tuple(n for n in ('id', 'level', 'policy', 'region', 'learning_mode', 'currency', 'amount', 'is_active', 'updated_at') if n in names)

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ()
        # Preserve the identity of a price referenced by historic quotes.
        return tuple(f.name for f in self.model._meta.concrete_fields if f.name not in ('amount', 'is_active'))


# Unknown or newly added models default to inspection-only, not unrestricted
# editing. This also covers models defined outside learning/models.py.
_CONFIGURATION_MODELS = {
    'AdmissionPolicy', 'ProfessionalAdmissionPolicy',
    'ProfessionalCompletionPolicy',
    'AcademicLessonObjective', 'AcademicLessonSection',
}
_PRICE_MODELS = {'AcademyFormPrice', 'ProfessionalPrice'}

for _model in apps.get_app_config('learning').get_models():
    if _model._meta.proxy or _model._meta.swapped or admin.site.is_registered(_model):
        continue
    _name = _model.__name__
    _admin = (AcademyPriceAdmin if _name in _PRICE_MODELS else
              AcademyConfigurationAdmin if _name in _CONFIGURATION_MODELS else
              AcademyAuditAdmin)
    if _name in _PRICE_MODELS:
        _fields = {
            f.name: f
            for f in _model._meta.concrete_fields
        }

        _columns = tuple(
            name for name in (
                "level",
                "policy",
                "course",
                "region",
                "learning_mode",
                "currency",
                "amount",
                "is_active",
                "updated_at",
            )
            if name in _fields
            and name != _model._meta.pk.name
        )

        _editable = tuple(
            name for name in ("amount", "is_active")
            if name in _columns
            and _fields[name].editable
        )

        _admin = type(
            f"{_name}Admin",
            (AcademyPriceAdmin,),
            {
                "__module__": __name__,
                "list_display": (
                    _model._meta.pk.name,
                ) + _columns,
                "list_display_links": (
                    _model._meta.pk.name,
                ),
                "list_editable": _editable,
                "get_list_display": (
                    lambda self, request: self.list_display
                ),
            },
        )

    admin.site.register(_model, _admin)


# FTA_ILLUSTRATION_STUDIO_V1
from .lesson_studio import install_lesson_studio
install_lesson_studio()

# FTA_CURRICULUM_NAVIGATOR_V1
from .curriculum_navigator import install_curriculum_navigator
install_curriculum_navigator()


# FTA_LESSON_SECTION_DELETE_PERMISSION_V1
from types import MethodType as _fta_MethodType
from .models import AcademicLessonSection as _FTASection

_fta_section_admin = admin.site._registry[_FTASection]


def _fta_section_delete_permission(self, request, obj=None):
    user = request.user

    return bool(
        user.is_authenticated
        and user.is_active
        and user.is_staff
        and user.is_superuser
        and self.has_change_permission(request, obj)
    )


_fta_section_admin.has_delete_permission = _fta_MethodType(
    _fta_section_delete_permission,
    _fta_section_admin,
)


# PROFESSIONAL_TEACHING_ADMIN_V1

from .models import (
    ProfessionalLessonObjective,
    ProfessionalLessonSection,
    ProfessionalLessonResource,
)


class ProfessionalObjectiveInline(admin.TabularInline):
    model = ProfessionalLessonObjective
    extra = 0
    fields = ("title", "description", "order", "is_active")


class ProfessionalSectionInline(admin.StackedInline):
    model = ProfessionalLessonSection
    extra = 0
    show_change_link = True
    fields = (
        "title",
        "section_type",
        "content",
        "configuration",
        "file",
        "external_url",
        "order",
        "is_published",
    )


class ProfessionalResourceInline(admin.TabularInline):
    model = ProfessionalLessonResource
    extra = 0
    fields = (
        "title",
        "description",
        "resource_type",
        "file",
        "external_url",
        "order",
        "is_downloadable",
        "is_published",
    )


LessonAdmin.inlines = [
    *LessonAdmin.inlines,
    ProfessionalObjectiveInline,
    ProfessionalSectionInline,
    ProfessionalResourceInline,
]



# Replace automatic audit registration with teaching-specific admin.
for professional_model in (
    ProfessionalLessonObjective,
    ProfessionalLessonSection,
    ProfessionalLessonResource,
):
    if admin.site.is_registered(professional_model):
        admin.site.unregister(professional_model)

@admin.register(ProfessionalLessonObjective)
class ProfessionalLessonObjectiveAdmin(admin.ModelAdmin):
    list_display = ("title", "lesson", "order", "is_active")
    search_fields = ("title", "lesson__title")
    autocomplete_fields = ("lesson",)


@admin.register(ProfessionalLessonSection)
class ProfessionalLessonSectionAdmin(admin.ModelAdmin):
    list_display = (
        "title", "lesson", "section_type",
        "order", "is_published",
    )
    list_filter = (
        "section_type", "is_published",
        "lesson__module__course",
    )
    search_fields = ("title", "lesson__title", "content")
    autocomplete_fields = ("lesson",)


@admin.register(ProfessionalLessonResource)
class ProfessionalLessonResourceAdmin(admin.ModelAdmin):
    list_display = (
        "title", "lesson", "resource_type",
        "order", "is_published",
    )
    list_filter = ("resource_type", "is_published")
    search_fields = ("title", "lesson__title")
    autocomplete_fields = ("lesson",)


# FTA_PROFESSIONAL_LESSON_STUDIO_V1
from .professional_lesson_studio import install_professional_lesson_studio
from .professional_curriculum_navigator import install_professional_curriculum_navigator

install_professional_lesson_studio()
install_professional_curriculum_navigator()

# Preserve the Forms studio's superuser-only deletion policy.
_professional_section_admin = admin.site._registry[ProfessionalLessonSection]

_professional_section_admin.has_delete_permission = _fta_MethodType(
    _fta_section_delete_permission,
    _professional_section_admin,
)

def _professional_inline_delete_permission(self, request, obj=None):
    return bool(
        request.user.is_authenticated
        and request.user.is_active
        and request.user.is_staff
        and request.user.is_superuser
        and self.has_change_permission(request, obj)
    )

ProfessionalSectionInline.has_delete_permission = _professional_inline_delete_permission


# FTA_PROFESSIONAL_EXAM_ADMIN_V1

from .professional_exam_admin import (
    install_professional_exam_admin,
)

install_professional_exam_admin()


# FTA_PROFESSIONAL_PROJECT_ADMIN_V1
from .professional_project_admin import install_project_admin

install_project_admin()


from . import professional_graduation_admin

from . import professional_community_admin


from . import professional_activity_admin


from . import professional_faculty_admin


# FTA_TERM_APPOINTMENT_ADMIN_V1

from django import forms
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import PermissionDenied

from learning.models import (
    AcademicTermAppointment,
    AcademicTeachingAssignment,
    AcademicLevel,
)


# Official programme IDs.
# Alternative Form records are excluded from new appointments.

FTA_OFFICIAL_FORM_IDS = (
    1, 3, 14,
    5, 6, 7,
    8, 9, 10,
    11, 12, 13,
)


class AcademicTermAppointmentForm(forms.ModelForm):

    class Meta:
        model = AcademicTermAppointment
        fields = (
            "level",
            "term_number",
            "teacher",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if "level" in self.fields:
            self.fields["level"].queryset = (
                AcademicLevel.objects.filter(
                    pk__in=FTA_OFFICIAL_FORM_IDS
                ).order_by("order")
            )

        if "teacher" in self.fields:
            self.fields["teacher"].queryset = (
                self.fields["teacher"].queryset.filter(
                    role="TEACHER",
                    is_active=True,
                )
            )

    def clean(self):
        cleaned = super().clean()

        level = cleaned.get("level")
        term = cleaned.get("term_number")

        if level and term:

            existing = (
                AcademicTermAppointment.objects.filter(
                    level=level,
                    term_number=term,
                    is_active=True,
                ).exclude(pk=self.instance.pk)
                .first()
            )

            if existing:
                raise forms.ValidationError(
                    f"{level.name}, Term {term} already has "
                    f"an active teacher: {existing.teacher}. "
                    "End the existing appointment first."
                )

        return cleaned


# FTA_TERM_APPOINTMENT_REGISTRATION_FIX
if admin.site.is_registered(AcademicTermAppointment):
    admin.site.unregister(AcademicTermAppointment)


@admin.register(AcademicTermAppointment)
class AcademicTermAppointmentAdmin(admin.ModelAdmin):

    form = AcademicTermAppointmentForm

    list_display = (
        "form_name",
        "term_name",
        "teacher",
        "is_active",
        "assigned_by",
        "assigned_at",
        "ended_at",
    )

    list_filter = (
        "level",
        "term_number",
        "is_active",
    )

    search_fields = (
        "level__name",
        "teacher__first_name",
        "teacher__last_name",
        "teacher__email",
    )

    list_select_related = (
        "level",
        "teacher",
        "assigned_by",
    )

    list_per_page = 50

    actions = ["end_appointments"]

    @admin.display(
        description="Form",
        ordering="level__order",
    )
    def form_name(self, obj):
        return obj.level.name

    @admin.display(
        description="Term",
        ordering="term_number",
    )
    def term_name(self, obj):
        return f"Term {obj.term_number}"

    def has_module_permission(self, request):
        return self.has_view_permission(request)

    def has_view_permission(self, request, obj=None):
        return bool(
            request.user.is_active
            and request.user.is_staff
            and request.user.is_superuser
        )

    def has_add_permission(self, request):
        return self.has_view_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_view_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def get_fields(self, request, obj=None):

        if obj is None:
            return (
                "level",
                "term_number",
                "teacher",
            )

        return (
            "level",
            "term_number",
            "teacher",
            "is_active",
            "assigned_by",
            "assigned_at",
            "ended_at",
        )

    def get_readonly_fields(self, request, obj=None):

        if obj is not None:
            return self.get_fields(request, obj)

        return (
            "assigned_by",
            "assigned_at",
            "ended_at",
            "is_active",
        )

    def save_model(self, request, obj, form, change):

        if change:
            raise PermissionDenied(
                "Existing appointments cannot be rewritten."
            )

        obj.assigned_by = request.user
        obj.is_active = True
        obj.ended_at = None

        obj.full_clean()
        obj.save()

    @admin.action(
        description="End selected teacher appointments",
        permissions=["change"],
    )
    def end_appointments(self, request, queryset):

        if not self.has_change_permission(request):
            raise PermissionDenied

        with transaction.atomic():

            appointments = list(
                queryset.select_for_update()
                .filter(is_active=True)
            )

            for appointment in appointments:
                appointment.is_active = False
                appointment.ended_at = timezone.now()

                appointment.save(
                    update_fields=[
                        "is_active",
                        "ended_at",
                    ]
                )

        self.message_user(
            request,
            f"{len(appointments)} appointment(s) ended.",
            messages.SUCCESS,
        )


# Preserve legacy appointments but prevent new
# subject-based appointments through Django Admin.

class LegacyAcademicTeachingAssignmentAdmin(
    AcademicTeachingAssignmentAdmin
):

    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(
            field.name
            for field in self.model._meta.concrete_fields
        )


admin.site.unregister(AcademicTeachingAssignment)

admin.site.register(
    AcademicTeachingAssignment,
    LegacyAcademicTeachingAssignmentAdmin,
)

# FTA_RECRUITMENT_ADMIN
from . import recruitment_admin

# FTA_ADMIN_NAVIGATION_V1
from .institutional_admin import install_navigation
install_navigation(admin.site)


# FTA_OFFICIAL_TIMETABLE_ADMIN_V1
from . import official_timetable_admin


# FTA_SINGLE_TIMETABLE_ADMIN_V1
from learning import legacy_timetable_admin


# FTA_FACULTY_ASSESSMENT_ADMIN_V1
from . import faculty_assessment_admin


# FTA_RECRUITMENT_NOTIFICATION_ADMIN_V1
from . import recruitment_notification_admin
