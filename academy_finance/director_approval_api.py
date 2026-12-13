from collections.abc import Mapping

from django.contrib.auth import get_user_model
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from rest_framework.response import Response
from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotFound,
)

from .director_records_api import (
    DirectorRecordsBase,
    identity,
)

from .withdrawal_api import verify_pin

from .models import (
    ReferralPartner,
    FinanceWallet,
)

from .services.ledger import (
    FinanceError,
    wallet_summary,
)

from .services.referrals import (
    approve_partner,
    suspend_partner,
)

from learning.recruitment_models import (
    TeacherApplication,
    RecruitmentEvent,
)

from learning.services.faculty_qualification import (
    qualification_summary,
    require_faculty_qualification,
)

from learning.services.faculty_assessment_assignment import (
    required_assessments,
    assign_required_assessments,
)

from learning.services.recruitment_notifications import (
    queue_recruitment_notification,
)

User = get_user_model()


# ==================================================
# DIRECTOR DECISION SECURITY
# ==================================================

def authorize_decision(request):

    data = request.data

    if not isinstance(data, Mapping):
        raise ValidationError("Invalid request body.")

    action = data.get("action")
    reason = data.get("reason")

    if not isinstance(action, str):
        raise ValidationError("Action is required.")

    if not isinstance(reason, str):
        raise ValidationError("Decision reason is required.")

    reason = reason.strip()

    if not 10 <= len(reason) <= 4000:
        raise ValidationError(
            "Provide a decision reason of 10–4000 characters."
        )

    if not verify_pin(request.user, data.get("pin")):
        raise PermissionDenied(
            "PIN invalid, locked or not configured."
        )

    return action.upper(), reason


def record_decision(actor, obj, message):

    LogEntry.objects.create(
        user_id=actor.pk,
        content_type=ContentType.objects.get_for_model(obj),
        object_id=str(obj.pk),
        object_repr=str(obj)[:200],
        action_flag=CHANGE,
        change_message=message,
    )


# ==================================================
# TEACHER RECRUITMENT
# ==================================================

def teacher_application_data(obj, detailed=False):

    result = {
        "id": obj.pk,
        "reference": str(obj.reference),
        "name": f"{obj.first_name} {obj.last_name}".strip(),
        "email": obj.email,
        "phone": obj.phone,
        "country": obj.country,
        "division": obj.division,
        "status": obj.status,
        "verified": bool(obj.verified_at),
        "verified_at": obj.verified_at,
        "created_at": obj.created_at,
        "interview_at": obj.interview_at,
        "teacher_id": obj.teacher_id,
        "teaching_preferences": obj.teaching_preferences,
    }

    if detailed:

        result.update({
            "expertise": obj.expertise,
            "qualifications": obj.qualifications,
            "experience": obj.experience,
            "decision": obj.decision,
            "qualification": qualification_summary(obj),
            "has_cv": bool(obj.cv),
            "history": [
                {
                    "id": event.pk,
                    "status": event.status,
                    "note": event.note,
                    "actor": identity(event.actor),
                    "created_at": event.created_at,
                }
                for event in RecruitmentEvent.objects.filter(
                    application=obj
                ).select_related("actor").order_by("-pk")
            ],
        })

    return result


class DirectorTeacherApplications(DirectorRecordsBase):

    def get(self, request):

        qs = TeacherApplication.objects.defer(
            "cv",
            "password_hash",
            "otp_hash",
        )

        status = request.query_params.get("status")
        search = request.query_params.get("search", "").strip()
        division = request.query_params.get("division")

        if status:
            qs = qs.filter(status=status.upper())

        if division:
            qs = qs.filter(division=division.upper())

        if search:
            qs = qs.filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )

        return self.paginate(
            request,
            qs.order_by("-created_at", "-pk"),
            teacher_application_data,
        )


class DirectorTeacherApplicationDetail(DirectorRecordsBase):

    def get(self, request, application_id):

        try:
            obj = TeacherApplication.objects.get(
                pk=application_id
            )
        except TeacherApplication.DoesNotExist:
            raise NotFound("Application not found.")

        return Response(
            teacher_application_data(obj, detailed=True)
        )


class DirectorTeacherCV(DirectorRecordsBase):

    def get(self, request, application_id):

        try:
            obj = TeacherApplication.objects.get(
                pk=application_id
            )
        except TeacherApplication.DoesNotExist:
            raise NotFound()

        if not obj.cv:
            raise NotFound("CV unavailable.")

        response = HttpResponse(
            bytes(obj.cv),
            content_type="application/octet-stream",
        )

        response["Content-Disposition"] = (
            f'attachment; filename="teacher-{obj.pk}-cv.pdf"'
        )

        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "no-store"

        return response


@transaction.atomic
def decide_teacher_application(
    *,
    application_id,
    director,
    action,
    reason,
    interview_at=None,
):

    obj = TeacherApplication.objects.select_for_update().get(
        pk=application_id
    )

    previous = obj.status

    if previous in ("APPROVED", "REJECTED"):
        raise ValidationError(
            "A final decision has already been recorded."
        )

    if not obj.verified_at:
        raise ValidationError(
            "Applicant email must be verified."
        )

    if action == "SHORTLIST":

        if previous != "PENDING":
            raise ValidationError(
                "Only pending applications can be shortlisted."
            )

        required_assessments(obj)
        obj.status = "SHORTLISTED"

    elif action == "INTERVIEW":

        if previous not in ("QUALIFIED", "INTERVIEW"):
            raise ValidationError(
                "Applicant must first qualify."
            )

        require_faculty_qualification(obj)

        if (
            not isinstance(interview_at, str)
            or len(interview_at) > 64
        ):
            raise ValidationError(
                "Provide an interview date and time."
            )

        try:
            dt = parse_datetime(interview_at)
        except ValueError:
            dt = None

        if not dt or timezone.is_naive(dt):
            raise ValidationError(
                "Use a valid timezone-aware interview date."
            )

        if dt <= timezone.now():
            raise ValidationError(
                "Interview must be scheduled in the future."
            )

        obj.interview_at = dt
        obj.status = "INTERVIEW"

    elif action == "APPROVE":

        if previous not in ("QUALIFIED", "INTERVIEW"):
            raise ValidationError(
                "Only qualified applicants can be approved."
            )

        require_faculty_qualification(obj)

        if obj.teacher_id:
            raise ValidationError(
                "A teacher account is already linked."
            )

        if not obj.password_hash:
            raise ValidationError(
                "Applicant credentials are unavailable."
            )

        if User.objects.filter(
            email__iexact=obj.email
        ).exists():
            raise ValidationError(
                "Existing account conflict."
            )

        teacher = User.objects.create(
            email=obj.email,
            first_name=obj.first_name,
            last_name=obj.last_name,
            phone=obj.phone,
            role="TEACHER",
            password=obj.password_hash,
            is_active=True,
            is_email_verified=True,
            email_verified_at=obj.verified_at,
        )

        obj.teacher = teacher
        obj.status = "APPROVED"

    elif action == "REJECT":

        if previous not in (
            "PENDING",
            "SHORTLISTED",
            "QUALIFIED",
            "NOT_QUALIFIED",
            "INTERVIEW",
        ):
            raise ValidationError(
                "Application cannot be rejected in its current state."
            )

        if obj.faculty_assessment_assignments.filter(
            status__in=["ASSIGNED", "IN_PROGRESS"]
        ).exists():
            raise ValidationError(
                "Resolve active examination assignments first."
            )

        obj.status = "REJECTED"

    else:
        raise ValidationError("Unsupported recruitment action.")

    obj.decision = reason
    obj.save()

    if action == "SHORTLIST":

        assign_required_assessments(
            application_id=obj.pk,
            administrator=director,
            days=7,
        )

        obj.refresh_from_db()

    event = RecruitmentEvent.objects.create(
        application=obj,
        actor=director,
        status=obj.status,
        note=reason,
    )

    record_decision(
        director,
        obj,
        f"{previous} → {obj.status}: {reason}",
    )

    queue_recruitment_notification(
        obj,
        event_key=f"director-event:{event.pk}",
    )

    return obj


class DirectorTeacherDecision(DirectorRecordsBase):

    def post(self, request, application_id):

        action, reason = authorize_decision(request)

        try:

            obj = decide_teacher_application(
                application_id=application_id,
                director=request.user,
                action=action,
                reason=reason,
                interview_at=request.data.get("interview_at"),
            )

        except TeacherApplication.DoesNotExist:
            raise NotFound()

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        except IntegrityError:
            raise ValidationError(
                "Account or application conflict. Decision not saved."
            )

        return Response(
            teacher_application_data(obj, detailed=True)
        )


# ==================================================
# REFERRAL PARTNER ADMINISTRATION
# ==================================================

def partner_data(obj, detailed=False):

    result = {
        "id": obj.pk,
        "user": identity(obj.user),
        "code": obj.code,
        "status": obj.status,
        "email_verified": obj.user.is_email_verified,
        "account_active": obj.user.is_active,
        "created_at": obj.created_at,
        "approved_at": obj.approved_at,
        "approved_by": identity(obj.approved_by),
        "total_referrals": obj.referrals.count(),
        "eligible_referrals": obj.referrals.filter(
            is_eligible=True
        ).count(),
    }

    if detailed:

        wallets = FinanceWallet.objects.filter(
            owner=obj.user,
            kind="REFERRAL",
        ).order_by("environment", "currency")

        result["wallets"] = [
            {
                **wallet_summary(wallet),
                "id": wallet.pk,
                "currency": wallet.currency,
                "environment": wallet.environment,
                "withdrawals_enabled": wallet.withdrawals_enabled,
            }
            for wallet in wallets
        ]

    return result


class DirectorPartners(DirectorRecordsBase):

    def get(self, request):

        qs = ReferralPartner.objects.select_related(
            "user", "approved_by"
        )

        status = request.query_params.get("status")
        search = request.query_params.get("search", "").strip()

        if status:
            qs = qs.filter(status=status.upper())

        if search:
            qs = qs.filter(
                Q(code__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
            )

        return self.paginate(
            request,
            qs.order_by("-created_at", "-pk"),
            partner_data,
        )


class DirectorPartnerDetail(DirectorRecordsBase):

    def get(self, request, partner_id):

        try:
            obj = ReferralPartner.objects.select_related(
                "user", "approved_by"
            ).get(pk=partner_id)

        except ReferralPartner.DoesNotExist:
            raise NotFound()

        return Response(
            partner_data(obj, detailed=True)
        )


class DirectorPartnerStudents(DirectorRecordsBase):

    def get(self, request, partner_id):

        try:
            obj = ReferralPartner.objects.get(pk=partner_id)
        except ReferralPartner.DoesNotExist:
            raise NotFound()

        qs = obj.referrals.select_related("student")

        return self.paginate(
            request,
            qs.order_by("-pk"),
            lambda row: {
                "id": row.pk,
                "student": identity(row.student),
                "eligible": row.is_eligible,
                "attributed_at": row.attributed_at,
            },
        )


@transaction.atomic
def decide_partner(*, partner_id, director, action, reason):

    obj = ReferralPartner.objects.select_for_update().get(
        pk=partner_id
    )

    previous = obj.status

    if action == "APPROVE":

        if previous != "PENDING":
            raise ValidationError(
                "Only pending partners can be approved."
            )

        obj = approve_partner(
            partner_id=obj.pk,
            director=director,
        )

    elif action == "SUSPEND":

        if previous != "ACTIVE":
            raise ValidationError(
                "Only active partners can be suspended."
            )

        obj = suspend_partner(
            partner_id=obj.pk,
            director=director,
        )

    else:
        raise ValidationError(
            "Unsupported partnership action."
        )

    record_decision(
        director,
        obj,
        f"{previous} → {obj.status}: {reason}",
    )

    return obj


class DirectorPartnerDecision(DirectorRecordsBase):

    def post(self, request, partner_id):

        action, reason = authorize_decision(request)

        try:

            obj = decide_partner(
                partner_id=partner_id,
                director=request.user,
                action=action,
                reason=reason,
            )

        except ReferralPartner.DoesNotExist:
            raise NotFound()

        except FinanceError as exc:
            raise ValidationError(str(exc))

        return Response(
            partner_data(obj, detailed=True)
        )


# ==================================================
# ADMINISTRATIVE DECISION HISTORY
# ==================================================

class DirectorDecisionHistory(DirectorRecordsBase):

    def get(self, request):

        types = ContentType.objects.get_for_models(
            TeacherApplication,
            ReferralPartner,
        )

        qs = LogEntry.objects.filter(
            content_type_id__in=[
                item.pk for item in types.values()
            ]
        ).select_related("user", "content_type")

        return self.paginate(
            request,
            qs.order_by("-action_time", "-pk"),
            lambda row: {
                "id": row.pk,
                "administrator": identity(row.user),
                "category": row.content_type.model,
                "object_id": row.object_id,
                "description": row.object_repr,
                "decision": row.get_change_message(),
                "created_at": row.action_time,
            },
        )
