"""First Tech Academy — professional publication management."""

from django.apps import apps
from django.shortcuts import get_object_or_404
from django.db.models import Q

from rest_framework.response import Response

from .director_records_api import DirectorRecordsBase


Course = apps.get_model("learning", "Course")
Module = apps.get_model("learning", "CourseModule")
Lesson = apps.get_model("learning", "Lesson")
Enrollment = apps.get_model("learning", "Enrollment")
Assignment = apps.get_model(
    "learning", "ProfessionalTeachingAssignment"
)
Policy = apps.get_model(
    "learning", "ProfessionalAdmissionPolicy"
)


def publication_readiness(course):

    blockers = []
    warnings = []

    modules = Module.objects.filter(course=course)

    lessons = Lesson.objects.filter(
        module__course=course
    )

    published_modules = modules.filter(
        is_published=True
    )

    published_lessons = lessons.filter(
        is_published=True,
        module__is_published=True,
    )

    faculty = Assignment.objects.filter(
        course=course,
        is_active=True,
        teacher__is_active=True,
        teacher__role="TEACHER",
        can_host_live_classes=True,
    )

    policies = Policy.objects.filter(course=course)

    total_modules = modules.count()
    total_lessons = lessons.count()

    visible_modules = published_modules.count()
    visible_lessons = published_lessons.count()

    missing_content = published_lessons.filter(
        Q(content="") | Q(content__isnull=True)
    ).count()

    missing_video = published_lessons.filter(
        Q(video_url="") | Q(video_url__isnull=True)
    ).count()

    missing_resources = published_lessons.filter(
        Q(resource_file="") |
        Q(resource_file__isnull=True)
    ).exclude(
        resources__is_published=True
    ).count()

    empty_modules = published_modules.exclude(
        pk__in=published_lessons.values("module_id")
    ).count()

    if not course.title.strip():
        blockers.append("Course title is missing.")

    if not course.short_description.strip():
        blockers.append("Short description is missing.")

    if not course.description.strip():
        blockers.append("Course description is missing.")

    if not course.category.is_active:
        blockers.append("Course department is inactive.")

    if not visible_modules:
        blockers.append("No published curriculum modules.")

    if not visible_lessons:
        blockers.append("No published lessons.")

    if empty_modules:
        blockers.append(
            f"{empty_modules} published modules have no published lessons."
        )

    if not policies.exists():
        blockers.append("Admission policy is missing.")

    if course.course_type in {"LIVE", "HYBRID"}:
        if not faculty.exists():
            blockers.append(
                "No active live classroom teacher assignment."
            )

    if total_modules > visible_modules:
        warnings.append(
            f"{total_modules - visible_modules} unpublished modules."
        )

    if total_lessons > visible_lessons:
        warnings.append(
            f"{total_lessons - visible_lessons} lessons are not publicly available."
        )

    if missing_content:
        warnings.append(
            f"{missing_content} published lessons lack main written content."
        )

    if missing_video:
        warnings.append(
            f"{missing_video} published lessons lack a main video."
        )

    if missing_resources:
        warnings.append(
            f"{missing_resources} published lessons lack attached resources."
        )

    checks = [
        bool(course.title.strip()),
        bool(course.short_description.strip()),
        bool(course.description.strip()),
        course.category.is_active,
        visible_modules > 0,
        visible_lessons > 0,
        empty_modules == 0,
        policies.exists(),
    ]

    if course.course_type in {"LIVE", "HYBRID"}:
        checks.append(faculty.exists())

    score = round(
        sum(bool(check) for check in checks)
        / len(checks) * 100
    )

    return {
        "course_id": course.pk,
        "title": course.title,
        "status": course.status,
        "course_type": course.course_type,

        "structural_readiness_score": score,
        "structural_checks_passed": not blockers,

        "publication_authorized": False,

        "blockers": blockers,
        "warnings": warnings,

        "pending_validation": [
            "Official regional tuition prices",
            "Entrance examination readiness",
            "Production admission authorization",
            "Teacher qualification verification",
        ],

        "curriculum": {
            "modules": total_modules,
            "published_modules": visible_modules,
            "lessons": total_lessons,
            "published_lessons": visible_lessons,
            "missing_written_content": missing_content,
            "missing_video": missing_video,
            "missing_resources": missing_resources,
        },

        "admissions": {
            "policies": policies.count(),
            "open_policies": policies.filter(
                is_open=True
            ).count(),
        },

        "faculty": {
            "active_live_assignments": faculty.count(),
        },

        "students": {
            "total": Enrollment.objects.filter(
                course=course
            ).count(),

            "active": Enrollment.objects.filter(
                course=course,
                status__in=[
                    "ENROLLED",
                    "IN_PROGRESS",
                ],
            ).count(),

            "completed": Enrollment.objects.filter(
                course=course,
                status="COMPLETED",
            ).count(),
        },
    }


class DirectorPublicationReadiness(DirectorRecordsBase):

    def get(self, request, course_id):

        course = get_object_or_404(
            Course.objects.select_related("category"),
            pk=course_id,
        )

        return Response(
            publication_readiness(course)
        )


class DirectorPublicationDirectory(DirectorRecordsBase):

    def get(self, request):

        courses = Course.objects.select_related(
            "category"
        ).order_by("title")

        status = request.query_params.get(
            "status", "ALL"
        ).upper()

        if status in {
            "DRAFT",
            "PUBLISHED",
            "ARCHIVED",
        }:
            courses = courses.filter(status=status)

        search = request.query_params.get(
            "search", ""
        ).strip()

        if search:
            courses = courses.filter(
                title__icontains=search
            )

        records = [
            publication_readiness(course)
            for course in courses
        ]

        return Response({
            "summary": {
                "courses": len(records),

                "structurally_ready": sum(
                    item["structural_checks_passed"]
                    for item in records
                ),

                "requires_attention": sum(
                    not item["structural_checks_passed"]
                    for item in records
                ),

                "published": sum(
                    item["status"] == "PUBLISHED"
                    for item in records
                ),

                "draft": sum(
                    item["status"] == "DRAFT"
                    for item in records
                ),
            },
            "results": records,
        })
