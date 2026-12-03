# ============================================================
# AB TECH BRIDGE ACADEMY
# PRACTICAL LABORATORY SERVICES
# ============================================================

from .models import (
    AcademicEnrollment,
    LabExercise,
    LabSession,
    TermPracticalLab,
)


# ============================================================
# GET STUDENT'S ACTIVE ACADEMIC ENROLLMENT
# ============================================================

def get_practical_lab_enrollment(user):

    if not user or not user.is_authenticated:
        return None

    if getattr(user, "role", None) != "STUDENT":
        return None

    return _academy_first(AcademicEnrollment.objects.filter(
        student=user,

        status__in=[
            AcademicEnrollment.Status.ENROLLED,
            AcademicEnrollment.Status.IN_PROGRESS,
        ],

    ).select_related(
        "organization",
        "level",
        "level__programme",
        "curriculum",
        "academic_year",

    ).order_by(
        "-enrolled_at",
        "-id",
    ), user, "LEARNING")


# ============================================================
# GET AVAILABLE TERM LABORATORIES
# ============================================================

def get_student_term_laboratories(enrollment):

    return TermPracticalLab.objects.filter(

        term__curriculum_id=enrollment.curriculum_id,

        term__level_id=enrollment.level_id,

        is_published=True,

    ).select_related(
        "term",
        "term__level",
        "term__level__programme",
        "term__curriculum",

    ).order_by(
        "term__term_number",
        "id",
    )


# ============================================================
# GET A SPECIFIC STUDENT TERM LABORATORY
# ============================================================

def get_student_term_laboratory(
    enrollment,
    term_id,
):

    return get_student_term_laboratories(
        enrollment
    ).filter(
        term_id=term_id,
    ).first()


# ============================================================
# GET PUBLISHED PRACTICAL EXERCISES
# ============================================================

def get_term_lab_exercises(
    enrollment,
    term_ids,
):

    return LabExercise.objects.filter(

        lesson__module__subject__term_id__in=term_ids,

        lesson__module__subject__term__curriculum_id=(
            enrollment.curriculum_id
        ),

        lesson__module__subject__term__level_id=(
            enrollment.level_id
        ),

        lesson__module__subject__term__practical_lab__is_published=True,

        lesson__module__is_published=True,

        lesson__is_published=True,

        is_published=True,

        environment__is_active=True,

    ).select_related(

        "lesson",

        "lesson__module",

        "lesson__module__subject",

        "lesson__module__subject__term",

        "environment",

    ).order_by(

        "lesson__module__subject__term__term_number",

        "lesson__module__subject__order",

        "lesson__module__order",

        "lesson__order",

        "order",

        "id",
    )


# ============================================================
# GET STUDENT LAB SESSION MAP
# ============================================================

def get_lab_session_map(
    enrollment,
    exercise_ids,
):
    """
    Returns one representative session per exercise.

    Completed exercises retain their completed status.

    Otherwise, the latest active session is returned.
    """

    if not exercise_ids:
        return {}

    sessions = LabSession.objects.filter(

        enrollment=enrollment,

        exercise_id__in=exercise_ids,

        status__in=[
            LabSession.Status.STARTED,
            LabSession.Status.COMPLETED,
        ],

    ).order_by(
        "-started_at",
        "-id",
    )

    session_map = {}

    for session in sessions:

        existing = session_map.get(
            session.exercise_id
        )

        if existing is None:

            session_map[
                session.exercise_id
            ] = session

            continue

        if (
            session.status
            == LabSession.Status.COMPLETED

            and existing.status
            != LabSession.Status.COMPLETED
        ):

            session_map[
                session.exercise_id
            ] = session

    return session_map


# ============================================================
# BUILD LABORATORY PROGRESS
# ============================================================

def build_term_lab_stats(
    laboratories,
    exercises,
    session_map,
):

    stats_map = {}

    for laboratory in laboratories:

        stats_map[laboratory.term_id] = {

            "lesson_ids": set(),

            "total_lessons": 0,

            "total_exercises": 0,

            "completed_exercises": 0,

            "started_exercises": 0,

            "progress_percentage": 0,

            "resume_exercise_id": None,

            "latest_started_at": None,

            "first_unfinished_exercise_id": None,
        }

    for exercise in exercises:

        term_id = (
            exercise.lesson.module.subject.term_id
        )

        stats = stats_map.get(term_id)

        if stats is None:
            continue

        stats["lesson_ids"].add(
            exercise.lesson_id
        )

        stats["total_exercises"] += 1

        session = session_map.get(
            exercise.id
        )

        is_completed = (
            session is not None

            and session.status
            == LabSession.Status.COMPLETED
        )

        is_started = (
            session is not None

            and session.status
            == LabSession.Status.STARTED
        )

        if is_completed:

            stats["completed_exercises"] += 1

        else:

            if (
                stats["first_unfinished_exercise_id"]
                is None
            ):

                stats[
                    "first_unfinished_exercise_id"
                ] = exercise.id

        if is_started:

            stats["started_exercises"] += 1

            latest_started_at = stats[
                "latest_started_at"
            ]

            if (
                latest_started_at is None

                or session.started_at
                > latest_started_at
            ):

                stats[
                    "latest_started_at"
                ] = session.started_at

                stats[
                    "resume_exercise_id"
                ] = exercise.id

    # Calculate the final laboratory progress.

    for term_id, stats in stats_map.items():

        stats["total_lessons"] = len(
            stats["lesson_ids"]
        )

        total = stats["total_exercises"]

        completed = stats[
            "completed_exercises"
        ]

        stats["progress_percentage"] = (
            round(
                (completed / total) * 100,
                2,
            )

            if total > 0

            else 0
        )

        # If there is no active session,
        # suggest the first unfinished exercise.

        if stats["resume_exercise_id"] is None:

            stats["resume_exercise_id"] = stats[
                "first_unfinished_exercise_id"
            ]

        # Remove internal calculation fields.

        stats.pop(
            "lesson_ids",
            None,
        )

        stats.pop(
            "latest_started_at",
            None,
        )

        stats.pop(
            "first_unfinished_exercise_id",
            None,
        )

    return stats_map


# ============================================================
# GROUP EXERCISES INTO SUBJECTS, MODULES AND LESSONS
# ============================================================

def build_lab_curriculum(
    exercises,
    serialized_exercises,
):
    """
    Converts the flat exercise queryset into:

    Subjects
        Modules
            Lessons
                Practical Exercises
    """

    subjects = {}

    for exercise, exercise_data in zip(
        exercises,
        serialized_exercises,
    ):

        lesson = exercise.lesson

        module = lesson.module

        subject = module.subject

        # SUBJECT

        if subject.id not in subjects:

            subjects[subject.id] = {

                "id": subject.id,

                "name": subject.name,

                "code": subject.code,

                "description": subject.description,

                "order": subject.order,

                "modules": {},
            }

        subject_data = subjects[
            subject.id
        ]

        # MODULE

        if module.id not in subject_data["modules"]:

            subject_data["modules"][module.id] = {

                "id": module.id,

                "title": module.title,

                "description": module.description,

                "order": module.order,

                "lessons": {},
            }

        module_data = subject_data[
            "modules"
        ][module.id]

        # LESSON

        if lesson.id not in module_data["lessons"]:

            module_data["lessons"][lesson.id] = {

                "id": lesson.id,

                "title": lesson.title,

                "description": lesson.description,

                "lesson_type": lesson.lesson_type,

                "duration_minutes": (
                    lesson.duration_minutes
                ),

                "order": lesson.order,

                "exercises": [],
            }

        lesson_data = module_data[
            "lessons"
        ][lesson.id]

        # EXERCISE

        lesson_data["exercises"].append(
            exercise_data
        )

    # Convert dictionaries into ordered lists.

    curriculum = []

    for subject_data in subjects.values():

        modules = []

        for module_data in subject_data[
            "modules"
        ].values():

            lessons = []

            for lesson_data in module_data[
                "lessons"
            ].values():

                lesson_exercises = lesson_data[
                    "exercises"
                ]

                total = len(
                    lesson_exercises
                )

                completed = sum(
                    1

                    for exercise in lesson_exercises

                    if exercise["completed"]
                )

                lesson_data[
                    "total_exercises"
                ] = total

                lesson_data[
                    "completed_exercises"
                ] = completed

                lesson_data[
                    "progress_percentage"
                ] = (
                    round(
                        (completed / total) * 100,
                        2,
                    )

                    if total > 0

                    else 0
                )

                lessons.append(
                    lesson_data
                )

            module_data["lessons"] = lessons

            modules.append(
                module_data
            )

        subject_data["modules"] = modules

        curriculum.append(
            subject_data
        )

    return curriculum
from learning.services.academy_access_selection import require as _academy_require, first as _academy_first, allowed as _academy_list
