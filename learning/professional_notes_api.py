from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from learning.models import Lesson
from learning.professional_note_models import (
    ProfessionalStudentNote,
)
from learning.professional_preview_api import enrollment
from learning.services.professional_progression import (
    require_unlocked_lesson,
)


class NoteSerializer(serializers.ModelSerializer):
    content = serializers.CharField(max_length=50000)

    class Meta:
        model = ProfessionalStudentNote
        fields = [
            "id",
            "title",
            "content",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]


def access(request, lesson_id):
    e = enrollment(request.user)

    lesson = get_object_or_404(
        Lesson,
        pk=lesson_id,
        module__course=e.course,
    )

    require_unlocked_lesson(
        e,
        lesson_id,
        preview=True,
    )

    return e, lesson


class Notes(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        notes = ProfessionalStudentNote.objects.filter(
            enrollment=e,
            lesson=lesson,
        )

        return Response(NoteSerializer(notes, many=True).data)

    def post(self, request, lesson_id):
        e, lesson = access(request, lesson_id)

        serializer = NoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(enrollment=e, lesson=lesson)

        return Response(serializer.data, status=201)


class NoteDetail(APIView):
    permission_classes = [IsAuthenticated]

    def get_note(self, request, lesson_id, note_id):
        e, lesson = access(request, lesson_id)

        return get_object_or_404(
            ProfessionalStudentNote,
            pk=note_id,
            enrollment=e,
            lesson=lesson,
        )

    def patch(self, request, lesson_id, note_id):
        note = self.get_note(request, lesson_id, note_id)

        serializer = NoteSerializer(
            note,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)

    def delete(self, request, lesson_id, note_id):
        note = self.get_note(request, lesson_id, note_id)
        note.delete()

        return Response(status=204)
