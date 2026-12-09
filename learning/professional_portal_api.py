from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from learning.models import Course
from learning.services.professional_access import (
    authorized_enrollments,
)


def course_payload(course, request):
    thumbnail = None

    if course.thumbnail:
        thumbnail = request.build_absolute_uri(
            course.thumbnail.url
        )

    return {
        "id": course.pk,
        "title": course.title,
        "slug": course.slug,
        "department": (
            course.category.name
            if course.category_id else "Professional Studies"
        ),
        "description": course.short_description,
        "difficulty": course.difficulty,
        "duration_hours": float(course.duration_hours or 0),
        "thumbnail": thumbnail,
        "is_free": course.is_free,
    }


class ProfessionalPortal(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        if not user.is_active or user.role != "STUDENT":
            raise PermissionDenied(
                "Professional student access required."
            )

        enrollments = list(
            authorized_enrollments(user).select_related(
                "course__category"
            )
        )

        enrolled_ids = {
            e.course_id for e in enrollments
        }

        courses = Course.objects.filter(
            status__iexact="PUBLISHED",
            published_at__lte=timezone.now(),
        ).select_related("category").order_by("title")

        catalogue = []

        for course in courses:

            item = course_payload(course, request)

            item["enrolled"] = (
                course.pk in enrolled_ids
            )

            catalogue.append(item)

        my_courses = []

        for e in enrollments:

            item = course_payload(e.course, request)

            item.update({
                "enrollment_id": e.pk,
                "status": e.status,
                "progress": e.progress_percentage,
            })

            my_courses.append(item)

        return Response({
            "student": {
                "name": user.first_name or "Student",
            },
            "summary": {
                "enrolled_courses": len(my_courses),
                "available_courses": len(catalogue),
                "completed_courses": sum(
                    e.status == "COMPLETED"
                    for e in enrollments
                ),
            },
            "my_courses": my_courses,
            "catalogue": catalogue,
            "departments": sorted({
                c["department"] for c in catalogue
            }),
        })
