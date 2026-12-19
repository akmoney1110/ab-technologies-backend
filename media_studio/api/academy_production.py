import json

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from media_studio.models import (
    AcademyProductionProject,
    MediaAsset,
    MediaProject,
)

from media_studio.permissions import (
    IsMediaStudioAdministrator,
)

from media_studio.services import academy_curriculum as curriculum


CHECKLIST = [
    "objectives",
    "script",
    "storyboard",
    "visuals",
    "video",
    "narration",
    "subtitles",
    "branding",
    "learning_materials",
    "presentation",
    "quality_review",
]


class ProductionView(APIView):

    permission_classes = [
        IsMediaStudioAdministrator
    ]


class CurriculumView(ProductionView):

    def get(self, request):

        return Response({
            "academic_levels":
                curriculum.academic_levels(),

            "professional_courses":
                curriculum.professional_courses(),
        })


class CurriculumChildrenView(ProductionView):

    def get(self, request, resource, parent_id):

        handlers = {
            "terms": curriculum.academic_terms,
            "academic-lessons":
                curriculum.academic_lessons,
            "modules":
                curriculum.professional_modules,
            "professional-lessons":
                curriculum.professional_lessons,
        }

        if resource not in handlers:
            raise ValidationError(
                "Unsupported curriculum resource."
            )

        return Response(
            handlers[resource](parent_id)
        )


class SceneSerializer(serializers.Serializer):

    id = serializers.UUIDField()

    title = serializers.CharField(
        max_length=200
    )

    visual = serializers.CharField(
        max_length=10000,
        allow_blank=True,
        default="",
    )

    narration = serializers.CharField(
        max_length=10000,
        allow_blank=True,
        default="",
    )

    duration = serializers.IntegerField(
        min_value=1,
        max_value=600,
        default=30,
    )

    asset_id = serializers.UUIDField(
        allow_null=True,
        required=False,
        default=None,
    )


class ProductionSerializer(
    serializers.ModelSerializer
):

    asset_ids = serializers.PrimaryKeyRelatedField(
        source="assets",
        many=True,
        queryset=MediaAsset.objects.none(),
        required=False,
    )

    video_project_ids = (
        serializers.PrimaryKeyRelatedField(
            source="video_projects",
            many=True,
            queryset=MediaProject.objects.none(),
            required=False,
        )
    )

    storyboard = SceneSerializer(
        many=True,
        required=False,
        max_length=100,
    )

    progress = serializers.SerializerMethodField()

    class Meta:

        model = AcademyProductionProject

        fields = [
            "id",
            "title",
            "curriculum_snapshot",
            "status",
            "objectives",
            "teaching_script",
            "narration_script",
            "notes",
            "storyboard",
            "checklist",
            "asset_ids",
            "video_project_ids",
            "progress",
            "revision",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "curriculum_snapshot",
            "revision",
            "created_at",
            "updated_at",
        ]

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        request = self.context.get("request")

        if request:

            self.fields[
                "asset_ids"
            ].child_relation.queryset = (
                MediaAsset.objects.filter(
                    owner=request.user
                )
            )

            self.fields[
                "video_project_ids"
            ].child_relation.queryset = (
                MediaProject.objects.filter(
                    owner=request.user
                )
            )

    def get_progress(self, obj):

        checklist = obj.checklist or {}

        return round(
            sum(
                checklist.get(key) is True
                for key in CHECKLIST
            ) / len(CHECKLIST) * 100
        )

    def validate_checklist(self, value):

        if not isinstance(value, dict):
            raise ValidationError(
                "Checklist must be an object."
            )

        for key, checked in value.items():

            if (
                key not in CHECKLIST
                or not isinstance(checked, bool)
            ):
                raise ValidationError(
                    "Invalid checklist entry."
                )

        return value

    def validate_storyboard(self, scenes):

        ids = set()

        owner = self.context["request"].user

        for scene in scenes:

            scene["id"] = str(scene["id"])

            if scene["id"] in ids:
                raise ValidationError(
                    "Duplicate scene identifier."
                )

            ids.add(scene["id"])

            if scene.get("asset_id"):

                asset_id = scene["asset_id"]

                if not MediaAsset.objects.filter(
                    pk=asset_id,
                    owner=owner,
                    asset_type__in=["video", "image"],
                ).exists():

                    raise ValidationError(
                        "Invalid scene asset."
                    )

                scene["asset_id"] = str(asset_id)

        if sum(s["duration"] for s in scenes) > 7200:

            raise ValidationError(
                "Storyboard exceeds two hours."
            )

        return scenes

    def validate(self, attrs):

        for field in [
            "objectives",
            "teaching_script",
            "narration_script",
            "notes",
        ]:

            if len(attrs.get(field, "")) > 200000:

                raise ValidationError({
                    field: "Content is too large."
                })

        if "storyboard" in attrs:

            if len(json.dumps(
                attrs["storyboard"]
            ).encode()) > 2_000_000:

                raise ValidationError(
                    "Storyboard is too large."
                )

        current = self.instance

        status = attrs.get(
            "status",
            current.status if current else "draft"
        )

        checklist = attrs.get(
            "checklist",
            current.checklist if current else {}
        )

        if status in ["approved", "ready"]:

            if not all(
                checklist.get(key) is True
                for key in CHECKLIST
            ):
                raise ValidationError(
                    "Complete the production checklist "
                    "before approving the lesson."
                )

        return attrs


class CreateProductionSerializer(
    serializers.Serializer
):

    programme = serializers.ChoiceField(
        choices=["academic", "professional"]
    )

    lesson_id = serializers.IntegerField(
        min_value=1
    )


class ProductionListView(ProductionView):

    def get(self, request):

        projects = (
            AcademyProductionProject.objects
            .filter(owner=request.user)
            .prefetch_related(
                "assets",
                "video_projects",
            )
        )

        search = request.query_params.get(
            "search", ""
        ).strip()[:200]

        if search:
            projects = projects.filter(
                title__icontains=search
            )

        try:
            page = max(
                1,
                int(request.query_params.get("page", 1))
            )
        except ValueError:
            raise ValidationError("Invalid page.")

        total = projects.count()

        start = (page - 1) * 50

        return Response({
            "count": total,
            "page": page,
            "results": ProductionSerializer(
                projects[start:start + 50],
                many=True,
                context={"request": request},
            ).data,
        })

    def post(self, request):

        serializer = CreateProductionSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        programme = serializer.validated_data[
            "programme"
        ]

        lesson, snapshot, objectives = (
            curriculum.lesson_snapshot(
                programme,
                serializer.validated_data["lesson_id"],
            )
        )

        relation = (
            "academic_lesson"
            if programme == "academic"
            else "professional_lesson"
        )

        project, created = (
            AcademyProductionProject.objects
            .get_or_create(
                owner=request.user,
                **{relation: lesson},
                defaults={
                    "title": lesson.title,
                    "curriculum_snapshot": snapshot,
                    "objectives": objectives,
                    "checklist": {
                        key: False
                        for key in CHECKLIST
                    },
                },
            )
        )

        return Response(
            ProductionSerializer(
                project,
                context={"request": request},
            ).data,
            status=201 if created else 200,
        )


class ProductionDetailView(ProductionView):

    def get(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject,
            pk=project_id,
            owner=request.user,
        )

        return Response(
            ProductionSerializer(
                project,
                context={"request": request},
            ).data
        )

    @transaction.atomic
    def patch(self, request, project_id):

        project = get_object_or_404(
            AcademyProductionProject.objects
            .select_for_update(),
            pk=project_id,
            owner=request.user,
        )

        data = request.data.copy()

        expected = data.pop(
            "expected_revision", None
        )

        if expected != project.revision:

            return Response({
                "detail":
                    "Project changed. Reload before saving.",
                "revision": project.revision,
            }, status=409)

        serializer = ProductionSerializer(
            project,
            data=data,
            partial=True,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        serializer.save(
            revision=project.revision + 1
        )

        return Response(serializer.data)
