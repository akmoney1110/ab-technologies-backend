from learning.services.term_progression import TermProgressionService

# Replace these three classes in learning/views.py; retain its existing imports.

class MyAcademicEnrollmentAPIView(APIView):
    """
    Returns the authenticated student's personal Academy information,
    unlocked term curriculum, lesson progress and practical lab exercises.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if getattr(user, "role", None) != "STUDENT":
            return Response(
                {"detail": "This endpoint is for student accounts only."},
                status=status.HTTP_403_FORBIDDEN,
            )

        school_profile = SchoolProfile.objects.filter(
            is_abtechbridge_school=True
        ).select_related("organization").first()

        if not school_profile:
            return Response(
                {"detail": "AB Tech Bridge Academy has not been configured."},
                status=status.HTTP_404_NOT_FOUND,
            )

        organization = school_profile.organization

        # Confirm that this student has an active Academy membership.
        membership = SchoolMembership.objects.filter(
            organization=organization,
            user=user,
            role=SchoolMembership.Role.STUDENT,
            is_active=True,
        ).first()

        if not membership:
            return Response(
                {
                    "enrolled": False,
                    "message": "You do not have an active student membership.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Only retrieve this authenticated student's enrollment.
        enrollment = AcademicEnrollment.objects.filter(
            organization=organization,
            student=user,
        ).select_related(
            "organization",
            "student",
            "level",
            "level__programme",
            "curriculum",
            "academic_year",
            "academic_class",
        ).order_by("-enrolled_at").first()

        if not enrollment:
            return Response(
                {
                    "enrolled": False,
                    "message": "You have not completed academic enrollment.",
                    "next_step": "/academy/enroll",
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        progression = TermProgressionService.get_state(enrollment)
        current_term = progression["current_term"]
        unlocked_term_ids = progression["unlocked_term_ids"]

        if not current_term:
            return Response(
                {
                    "enrolled": True,
                    "curriculum_configured": False,
                    "message": (
                        "First Term has not been configured "
                        "for your enrolled curriculum."
                    ),
                    "enrollment": {
                        "id": enrollment.id,
                        "level": enrollment.level.name,
                        "programme": enrollment.level.programme.name,
                        "curriculum": enrollment.curriculum.version,
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )

        # Get subjects for unlocked terms.
        subjects = AcademicSubject.objects.filter(
            term_id__in=unlocked_term_ids,
        ).select_related("term").order_by("term__term_number", "order", "id")

        curriculum_data = []
        all_lesson_ids = []

        for subject in subjects:
            modules = AcademicModule.objects.filter(
                subject=subject,
                is_published=True,
            ).order_by("order", "id")

            module_data = []

            for module in modules:
                lessons = AcademicLesson.objects.filter(
                    module=module,
                    is_published=True,
                ).order_by("order", "id")

                lesson_data = []

                for lesson in lessons:
                    all_lesson_ids.append(lesson.id)

                    # Resources attached to this published lesson.
                    resources = AcademicLessonResource.objects.filter(
                        lesson=lesson,
                        is_published=True,
                    ).order_by("order", "id")

                    # Published practical exercises attached to this lesson.
                    exercises = LabExercise.objects.filter(
                        lesson=lesson,
                        is_published=True,
                        environment__is_active=True,
                    ).select_related(
                        "environment",
                    ).order_by("order", "id")

                    lesson_data.append({
                        "id": lesson.id,
                        "title": lesson.title,
                        "lesson_type": lesson.lesson_type,
                        "description": lesson.description,
                        "content": lesson.content,
                        "video_url": lesson.video_url,
                        "resource_file": (
                            lesson.resource_file.url
                            if lesson.resource_file
                            else None
                        ),
                        "duration_minutes": lesson.duration_minutes,
                        "order": lesson.order,
                        "resources": [
                            {
                                "id": resource.id,
                                "title": resource.title,
                                "description": resource.description,
                                "resource_type": resource.resource_type,
                                "file": (
                                    publication_file_url(resource.file)
                                    if resource.file
                                    else None
                                ),
                                "external_url": resource.external_url,
                                "is_downloadable": resource.is_downloadable,
                            }
                            for resource in resources
                        ],
                        "practical_exercises": [
                            {
                                "id": exercise.id,
                                "title": exercise.title,
                                "instructions": exercise.instructions,
                                "starter_data": exercise.starter_data,
                                
                                "environment": {
                                    "id": exercise.environment.id,
                                    "name": exercise.environment.name,
                                    "type": exercise.environment.environment_type,
                                    "description": exercise.environment.description,
                                    "configuration": exercise.environment.configuration,
                                },
                            }
                            for exercise in exercises
                        ],
                    })

                module_data.append({
                    "id": module.id,
                    "title": module.title,
                    "description": module.description,
                    "order": module.order,
                    "lessons": lesson_data,
                    "total_lessons": len(lesson_data),
                })

            curriculum_data.append({
                "id": subject.id,
                "term_id": subject.term_id,
                "term_number": subject.term.term_number,
                "term_name": subject.term.name,
                "name": subject.name,
                "code": subject.code,
                "description": subject.description,
                "order": subject.order,
                "is_required": subject.is_required,
                "modules": module_data,
                "total_modules": len(module_data),
                "total_lessons": sum(
                    module["total_lessons"] for module in module_data
                ),
            })

        # Retrieve actual progress belonging to this enrollment.
        progress_records = AcademicLessonProgress.objects.filter(
            enrollment=enrollment,
            lesson_id__in=all_lesson_ids,
        ).select_related("lesson")

        progress_by_lesson = {
            item.lesson_id: item
            for item in progress_records
        }

        total_lessons = len(all_lesson_ids)

        completed_lessons = sum(
            1
            for item in progress_records
            if item.completed
        )

        progress_percentage = (
            round((completed_lessons / total_lessons) * 100, 2)
            if total_lessons
            else 0
        )

        total_learning_seconds = sum(
            item.time_spent_seconds
            for item in progress_records
        )

        total_learning_minutes = total_learning_seconds // 60

        last_activity = progress_records.order_by(
            "-updated_at"
        ).values_list("updated_at", flat=True).first()

        # Add each lesson's actual progress to the curriculum response.
        for subject in curriculum_data:
            for module in subject["modules"]:
                for lesson in module["lessons"]:
                    progress = progress_by_lesson.get(lesson["id"])

                    lesson["progress"] = {
                        "started": bool(progress and progress.started_at),
                        "completed": bool(progress and progress.completed),
                        "progress_percentage": (
                            progress.progress_percentage if progress else 0
                        ),
                        "last_position_seconds": (
                            progress.last_position_seconds if progress else 0
                        ),
                        "time_spent_seconds": (
                            progress.time_spent_seconds if progress else 0
                        ),
                        "started_at": (
                            progress.started_at if progress else None
                        ),
                        "completed_at": (
                            progress.completed_at if progress else None
                        ),
                    }

        # Retrieve this student's own lab sessions for the exercises
        # currently included in unlocked terms.
        exercise_ids = LabExercise.objects.filter(
            lesson_id__in=all_lesson_ids,
            is_published=True,
            environment__is_active=True,
        ).values_list("id", flat=True)

        lab_sessions = LabSession.objects.filter(
            enrollment=enrollment,
            exercise_id__in=exercise_ids,
        ).select_related("exercise")

        lab_session_data = [
            {
                "id": session.id,
                "exercise_id": session.exercise_id,
                "exercise_title": session.exercise.title,
                "status": session.status,
                "workspace_state": session.workspace_state,
                "started_at": session.started_at,
                "completed_at": session.completed_at,
            }
            for session in lab_sessions
        ]

        return Response({
            "enrolled": True,
            "curriculum_configured": True,

            "student": {
                "id": user.id,
                "email": user.email,
                "full_name": (
                    user.get_full_name()
                    if hasattr(user, "get_full_name")
                    else str(user)
                ),
            },

            "enrollment": {
                "id": enrollment.id,
                "programme": enrollment.level.programme.name,
                "programme_type": enrollment.level.programme.programme_type,
                "level": enrollment.level.name,
                "level_code": enrollment.level.code,
                "curriculum": enrollment.curriculum.version,
                "academic_year": (
                    enrollment.academic_year.name
                    if enrollment.academic_year
                    else None
                ),
                "academic_class": (
                    enrollment.academic_class.name
                    if enrollment.academic_class
                    else None
                ),
                "learning_mode": enrollment.learning_mode,
                "status": enrollment.status,
                "enrolled_at": enrollment.enrolled_at,
            },

            "current_term": {
                "id": current_term.id,
                "name": current_term.name,
                "term_number": current_term.term_number,
                "description": current_term.description,
            },
            "progress_percentage": progress_percentage,
            "total_lessons": total_lessons,
            "completed_lessons": completed_lessons,
            "total_learning_minutes": total_learning_minutes,

            "progress": {
                "percentage": progress_percentage,
                "total_lessons": total_lessons,
                "completed_lessons": completed_lessons,
                "remaining_lessons": total_lessons - completed_lessons,
                "total_learning_minutes": total_learning_minutes,
                "last_activity_at": last_activity,
            },

            "curriculum": curriculum_data,
            "terms": progression["terms"],
            "all_terms_finalized": progression["all_terms_finalized"],
            "unlocked_term_ids": sorted(unlocked_term_ids),

            "lab_sessions": lab_session_data,
        })

class StudentAcademicLessonDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        student = request.user

        if getattr(student, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can access lessons."},
                status=403,
            )

        enrollment = AcademicEnrollment.objects.filter(
            student=student,
            status__in=[
                AcademicEnrollment.Status.ENROLLED,
                AcademicEnrollment.Status.IN_PROGRESS,
            ],
        ).select_related(
            "organization",
            "level",
            "curriculum",
            "academic_year",
            "academic_class",
        ).order_by("-enrolled_at").first()

        if not enrollment:
            return Response(
                {"detail": "You do not have an active academic enrollment."},
                status=403,
            )

        lesson = get_object_or_404(
            AcademicLesson.objects.select_related(
                "module",
                "module__subject",
                "module__subject__term",
            ).prefetch_related(
                Prefetch(
                    "objectives",
                    queryset=AcademicLessonObjective.objects.filter(
                        is_active=True
                    ).order_by("order"),
                ),
                Prefetch(
                    "sections",
                    queryset=AcademicLessonSection.objects.filter(
                        is_published=True
                    ).order_by("order"),
                ),
                Prefetch(
                    "resources",
                    queryset=AcademicLessonResource.objects.filter(
                        is_published=True
                    ).order_by("order"),
                ),
                Prefetch(
                    "lab_exercises",
                    queryset=LabExercise.objects.filter(
                        is_published=True,
                        environment__is_active=True,
                    ).select_related("environment").order_by("order"),
                ),
            ),
            pk=lesson_id,
            is_published=True,
            module__is_published=True,
            module__subject__term__curriculum=enrollment.curriculum,
            module__subject__term__level=enrollment.level,
        )

        if not TermProgressionService.can_access_term(
            enrollment, lesson.module.subject.term_id
        ):
            return Response(
                {"detail": "Complete the preceding term examination before accessing this term.",
                 "code": "TERM_LOCKED"},
                status=status.HTTP_403_FORBIDDEN,
            )

        progress, _ = AcademicLessonProgress.objects.get_or_create(
            enrollment=enrollment,
            lesson=lesson,
        )

        # Retrieve assessments linked directly to this lesson.
        assessments = AcademicAssessment.objects.filter(
            lesson=lesson,
            is_published=True,
        ).order_by("id")

        # Retrieve discussions belonging to this lesson and enrollment.
        discussions = AcademicLessonDiscussion.objects.filter(
            lesson=lesson,
            enrollment=enrollment,
        ).select_related("author").prefetch_related(
            "replies",
        ).order_by("-is_pinned", "-created_at")

        def file_url(file_field):
            if not file_field:
                return None

            return request.build_absolute_uri(file_field.url)

        lesson_data = {
            "id": lesson.id,
            "title": lesson.title,
            "description": lesson.description,
            "lesson_type": lesson.lesson_type,
            "content": lesson.content,
            "video_url": lesson.video_url,
            "resource_file": file_url(lesson.resource_file),
            "duration_minutes": lesson.duration_minutes,
            "order": lesson.order,

            "module": {
                "id": lesson.module.id,
                "title": lesson.module.title,
            },

            "subject": {
                "id": lesson.module.subject.id,
                "name": lesson.module.subject.name,
            },

            "term": {
                "id": lesson.module.subject.term.id,
                "name": lesson.module.subject.term.name,
                "term_number": lesson.module.subject.term.term_number,
            },

            "objectives": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "order": item.order,
                }
                for item in lesson.objectives.all()
            ],

            "sections": [
                {
                    "id": item.id,
                    "section_type": item.section_type,
                    "title": item.title,
                    "content": item.content,
                    "configuration": item.configuration,
                    "file": publication_file_url(item.file),
                    "external_url": item.external_url,
                    "order": item.order,
                }
                for item in lesson.sections.all()
            ],

            "resources": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "resource_type": item.resource_type,
                    "file": publication_file_url(item.file),
                    "external_url": item.external_url,
                    "order": item.order,
                    "is_downloadable": item.is_downloadable,
                }
                for item in lesson.resources.filter(is_published=True).order_by('order', 'pk')
            ],

            "lab_exercises": [
                {
                    "id": item.id,
                    "title": item.title,
                    "instructions": item.instructions,
                    "starter_data": item.starter_data,
                    
                    "order": item.order,
                    "environment": {
                        "id": item.environment.id,
                        "name": item.environment.name,
                        "environment_type": item.environment.environment_type,
                        "description": item.environment.description,
                        "configuration": item.environment.configuration,
                    },
                }
                for item in lesson.lab_exercises.all()
            ],

            "assessments": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "instructions": item.instructions,
                    "type": item.assessment_type,
                    "total_marks": item.total_marks,
                    "passing_score": item.passing_score,
                    "time_limit_minutes": item.time_limit_minutes,
                    "max_attempts": item.max_attempts,
                    "available_from": item.available_from,
                    "available_until": item.available_until,
                }
                for item in assessments
            ],

            "progress": {
                "started": progress.started_at is not None,
                "completed": progress.completed,
                "progress_percentage": progress.progress_percentage,
                "last_position_seconds": progress.last_position_seconds,
                "time_spent_seconds": progress.time_spent_seconds,
                "started_at": progress.started_at,
                "completed_at": progress.completed_at,
            },

            "discussions": [
                {
                    "id": discussion.id,
                    "title": discussion.title,
                    "message": discussion.message,
                    "status": discussion.status,
                    "is_pinned": discussion.is_pinned,
                    "author": discussion.author_id,
                    "author_name": getattr(
                        discussion.author, "full_name", str(discussion.author)
                    ),
                    "created_at": discussion.created_at,
                    "replies": [
                        {
                            "id": reply.id,
                            "author": reply.author_id,
                            "author_name": getattr(
                                reply.author,
                                "full_name",
                                str(reply.author),
                            ),
                            "message": reply.message,
                            "is_teacher_response": reply.is_teacher_response,
                            "created_at": reply.created_at,
                        }
                        for reply in discussion.replies.all()
                    ],
                }
                for discussion in discussions
            ],
        }

        return Response({
            "enrollment": {
                "id": enrollment.id,
                "level": enrollment.level.name,
                "curriculum": enrollment.curriculum.version,
                "learning_mode": enrollment.learning_mode,
            },
            "lesson": lesson_data,
        })

class StudentAcademicLessonProgressAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, lesson_id):
        student = request.user

        if getattr(student, "role", None) != "STUDENT":
            return Response(
                {"detail": "Only students can update lesson progress."},
                status=status.HTTP_403_FORBIDDEN,
            )

        enrollment = AcademicEnrollment.objects.filter(
            student=student,
            status__in=["ENROLLED", "IN_PROGRESS"],
        ).order_by("-enrolled_at").first()

        if not enrollment:
            return Response(
                {"detail": "No active academic enrollment found."},
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson = AcademicLesson.objects.filter(
            id=lesson_id,
            is_published=True,
            module__is_published=True,
            module__subject__term__curriculum=enrollment.curriculum,
            module__subject__term__level=enrollment.level,
        ).first()

        if not lesson:
            return Response(
                {"detail": "Lesson not found or unavailable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not TermProgressionService.can_access_term(
            enrollment, lesson.module.subject.term_id
        ):
            return Response(
                {"detail": "Complete the preceding term examination before accessing this term.",
                 "code": "TERM_LOCKED"},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Validate submitted progress values.
        try:
            last_position = int(
                request.data.get("last_position_seconds", 0)
            )
            time_spent = int(
                request.data.get("time_spent_seconds", 0)
            )
            percentage = int(
                request.data.get("progress_percentage", 0)
            )
        except (TypeError, ValueError):
            return Response(
                {"detail": "Progress values must be valid integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if last_position < 0 or time_spent < 0:
            return Response(
                {"detail": "Time values cannot be negative."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not 0 <= percentage <= 100:
            return Response(
                {"detail": "Progress must be between 0 and 100."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        completed = request.data.get("completed", False)

        if not isinstance(completed, bool):
            return Response(
                {"detail": "Completed must be a boolean."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if completed and percentage < 100:
            return Response(
                {
                    "detail": (
                        "A lesson must reach 100% progress "
                        "before it can be marked completed."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            progress, created = (
                AcademicLessonProgress.objects.select_for_update()
                .get_or_create(
                    enrollment=enrollment,
                    lesson=lesson,
                )
            )

            if progress.completed:
                return Response({
                    "detail": "This lesson has already been completed.",
                    "progress": {
                        "completed": True,
                        "progress_percentage": 100,
                        "completed_at": progress.completed_at,
                    },
                })

            now = timezone.now()

            if not progress.started_at:
                progress.started_at = now

            # Keep the highest recorded progress.
            progress.progress_percentage = max(
                progress.progress_percentage,
                percentage,
            )

            progress.last_position_seconds = last_position

            # The frontend sends the time spent during this update,
            # not the student's cumulative total.
            progress.time_spent_seconds += time_spent

            if completed:
                progress.completed = True
                progress.progress_percentage = 100
                progress.completed_at = now

            progress.save()

            # Update the enrollment's overall progress.
            completed_count = AcademicLessonProgress.objects.filter(
                enrollment=enrollment,
                completed=True,
                lesson__module__subject__term__curriculum=enrollment.curriculum,
                lesson__module__subject__term__level=enrollment.level,
                lesson__module__is_published=True,
                lesson__is_published=True,
            ).count()

            total_count = AcademicLesson.objects.filter(
                module__subject__term__curriculum=enrollment.curriculum,
                module__subject__term__level=enrollment.level,
                module__is_published=True,
                is_published=True,
            ).count()

            enrollment.completed_lessons = completed_count
            enrollment.total_lessons = total_count

            enrollment.progress_percentage = (
                round((completed_count / total_count) * 100, 2)
                if total_count else 0
            )

            enrollment.total_learning_minutes = (
                AcademicLessonProgress.objects.filter(
                    enrollment=enrollment
                ).values_list("time_spent_seconds", flat=True)
            )

            enrollment.total_learning_minutes = sum(
                enrollment.total_learning_minutes
            ) // 60

            enrollment.last_activity_at = now

            if completed_count > 0 and enrollment.status == "ENROLLED":
                enrollment.status = "IN_PROGRESS"

            # Only the official Form examination workflow completes enrollment.
            enrollment.save()

        return Response({
            "detail": "Lesson progress saved successfully.",
            "progress": {
                "started": True,
                "completed": progress.completed,
                "progress_percentage": progress.progress_percentage,
                "last_position_seconds": progress.last_position_seconds,
                "time_spent_seconds": progress.time_spent_seconds,
                "started_at": progress.started_at,
                "completed_at": progress.completed_at,
            },
            "enrollment": {
                "progress_percentage": enrollment.progress_percentage,
                "completed_lessons": enrollment.completed_lessons,
                "total_lessons": enrollment.total_lessons,
                "total_learning_minutes": enrollment.total_learning_minutes,
                "status": enrollment.status,
            },
        }, status=status.HTTP_200_OK)


# FINAL_PROTECTED_RESOURCE_URLS_V1
from media_studio.services.publication_urls import (
    publication_file_url,
)
