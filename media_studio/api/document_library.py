from django.db.models import (
    Q,
    Count,
    OuterRef,
    Subquery,
)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.models import (
    EducationalDocument,
    EducationalDocumentExport,
)


class DocumentLibraryPagination(PageNumberPagination):

    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 100


class DocumentLibraryView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]

    def get(self, request):

        base = EducationalDocument.objects.filter(
            project__owner=request.user
        )

        query = base.select_related("project")

        search = request.query_params.get(
            "search", ""
        ).strip()[:200]

        programme = request.query_params.get(
            "programme", ""
        )

        status = request.query_params.get(
            "status", ""
        )

        form = request.query_params.get(
            "form", ""
        )

        term = request.query_params.get(
            "term", ""
        )

        course = request.query_params.get(
            "course", ""
        )

        if search:

            query = query.filter(
                Q(title__icontains=search)
                | Q(project__title__icontains=search)
                | Q(
                    project__curriculum_snapshot__course__icontains=search
                )
                | Q(
                    project__curriculum_snapshot__module__icontains=search
                )
                | Q(
                    project__curriculum_snapshot__form__icontains=search
                )
            )

        if programme in ["academic", "professional"]:

            query = query.filter(
                project__curriculum_snapshot__programme=programme
            )

        if status in ["draft", "review", "approved"]:

            query = query.filter(status=status)

        if form:

            query = query.filter(
                project__curriculum_snapshot__form=form
            )

        if term:

            query = query.filter(
                project__curriculum_snapshot__term=term
            )

        if course:

            query = query.filter(
                project__curriculum_snapshot__course=course
            )

        latest = EducationalDocumentExport.objects.filter(
            document_id=OuterRef("pk")
        ).order_by("-created_at")

        query = query.annotate(
            version_count=Count(
                "versions", distinct=True
            ),
            export_count=Count(
                "pdf_exports", distinct=True
            ),
            latest_export_id=Subquery(
                latest.values("id")[:1]
            ),
            latest_page_count=Subquery(
                latest.values("page_count")[:1]
            ),
            latest_file_size=Subquery(
                latest.values("file_size")[:1]
            ),
            latest_export_revision=Subquery(
                latest.values("source_revision")[:1]
            ),
        )

        ordering = request.query_params.get(
            "ordering", "recent"
        )

        orders = {
            "recent": "-updated_at",
            "oldest": "updated_at",
            "title": "title",
        }

        query = query.order_by(
            orders.get(ordering, "-updated_at"),
            "id",
        )

        paginator = DocumentLibraryPagination()

        documents = paginator.paginate_queryset(
            query, request, view=self
        )

        results = []

        for document in documents:

            snapshot = (
                document.project.curriculum_snapshot
                or {}
            )

            results.append({
                "id": str(document.id),
                "project_id": str(document.project_id),
                "title": document.title,
                "programme": snapshot.get(
                    "programme", ""
                ),
                "form": snapshot.get("form", ""),
                "term": snapshot.get("term", ""),
                "course": snapshot.get("course", ""),
                "subject": snapshot.get("subject", ""),
                "module": snapshot.get("module", ""),
                "lesson": snapshot.get(
                    "title", document.project.title
                ),
                "status": document.status,
                "revision": document.revision,
                "version_count": document.version_count,
                "export_count": document.export_count,
                "section_count": len(
                    document.content.get("sections", [])
                ),
                "illustration_count": len(
                    document.illustrations
                ),
                "latest_export": {
                    "id": str(document.latest_export_id),
                    "page_count": document.latest_page_count,
                    "file_size": document.latest_file_size,
                    "source_revision": (
                        document.latest_export_revision
                    ),
                    "current": (
                        document.latest_export_revision
                        == document.revision
                    ),
                } if document.latest_export_id else None,
                "created_at": document.created_at,
                "updated_at": document.updated_at,
            })

        response = paginator.get_paginated_response(
            results
        )

        response.data["statistics"] = {
            "total": base.count(),
            "academic": base.filter(
                project__curriculum_snapshot__programme="academic"
            ).count(),
            "professional": base.filter(
                project__curriculum_snapshot__programme="professional"
            ).count(),
            "draft": base.filter(
                status="draft"
            ).count(),
            "review": base.filter(
                status="review"
            ).count(),
            "approved": base.filter(
                status="approved"
            ).count(),
            "pdf_exports": EducationalDocumentExport.objects.filter(
                document__project__owner=request.user
            ).count(),
        }

        return response
