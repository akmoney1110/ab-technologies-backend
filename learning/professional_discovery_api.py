from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from learning.models import Course
from learning.professional_preview_api import enrollment


class ProfessionalDiscovery(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        # Preserve existing development authorization.
        current = enrollment(request.user)

        courses = Course.objects.select_related(
            "category"
        ).order_by("title")

        catalogue = []

        for course in courses:

            thumbnail = None

            if course.thumbnail:
                thumbnail = request.build_absolute_uri(
                    course.thumbnail.url
                )

            catalogue.append({
                "id": course.pk,
                "title": course.title,
                "department": (
                    course.category.name
                    if course.category_id
                    else "Professional Studies"
                ),
                "description": course.short_description,
                "difficulty": course.difficulty,
                "duration_hours": float(
                    course.duration_hours or 0
                ),
                "thumbnail": thumbnail,
                "status": course.status,
                "current": course.pk == current.course_id,
                "related": (
                    course.category_id
                    == current.course.category_id
                ),
            })

        recommended = sorted(
            [
                c for c in catalogue
                if not c["current"]
            ],
            key=lambda c: (
                not c["related"],
                c["title"],
            ),
        )[:6]

        return Response({
            "preview": True,
            "current_course_id": current.course_id,
            "total_courses": len(catalogue),
            "departments": sorted({
                c["department"] for c in catalogue
            }),
            "recommended": recommended,
            "catalogue": catalogue,
        })
