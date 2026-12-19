import json

from django.db.models import F
from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from media_studio.models import MediaProject
from media_studio.permissions import IsMediaStudioAdministrator


class ProjectSerializer(serializers.ModelSerializer):

    class Meta:
        model = MediaProject

        fields = [
            "id",
            "title",
            "description",
            "width",
            "height",
            "frame_rate",
            "background_color",
            "editor_state",
            "revision",
            "academy_mode",
            "academy_form",
            "academy_term",
            "academy_lesson",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "revision",
            "created_at",
            "updated_at",
        ]

    def validate_editor_state(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError(
                "Editor state must be an object."
            )

        if len(json.dumps(value).encode()) > 2_000_000:
            raise serializers.ValidationError(
                "Project configuration is too large."
            )

        return value

    def validate_width(self, value):
        if value < 240 or value > 4096 or value % 2:
            raise serializers.ValidationError(
                "Invalid project width."
            )
        return value

    def validate_height(self, value):
        if value < 240 or value > 4096 or value % 2:
            raise serializers.ValidationError(
                "Invalid project height."
            )
        return value

    def validate_frame_rate(self, value):
        if value not in (24, 25, 30, 50, 60):
            raise serializers.ValidationError(
                "Unsupported frame rate."
            )
        return value


class ProjectListView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get(self, request):
        projects = MediaProject.objects.filter(
            owner=request.user
        ).order_by("-updated_at")[:100]

        return Response(
            ProjectSerializer(projects, many=True).data
        )

    def post(self, request):
        serializer = ProjectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        project = serializer.save(owner=request.user)

        return Response(
            ProjectSerializer(project).data,
            status=201,
        )


class ProjectDetailView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def get_object(self, request, project_id):
        return get_object_or_404(
            MediaProject,
            id=project_id,
            owner=request.user,
        )

    def get(self, request, project_id):
        project = self.get_object(request, project_id)
        return Response(ProjectSerializer(project).data)

    def patch(self, request, project_id):
        project = self.get_object(request, project_id)

        serializer = ProjectSerializer(
            project,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        MediaProject.objects.filter(
            pk=project.pk
        ).update(revision=F("revision") + 1)

        project.refresh_from_db()

        return Response(ProjectSerializer(project).data)


class ProjectDuplicateView(APIView):
    permission_classes = [IsMediaStudioAdministrator]

    def post(self, request, project_id):
        source = get_object_or_404(
            MediaProject,
            id=project_id,
            owner=request.user,
        )

        duplicate = MediaProject.objects.create(
            owner=request.user,
            title=(source.title + " - Copy")[:255],
            description=source.description,
            width=source.width,
            height=source.height,
            frame_rate=source.frame_rate,
            background_color=source.background_color,
            editor_state=source.editor_state,
            brand_template=source.brand_template,
            academy_mode=source.academy_mode,
            academy_form=source.academy_form,
            academy_term=source.academy_term,
            academy_lesson=source.academy_lesson,
        )

        return Response(
            ProjectSerializer(duplicate).data,
            status=201,
        )
