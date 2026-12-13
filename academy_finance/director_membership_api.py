from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.shortcuts import get_object_or_404

from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .director_records_api import (
    DirectorRecordsBase,
    identity,
)

from .director_approval_api import (
    authorize_decision,
    record_decision,
)

User = get_user_model()

Membership = next(
    model for model in apps.get_models()
    if model.__name__ == "SchoolMembership"
)

Organization = apps.get_model(
    "organizations", "Organization"
)


def membership_record(obj):
    return {
        "id": obj.pk,
        "teacher": identity(obj.user),
        "organization_id": obj.organization_id,
        "organization": str(obj.organization),
        "role": obj.role,
        "is_active": obj.is_active,
        "joined_at": obj.joined_at,
    }


class DirectorMembershipOptions(DirectorRecordsBase):

    def get(self, request):

        teachers = User.objects.filter(
            role="TEACHER",
            is_active=True,
        ).order_by(
            "first_name", "last_name"
        )

        organizations = Organization.objects.order_by("pk")

        return Response({
            "teachers": [
                identity(teacher)
                for teacher in teachers
            ],
            "organizations": [
                {
                    "id": organization.pk,
                    "name": str(organization),
                }
                for organization in organizations
            ],
        })


class DirectorTeacherMemberships(DirectorRecordsBase):

    def get(self, request):

        qs = Membership.objects.filter(
            role="TEACHER",
        ).select_related(
            "user", "organization"
        )

        teacher_id = request.query_params.get(
            "teacher_id"
        )

        organization_id = request.query_params.get(
            "organization_id"
        )

        status = request.query_params.get(
            "status", "ALL"
        )

        if teacher_id:
            qs = qs.filter(user_id=teacher_id)

        if organization_id:
            qs = qs.filter(
                organization_id=organization_id
            )

        if status == "ACTIVE":
            qs = qs.filter(is_active=True)

        elif status == "INACTIVE":
            qs = qs.filter(is_active=False)

        return self.paginate(
            request,
            qs.order_by("-joined_at", "-pk"),
            membership_record,
        )

    def post(self, request):

        action, reason = authorize_decision(request)

        if action != "GRANT":
            raise ValidationError(
                "Unsupported membership action."
            )

        try:

            with transaction.atomic():

                teacher = get_object_or_404(
                    User.objects.select_for_update(),
                    pk=request.data.get("teacher_id"),
                    role="TEACHER",
                    is_active=True,
                )

                if not teacher.is_email_verified:
                    raise ValidationError(
                        "Teacher email verification is required."
                    )

                organization = get_object_or_404(
                    Organization,
                    pk=request.data.get(
                        "organization_id"
                    ),
                )

                from learning.recruitment_models import (
                    TeacherApplication,
                )

                application = (
                    TeacherApplication.objects.filter(
                        teacher=teacher
                    ).first()
                )

                if (
                    application
                    and application.status != "APPROVED"
                ):
                    raise ValidationError(
                        "Final faculty approval is required."
                    )

                membership, created = (
                    Membership.objects.get_or_create(
                        user=teacher,
                        organization=organization,
                        defaults={
                            "role": "TEACHER",
                            "is_active": True,
                        },
                    )
                )

                if membership.role != "TEACHER":
                    raise ValidationError(
                        "This account already has a different "
                        "institutional role. Automatic role "
                        "conversion is not permitted."
                    )

                if not created and membership.is_active:
                    return Response({
                        "membership": membership_record(
                            membership
                        ),
                        "changed": False,
                        "message": (
                            "Teacher already has active membership."
                        ),
                    })

                if not membership.is_active:
                    membership.is_active = True

                    membership.save(
                        update_fields=["is_active"]
                    )

                record_decision(
                    request.user,
                    membership,
                    f"Institutional faculty membership "
                    f"granted. Reason: {reason}",
                )

        except (TypeError, ValueError):
            raise ValidationError(
                "Invalid teacher or institution."
            )

        except IntegrityError:
            raise ValidationError(
                "Membership conflict. No changes saved."
            )

        return Response({
            "membership": membership_record(membership),
            "changed": True,
            "message": "Faculty membership granted.",
        }, status=201 if created else 200)
