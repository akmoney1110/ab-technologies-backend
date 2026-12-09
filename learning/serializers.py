
from django.db import transaction
from rest_framework import serializers

from .models import (
    AcademicEnrollment,
    AcademicLesson,
    SchoolMembership,
    SchoolProfile,AcademicYear,AcademicTerm
)
from .models import (
    AcademicEnrollment,
    AcademicLesson,
    AcademicProgramme,
    AcademicLevel,
    CurriculumVersion,
    AcademicYear,
    AcademicClass,
    SchoolMembership,
    SchoolProfile,
)
from .models import (
    AcademicLessonObjective,
    AcademicLessonSection,
    AcademicLessonResource,
    LabExercise,
    LabEnvironment,
    AcademicAssessment,
    AcademicQuestion,
    AcademicQuestionOption,
    AcademicLessonDiscussion,
    AcademicLessonDiscussionReply,
)


class AcademicEnrollmentSerializer(serializers.ModelSerializer):

    student_name = serializers.CharField(
        source="student.full_name",
        read_only=True,
    )

    organization_name = serializers.CharField(
        source="organization.name",
        read_only=True,
    )

    academic_year_name = serializers.CharField(
        source="academic_year.name",
        read_only=True,
    )

    academic_class_name = serializers.CharField(
        source="academic_class.name",
        read_only=True,
    )

    level_name = serializers.CharField(
        source="level.name",
        read_only=True,
    )

    curriculum_name = serializers.CharField(
        source="curriculum.version",
        read_only=True,
    )

    class Meta:
        model = AcademicEnrollment

        fields = [
            "id",
            "organization",
            "organization_name",
            "student",
            "student_name",
            "academic_year",
            "academic_year_name",
            "academic_class",
            "academic_class_name",
            "level",
            "level_name",
            "curriculum",
            "curriculum_name",
            "learning_mode",
            "status",
            "progress_percentage",
            "total_lessons",
            "completed_lessons",
            "total_learning_minutes",
            "last_activity_at",
            "enrolled_at",
            "completed_at",
        ]

        read_only_fields = [
            "id",
            "status",
            "progress_percentage",
            "total_lessons",
            "completed_lessons",
            "total_learning_minutes",
            "last_activity_at",
            "enrolled_at",
            "completed_at",
        ]

        extra_kwargs = {
            "organization": {"required": True},
            "student": {"required": True},
            "academic_year": {"required": True},
            "academic_class": {"required": True},
            "level": {"required": True},
            "curriculum": {"required": True},
        }

    def validate(self, attrs):

        organization = attrs["organization"]
        student = attrs["student"]
        academic_year = attrs["academic_year"]
        academic_class = attrs["academic_class"]
        level = attrs["level"]
        curriculum = attrs["curriculum"]

        request = self.context.get("request")

        # Ensure the administrator has access to this school.
        if request and not (
            request.user.is_staff or request.user.is_superuser
        ):
            authorized = SchoolMembership.objects.filter(
                organization=organization,
                user=request.user,
                is_active=True,
                role__in=[
                    SchoolMembership.Role.SCHOOL_ADMIN,
                    SchoolMembership.Role.PRINCIPAL,
                ],
            ).exists()

            if not authorized:
                raise serializers.ValidationError({
                    "organization": (
                        "You do not have permission to enrol "
                        "students in this school."
                    )
                })

        # Only CLIENT accounts can be enrolled as students.
        if student.role != "STUDENT":
            raise serializers.ValidationError({
                "student": "Only client accounts can be enrolled as students."
            })

        # Academic year must belong to the selected school.
        if academic_year.organization_id != organization.id:
            raise serializers.ValidationError({
                "academic_year": (
                    "This academic year does not belong "
                    "to the selected school."
                )
            })

        # Class must belong to the selected school.
        if academic_class.organization_id != organization.id:
            raise serializers.ValidationError({
                "academic_class": (
                    "This class does not belong to the selected school."
                )
            })

        # Class must belong to the selected academic year.
        if academic_class.academic_year_id != academic_year.id:
            raise serializers.ValidationError({
                "academic_class": (
                    "This class does not belong "
                    "to the selected academic year."
                )
            })

        # Class, level and curriculum must match.
        if academic_class.level_id != level.id:
            raise serializers.ValidationError({
                "academic_class": (
                    "The selected class does not belong "
                    "to this academic level."
                )
            })

        if academic_class.curriculum_id != curriculum.id:
            raise serializers.ValidationError({
                "academic_class": (
                    "The selected class does not use this curriculum."
                )
            })

        if level.programme_id != curriculum.programme_id:
            raise serializers.ValidationError({
                "curriculum": (
                    "The curriculum does not belong "
                    "to the selected academic programme."
                )
            })

        # Check whether this curriculum is restricted to another school.
        programme_school_id = curriculum.programme.school_id

        if programme_school_id:
            school_profile_id = SchoolProfile.objects.filter(
                organization=organization
            ).values_list("id", flat=True).first()

            if programme_school_id != school_profile_id:
                raise serializers.ValidationError({
                    "curriculum": (
                        "This curriculum belongs to another school."
                    )
                })

        # Check existing school membership.
        membership = SchoolMembership.objects.filter(
            organization=organization,
            user=student,
        ).first()

        if membership and membership.role != SchoolMembership.Role.STUDENT:
            raise serializers.ValidationError({
                "student": (
                    "This account already has a different role "
                    "in this school."
                )
            })

        # Prevent duplicate enrolment.
        existing_enrollment = AcademicEnrollment.objects.filter(
            organization=organization,
            student=student,
            academic_year=academic_year,
            level=level,
            curriculum=curriculum,
        )

        if self.instance:
            existing_enrollment = existing_enrollment.exclude(
                pk=self.instance.pk
            )

        if existing_enrollment.exists():
            raise serializers.ValidationError({
                "student": (
                    "This student is already enrolled "
                    "in this level and academic year."
                )
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        organization = validated_data["organization"]
        student = validated_data["student"]

        # Create or reactivate the student's school membership.
        membership, created = SchoolMembership.objects.get_or_create(
            organization=organization,
            user=student,
            defaults={
                "role": SchoolMembership.Role.STUDENT,
                "is_active": True,
            },
        )

        if not membership.is_active:
            membership.is_active = True
            membership.save(update_fields=["is_active"])

        # Count published lessons for this curriculum and level.
        curriculum = validated_data["curriculum"]
        level = validated_data["level"]

        total_lessons = AcademicLesson.objects.filter(
            module__subject__term__curriculum=curriculum,
            module__subject__term__level=level,
            module__is_published=True,
            is_published=True,
        ).count()

        validated_data["total_lessons"] = total_lessons

        return super().create(validated_data)



from datetime import date
from django.utils import timezone

class StudentSelfEnrollmentSerializer(serializers.ModelSerializer):
    programme = serializers.PrimaryKeyRelatedField(
        queryset=AcademicProgramme.objects.filter(is_active=True),
        write_only=True,
    )

    level = serializers.PrimaryKeyRelatedField(
        queryset=AcademicLevel.objects.filter(is_active=True),
    )

    curriculum = serializers.PrimaryKeyRelatedField(
        queryset=CurriculumVersion.objects.filter(is_active=True),
    )

    academic_year = serializers.PrimaryKeyRelatedField(
        read_only=True,
    )

    academic_class = serializers.PrimaryKeyRelatedField(
        queryset=AcademicClass.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = AcademicEnrollment
        fields = [
            "id",
            "programme",
            "level",
            "curriculum",
            "academic_year",
            "academic_class",
            "learning_mode",
            "status",
            "enrolled_at",
        ]
        read_only_fields = [
            "id",
            "academic_year",
            "status",
            "enrolled_at",
        ]

    def validate(self, attrs):
        student = self.context["request"].user

        programme = attrs["programme"]
        level = attrs["level"]
        curriculum = attrs["curriculum"]
        academic_class = attrs.get("academic_class")

        if getattr(student, "role", None) != "STUDENT":
            raise serializers.ValidationError(
                "This account is not registered as a student."
            )

        school_profile = SchoolProfile.objects.filter(
            is_abtechbridge_school=True
        ).select_related("organization").first()

        if not school_profile:
            raise serializers.ValidationError(
                "AB Tech Bridge Academy has not been configured."
            )

        organization = school_profile.organization

        # Validate programme.
        if programme.school_id not in (None, school_profile.id):
            raise serializers.ValidationError({
                "programme": (
                    "This programme is not available at AB Tech Bridge Academy."
                )
            })

        # Validate academic level.
        if level.programme_id != programme.id:
            raise serializers.ValidationError({
                "level": (
                    "The selected level does not belong to this programme."
                )
            })

        # Initial self-enrollment is exclusively for Form 1.
        # Higher Forms are reached through the academic progression workflow.
        if level.code != "FORM-1" or level.order != 1:
            raise serializers.ValidationError({
                "level": (
                    "New students may enroll only in Form 1. "
                    "Higher Forms are unlocked through academic progression."
                )
            })

        # A student with any prior enrollment in this Academy programme
        # must resume or progress through the existing academic workflow.
        if AcademicEnrollment.objects.filter(
            organization=organization,
            student=student,
            level__programme=programme,
        ).exists():
            raise serializers.ValidationError({
                "level": (
                    "You already have an enrollment in this programme. "
                    "Please resume your studies or contact the Academy."
                )
            })

        # Validate curriculum.
        if curriculum.programme_id != programme.id:
            raise serializers.ValidationError({
                "curriculum": (
                    "The selected curriculum does not belong to this programme."
                )
            })

        # Automatically determine the current calendar year.
        current_year = timezone.localdate().year

        academic_year, created = AcademicYear.objects.get_or_create(
            organization=organization,
            name=str(current_year),
            defaults={
                "start_date": date(current_year, 1, 1),
                "end_date": date(current_year, 12, 31),
                "status": AcademicYear.Status.ACTIVE,
            },
        )

        # Ensure an existing record for this year is active.
        updates = []

        if academic_year.start_date != date(current_year, 1, 1):
            academic_year.start_date = date(current_year, 1, 1)
            updates.append("start_date")

        if academic_year.end_date != date(current_year, 12, 31):
            academic_year.end_date = date(current_year, 12, 31)
            updates.append("end_date")

        if academic_year.status != AcademicYear.Status.ACTIVE:
            academic_year.status = AcademicYear.Status.ACTIVE
            updates.append("status")

        if updates:
            academic_year.save(update_fields=updates)

        # Every new student starts at First Term.
        first_term = AcademicTerm.objects.filter(
            curriculum=curriculum,
            level=level,
            term_number=1,
        ).first()

        if not first_term:
            raise serializers.ValidationError({
                "curriculum": (
                    "First Term has not been configured for "
                    "this academic level and curriculum."
                )
            })

        # Validate optional academic class.
        if academic_class:
            if academic_class.organization_id != organization.id:
                raise serializers.ValidationError({
                    "academic_class": (
                        "This class is not part of AB Tech Bridge Academy."
                    )
                })

            if academic_class.academic_year_id != academic_year.id:
                raise serializers.ValidationError({
                    "academic_class": (
                        "This class does not belong to the current academic year."
                    )
                })

            if academic_class.level_id != level.id:
                raise serializers.ValidationError({
                    "academic_class": (
                        "This class does not match the selected level."
                    )
                })

            if academic_class.curriculum_id != curriculum.id:
                raise serializers.ValidationError({
                    "academic_class": (
                        "This class uses a different curriculum."
                    )
                })

        # Validate Academy membership.
        membership = SchoolMembership.objects.filter(
            organization=organization,
            user=student,
        ).first()

        if membership and membership.role != SchoolMembership.Role.STUDENT:
            raise serializers.ValidationError(
                "Your account already has another role in this Academy."
            )

        if membership and not membership.is_active:
            raise serializers.ValidationError(
                "Your Academy membership is inactive. Please contact the Academy."
            )

        # Prevent duplicate enrollment in the same year.
        if AcademicEnrollment.objects.filter(
            organization=organization,
            student=student,
            level=level,
            curriculum=curriculum,
            academic_year=academic_year,
        ).exists():
            raise serializers.ValidationError(
                "You are already enrolled in this level for the current academic year."
            )

        attrs["organization"] = organization
        attrs["academic_year"] = academic_year

        # Make First Term available to the enrollment response.
        self.first_term = first_term

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop("programme")

        student = self.context["request"].user
        organization = validated_data.pop("organization")

        # Serialize concurrent self-enrollment requests for this student.
        # Recheck inside the transaction to prevent simultaneous submissions
        # from creating multiple initial enrollments.
        type(student).objects.select_for_update().get(pk=student.pk)
        level = validated_data["level"]
        if level.code != "FORM-1" or level.order != 1:
            raise serializers.ValidationError({
                "level": "Initial self-enrollment is available only for Form 1."
            })
        if AcademicEnrollment.objects.filter(
            organization=organization,
            student=student,
            level__programme_id=level.programme_id,
        ).exists():
            raise serializers.ValidationError({
                "level": "You already have an enrollment in this programme."
            })

        membership, created = SchoolMembership.objects.get_or_create(
            organization=organization,
            user=student,
            defaults={
                "role": SchoolMembership.Role.STUDENT,
                "is_active": True,
            },
        )

        if membership.role != SchoolMembership.Role.STUDENT:
            raise serializers.ValidationError(
                "This account cannot be enrolled as a student."
            )

        if not membership.is_active:
            raise serializers.ValidationError(
                "Your Academy membership is inactive."
            )

        curriculum = validated_data["curriculum"]
        level = validated_data["level"]

        total_lessons = AcademicLesson.objects.filter(
            module__subject__term__curriculum=curriculum,
            module__subject__term__level=level,
            module__is_published=True,
            is_published=True,
        ).count()

        enrollment = AcademicEnrollment.objects.create(
            organization=organization,
            student=student,
            total_lessons=total_lessons,
            completed_lessons=0,
            progress_percentage=0,
            total_learning_minutes=0,
            **validated_data,
        )

        # FTA_CLASS_FULFILLMENT_V1
        from learning.services.enrollment_class_fulfillment import schedule_class_placement
        schedule_class_placement(enrollment=enrollment)
        return enrollment



class AcademicLessonObjectiveSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonObjective
        fields = [
            "id",
            "title",
            "description",
            "order",
        ]


class AcademicLessonSectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonSection
        fields = [
            "id",
            "section_type",
            "title",
            "content",
            "configuration",
            "file",
            "external_url",
            "order",
        ]


class AcademicLessonResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonResource
        fields = [
            "id",
            "title",
            "description",
            "resource_type",
            "file",
            "external_url",
            "order",
            "is_downloadable",
        ]


class LabEnvironmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabEnvironment
        fields = [
            "id",
            "name",
            "environment_type",
            "description",
            "configuration",
        ]


class LabExerciseSerializer(serializers.ModelSerializer):
    environment = LabEnvironmentSerializer(read_only=True)

    class Meta:
        model = LabExercise
        fields = [
            "id",
            "title",
            "instructions",
            "starter_data",
            "expected_outcome",
            "order",
            "environment",
        ]


class AcademicAssessmentSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicAssessment
        fields = [
            "id",
            "title",
            "description",
            "instructions",
            "assessment_type",
            "total_marks",
            "passing_score",
            "time_limit_minutes",
            "max_attempts",
            "available_from",
            "available_until",
        ]


class AcademicQuestionOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicQuestionOption
        fields = [
            "id",
            "text",
            "order",
        ]


class AcademicQuestionSerializer(serializers.ModelSerializer):
    options = AcademicQuestionOptionSerializer(many=True, read_only=True)

    class Meta:
        model = AcademicQuestion
        fields = [
            "id",
            "question",
            "question_type",
            "points",
            "order",
            "options",
        ]


class AcademicLessonDiscussionReplySerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(
        source="author.full_name",
        read_only=True,
    )

    class Meta:
        model = AcademicLessonDiscussionReply
        fields = [
            "id",
            "author",
            "author_name",
            "message",
            "is_teacher_response",
            "is_edited",
            "created_at",
            "updated_at",
        ]


class AcademicLessonDiscussionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(
        source="author.full_name",
        read_only=True,
    )

    replies = AcademicLessonDiscussionReplySerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = AcademicLessonDiscussion
        fields = [
            "id",
            "title",
            "message",
            "status",
            "is_pinned",
            "author",
            "author_name",
            "replies",
            "created_at",
            "updated_at",
        ]


from .models import AcademicClassAnnouncement


from rest_framework import serializers

from .models import AcademicClassAnnouncement


class AcademicClassAnnouncementSerializer(serializers.ModelSerializer):
    teacher_name = serializers.SerializerMethodField()
    level_name = serializers.CharField(
        source="level.__str__",
        read_only=True,
    )

    class Meta:
        model = AcademicClassAnnouncement
        fields = [
            "id",
            "title",
            "message",
            "announcement_type",
            "level",
            "level_name",
            "academic_year",
            "curriculum",
            "teacher",
            "teacher_name",
            "attachment",
            "is_pinned",
            "is_published",
            "scheduled_at",
            "published_at",
            "expires_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_teacher_name(self, obj):
        if not obj.teacher:
            return None

        return (
            getattr(obj.teacher, "full_name", None)
            or obj.teacher.get_full_name()
            or obj.teacher.email
        )










from rest_framework import serializers

from .models import (
    AcademicLessonDiscussion,
    AcademicLessonDiscussionReply,
)


class LearningBoardAnswerSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(
        source="author.full_name",
        read_only=True,
    )

    content = serializers.CharField(
        source="message",
        read_only=True,
    )

    replies = serializers.SerializerMethodField()

    class Meta:
        model = AcademicLessonDiscussionReply
        fields = [
            "id",
            "author",
            "author_name",
            "content",
            "message",
            "is_teacher_response",
            "is_edited",
            "created_at",
            "updated_at",
            "replies",
        ]

    def get_replies(self, obj):
        queryset = obj.child_replies.select_related(
            "author"
        ).order_by("created_at")

        return LearningBoardAnswerSerializer(
            queryset,
            many=True,
            context=self.context,
        ).data


class LearningBoardQuestionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(
        source="author.full_name",
        read_only=True,
    )

    content = serializers.CharField(
        source="message",
        read_only=True,
    )

    is_resolved = serializers.SerializerMethodField()

    answers = serializers.SerializerMethodField()

    class Meta:
        model = AcademicLessonDiscussion
        fields = [
            "id",
            "title",
            "author",
            "author_name",
            "content",
            "message",
            "status",
            "is_resolved",
            "is_pinned",
            "created_at",
            "updated_at",
            "answers",
        ]

    def get_is_resolved(self, obj):
        return obj.status == AcademicLessonDiscussion.Status.RESOLVED

    def get_answers(self, obj):
        queryset = obj.replies.filter(
            parent__isnull=True
        ).select_related(
            "author"
        ).order_by("created_at")

        return LearningBoardAnswerSerializer(
            queryset,
            many=True,
            context=self.context,
        ).data
    


from rest_framework import serializers

from .models import (
    AcademicLessonReview,
    AcademicLessonReviewHelpful,
)


class AcademicLessonReviewSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(read_only=True)
    is_mine = serializers.SerializerMethodField()
    is_helpful = serializers.SerializerMethodField()

    class Meta:
        model = AcademicLessonReview
        fields = [
            "id",
            "lesson",
            "student_name",
            "rating",
            "title",
            "review",
            "teacher_response",
            "responded_at",
            "helpful_count",
            "is_mine",
            "is_helpful",
            "created_at",
            "updated_at",
            "edited_at",
        ]
        read_only_fields = [
            "id",
            "lesson",
            "student_name",
            "teacher_response",
            "responded_at",
            "helpful_count",
            "is_mine",
            "is_helpful",
            "created_at",
            "updated_at",
            "edited_at",
        ]

    def get_is_mine(self, obj):
        request = self.context.get("request")

        if not request or not request.user.is_authenticated:
            return False

        return obj.enrollment.student_id == request.user.id

    def get_is_helpful(self, obj):
        request = self.context.get("request")

        if not request or not request.user.is_authenticated:
            return False

        # The view can annotate this value to avoid extra queries.
        annotated_value = getattr(obj, "user_found_helpful", None)

        if annotated_value is not None:
            return annotated_value

        return obj.helpful_votes.filter(user=request.user).exists()


class AcademicLessonReviewCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonReview
        fields = [
            "rating",
            "title",
            "review",
        ]

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError(
                "Rating must be between 1 and 5 stars."
            )

        return value

    def validate_review(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Please write your lesson feedback."
            )

        if len(value) > 5000:
            raise serializers.ValidationError(
                "Your review cannot exceed 5000 characters."
            )

        return value

    def validate_title(self, value):
        return value.strip()


class AcademicLessonReviewTeacherResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonReview
        fields = ["teacher_response"]

    def validate_teacher_response(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Please provide a response."
            )

        if len(value) > 5000:
            raise serializers.ValidationError(
                "Your response cannot exceed 5000 characters."
            )

        return value


class AcademicLessonReviewModerationSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonReview
        fields = [
            "moderation_status",
            "moderation_note",
        ]

    def validate_moderation_note(self, value):
        return value.strip()



from .models import AcademicLessonNote


class AcademicLessonNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicLessonNote
        fields = [
            "id",
            "content",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]

    def validate_content(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Note content cannot be empty."
            )

        if len(value) > 10000:
            raise serializers.ValidationError(
                "Note cannot exceed 10,000 characters."
            )

        return value
    



from django.utils import timezone
from rest_framework import serializers

from .models import (
    AcademicLiveSession,
    AcademicClass,
    AcademicSubject,
    AcademicLesson,
    AcademicTeachingAssignment,
    SchoolMembership,
)


class AcademicLiveSessionCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = AcademicLiveSession
        fields = [
            "id",
            "academic_class",
            "subject",
            "lesson",
            "title",
            "description",
            "scheduled_start",
            "scheduled_end",
            "max_participants",
            "allow_student_microphone",
            "allow_student_camera",
            "allow_student_screen_share",
            "chat_enabled",
            "student_chat_enabled",
            "recording_enabled",
            "level",
"status",
"provider",
"room_name",
"actual_started_at",
"actual_ended_at",
"recording_status",
        ]
        read_only_fields = [
    "id",
    "level",
    "status",
    "provider",
    "room_name",
    "actual_started_at",
    "actual_ended_at",
    "recording_status",
]

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user

        academic_class = attrs["academic_class"]
        subject = attrs["subject"]
        lesson = attrs.get("lesson")

        # Ensure the class belongs to the same subject curriculum and level.
        if (
            subject.term.curriculum_id != academic_class.curriculum_id
            or subject.term.level_id != academic_class.level_id
        ):
            raise serializers.ValidationError({
                "subject": (
                    "This subject does not belong to the selected "
                    "class's curriculum and level."
                )
            })

        # If a lesson is selected, it must belong to this subject.
        if lesson and lesson.module.subject_id != subject.id:
            raise serializers.ValidationError({
                "lesson": "This lesson does not belong to the selected subject."
            })

        # Ensure the selected teacher has an active teaching assignment.
        from learning.models import AcademicTermAppointment
        assigned = AcademicTermAppointment.objects.filter(
            level_id=academic_class.level_id,
            term_number=subject.term.term_number,
            teacher__is_active=True,
            teacher__role="TEACHER",
            teacher=user,
            is_active=True,
        ).exists()

        # School administrators and principals may schedule sessions too.
        is_school_admin = SchoolMembership.objects.filter(
            organization=academic_class.organization,
            user=user,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SCHOOL_ADMIN,
                SchoolMembership.Role.PRINCIPAL,
            ],
        ).exists()

        if not assigned and not is_school_admin:
            raise serializers.ValidationError({
                "academic_class": (
                    "You are not appointed to teach this term "
                    "in the selected class."
                )
            })

        # Validate the schedule.
        scheduled_start = attrs["scheduled_start"]
        scheduled_end = attrs["scheduled_end"]

        if scheduled_end <= scheduled_start:
            raise serializers.ValidationError({
                "scheduled_end": "The session must end after it starts."
            })

        if scheduled_start <= timezone.now():
            raise serializers.ValidationError({
                "scheduled_start": "Please select a future start time."
            })

        # Student chat cannot be enabled when chat itself is disabled.
        if (
            not attrs.get("chat_enabled", True)
            and attrs.get("student_chat_enabled", True)
        ):
            raise serializers.ValidationError({
                "student_chat_enabled": (
                    "Student chat cannot be enabled when classroom chat is disabled."
                )
            })

        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        academic_class = validated_data["academic_class"]

        return AcademicLiveSession.objects.create(
        **validated_data,
        level=academic_class.level,
        teacher=request.user,
        created_by=request.user,
        provider=AcademicLiveSession.Provider.LIVEKIT,
        status=AcademicLiveSession.Status.SCHEDULED,
    )




from rest_framework import serializers

from .models import (
    AcademicLiveParticipant,
    AcademicLiveChatMessage,
)


from rest_framework import serializers

from .models import (
    AcademicLiveChatMessage,
    AcademicLiveParticipant,
)


class AcademicLiveChatSenderSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    user_id = serializers.IntegerField()
    name = serializers.CharField()
    role = serializers.CharField()


class AcademicLiveChatReplySerializer(serializers.ModelSerializer):
    sender = serializers.SerializerMethodField()

    class Meta:
        model = AcademicLiveChatMessage
        fields = [
            "id",
            "message",
            "sender",
            "created_at",
        ]

    def get_sender(self, obj):
        if not obj.sender:
            return None

        return {
            "id": obj.sender_id,
            "user_id": obj.sender_id,
            "name": (
                getattr(obj.sender, "full_name", None)
                or obj.sender.get_full_name()
                or getattr(obj.sender, "email", None)
                or "Classroom participant"
            ),
        }


class AcademicLiveChatMessageSerializer(serializers.ModelSerializer):
    sender = serializers.SerializerMethodField()
    reply_to = AcademicLiveChatReplySerializer(read_only=True)
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = AcademicLiveChatMessage
        fields = [
            "id",
            "session",
            "sender",
            "message_type",
            "message",
            "reply_to",
            "is_pinned",
            "is_mine",
            "created_at",
            "edited_at",
        ]
        read_only_fields = fields

    def get_sender(self, obj):
        if not obj.sender:
            return None

        participant = AcademicLiveParticipant.objects.filter(
            session=obj.session,
            user=obj.sender,
        ).only("role").first()

        user = obj.sender

        return {
            "id": user.id,
            "user_id": user.id,
            "name": (
                getattr(user, "full_name", None)
                or user.get_full_name()
                or getattr(user, "email", None)
                or "Classroom participant"
            ),
            "role": (
                participant.role
                if participant
                else "PARTICIPANT"
            ),
        }

    def get_is_mine(self, obj):
        request = self.context.get("request")

        return bool(
            request
            and request.user.is_authenticated
            and obj.sender_id == request.user.id
        )


class AcademicLiveChatMessageCreateSerializer(serializers.Serializer):
    message = serializers.CharField(
        max_length=5000,
        trim_whitespace=True,
    )

    message_type = serializers.ChoiceField(
        choices=[
            AcademicLiveChatMessage.MessageType.TEXT,
            AcademicLiveChatMessage.MessageType.ANNOUNCEMENT,
        ],
        default=AcademicLiveChatMessage.MessageType.TEXT,
        required=False,
    )

    reply_to = serializers.IntegerField(
        required=False,
        allow_null=True,
    )

    def validate_message(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Message cannot be empty."
            )

        return value

    def validate_reply_to(self, value):
        if value is None:
            return None

        session = self.context["session"]

        try:
            return AcademicLiveChatMessage.objects.get(
                pk=value,
                session=session,
                is_deleted=False,
            )
        except AcademicLiveChatMessage.DoesNotExist:
            raise serializers.ValidationError(
                "The message you are replying to does not exist "
                "in this classroom."
            )



from rest_framework import serializers

from .models import (
    TermPracticalLab,
    LabExercise,
    LabEnvironment,
    LabSession,
)


# ============================================================
# STUDENT PRACTICAL LAB ENVIRONMENT SERIALIZER
# ============================================================

class StudentPracticalLabEnvironmentSerializer(
    serializers.ModelSerializer
):

    class Meta:
        model = LabEnvironment

        fields = [
            "id",
            "name",
            "environment_type",
            "description",
            "configuration",
        ]


# ============================================================
# STUDENT PRACTICAL LAB EXERCISE SERIALIZER
# ============================================================

class StudentPracticalLabExerciseSerializer(
    serializers.ModelSerializer
):

    environment = (
        StudentPracticalLabEnvironmentSerializer(
            read_only=True
        )
    )

    lesson_id = serializers.IntegerField(
        read_only=True,
    )

    lesson_title = serializers.CharField(
        source="lesson.title",
        read_only=True,
    )

    module_id = serializers.IntegerField(
        source="lesson.module.id",
        read_only=True,
    )

    module_title = serializers.CharField(
        source="lesson.module.title",
        read_only=True,
    )

    subject_id = serializers.IntegerField(
        source="lesson.module.subject.id",
        read_only=True,
    )

    subject_name = serializers.CharField(
        source="lesson.module.subject.name",
        read_only=True,
    )

    term_id = serializers.IntegerField(
        source="lesson.module.subject.term_id",
        read_only=True,
    )

    status = serializers.SerializerMethodField()

    session_id = serializers.SerializerMethodField()

    completed = serializers.SerializerMethodField()

    started = serializers.SerializerMethodField()

    class Meta:
        model = LabExercise

        fields = [
            "id",
            "title",
            "instructions",
            "order",

            "lesson_id",
            "lesson_title",

            "module_id",
            "module_title",

            "subject_id",
            "subject_name",

            "term_id",

            "environment",

            "status",
            "session_id",
            "completed",
            "started",
        ]

    def get_session(self, obj):
        sessions = self.context.get(
            "session_map",
            {},
        )

        return sessions.get(obj.id)

    def get_status(self, obj):
        session = self.get_session(obj)

        if not session:
            return "NOT_STARTED"

        return session.status

    def get_session_id(self, obj):
        session = self.get_session(obj)

        return session.id if session else None

    def get_completed(self, obj):
        session = self.get_session(obj)

        return bool(
            session
            and session.status
            == LabSession.Status.COMPLETED
        )

    def get_started(self, obj):
        session = self.get_session(obj)

        return bool(
            session
            and session.status
            == LabSession.Status.STARTED
        )


# ============================================================
# TERM PRACTICAL LAB SUMMARY SERIALIZER
# ============================================================

class TermPracticalLabSerializer(
    serializers.ModelSerializer
):

    title = serializers.CharField(
        source="display_title",
        read_only=True,
    )

    term_id = serializers.IntegerField(
        read_only=True,
    )

    term_name = serializers.CharField(
        source="term.name",
        read_only=True,
    )

    term_number = serializers.IntegerField(
        source="term.term_number",
        read_only=True,
    )

    level_id = serializers.IntegerField(
        source="term.level_id",
        read_only=True,
    )

    level_name = serializers.CharField(
        source="term.level.name",
        read_only=True,
    )

    curriculum_id = serializers.IntegerField(
        source="term.curriculum_id",
        read_only=True,
    )

    programme_name = serializers.CharField(
        source="term.level.programme.name",
        read_only=True,
    )

    total_lessons = serializers.SerializerMethodField()

    total_exercises = serializers.SerializerMethodField()

    completed_exercises = (
        serializers.SerializerMethodField()
    )

    started_exercises = (
        serializers.SerializerMethodField()
    )

    progress_percentage = (
        serializers.SerializerMethodField()
    )

    resume_exercise_id = (
        serializers.SerializerMethodField()
    )

    class Meta:
        model = TermPracticalLab

        fields = [
            "id",
            "title",
            "description",
            "cover_image",

            "term_id",
            "term_name",
            "term_number",

            "level_id",
            "level_name",

            "curriculum_id",
            "programme_name",

            "configuration",

            "total_lessons",
            "total_exercises",
            "completed_exercises",
            "started_exercises",
            "progress_percentage",
            "resume_exercise_id",

            "is_published",
        ]

    def get_stats(self, obj):
        stats_map = self.context.get(
            "stats_map",
            {},
        )

        return stats_map.get(
            obj.term_id,
            {},
        )

    def get_total_lessons(self, obj):
        return self.get_stats(obj).get(
            "total_lessons",
            0,
        )

    def get_total_exercises(self, obj):
        return self.get_stats(obj).get(
            "total_exercises",
            0,
        )

    def get_completed_exercises(self, obj):
        return self.get_stats(obj).get(
            "completed_exercises",
            0,
        )

    def get_started_exercises(self, obj):
        return self.get_stats(obj).get(
            "started_exercises",
            0,
        )

    def get_progress_percentage(self, obj):
        return self.get_stats(obj).get(
            "progress_percentage",
            0,
        )

    def get_resume_exercise_id(self, obj):
        return self.get_stats(obj).get(
            "resume_exercise_id",
            None,
        )