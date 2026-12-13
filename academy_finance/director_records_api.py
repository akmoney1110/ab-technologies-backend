from django.db.models import Q
from django.core.paginator import Paginator

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError

from learning.models import (
    AcademyPaymentTransaction,
    ProfessionalPaymentTransaction,
)

from academy_finance.models import (
    RevenueAllocation,
    CommissionEarning,
    AcademicTermEntitlement,
    LedgerEntry,
)


def identity(user):
    if not user:
        return None

    return {
        "id": user.pk,
        "name": (
            f"{user.first_name} {user.last_name}".strip()
            or user.email
        ),
        "email": user.email,
    }


from .director_overview_api import DirectorOverview


class DirectorRecordsBase(APIView):

    # FTA_DIRECTOR_RECORDS_AUTH_V1
    authentication_classes = DirectorOverview.authentication_classes
    throttle_classes = DirectorOverview.throttle_classes


    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)

        user = request.user

        if not (
            user.is_active
            and user.is_superuser
            and user.role == "SUPER_ADMIN"
        ):
            raise PermissionDenied(
                "Director authorization required."
            )

    def finalize_response(
        self, request, response, *args, **kwargs
    ):
        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "no-store"

        return response

    def filtered(self, request, qs):

        currency = request.query_params.get(
            "currency", "ALL"
        ).upper()

        environment = request.query_params.get(
            "environment", "LIVE"
        ).upper()

        if currency not in ("ALL", "NGN", "USD"):
            raise ValidationError("Invalid currency.")

        if environment not in (
            "ALL", "LIVE", "TEST", "LEGACY"
        ):
            raise ValidationError("Invalid environment.")

        if currency != "ALL":
            qs = qs.filter(currency=currency)

        if environment != "ALL":
            qs = qs.filter(environment=environment)

        return qs

    def paginate(self, request, qs, serializer):

        try:
            size = min(
                100,
                max(
                    1,
                    int(request.query_params.get(
                        "page_size", 25
                    ))
                )
            )

            number = int(
                request.query_params.get("page", 1)
            )

        except (ValueError, TypeError):
            raise ValidationError(
                "Invalid pagination parameters."
            )

        paginator = Paginator(qs, size)
        page = paginator.get_page(number)

        return Response({
            "count": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,
            "results": [
                serializer(item)
                for item in page.object_list
            ],
        })


class DirectorPayments(DirectorRecordsBase):

    def get(self, request):

        programme = request.query_params.get(
            "programme", "ACADEMIC"
        ).upper()

        search = request.query_params.get(
            "search", ""
        ).strip()

        status = request.query_params.get(
            "status", ""
        ).upper()

        if programme == "ACADEMIC":

            qs = AcademyPaymentTransaction.objects.select_related(
                "invoice__application__applicant",
                "invoice__application__level",
                "invoice__quote",
            )

        elif programme == "PROFESSIONAL":

            qs = ProfessionalPaymentTransaction.objects.select_related(
                "invoice__application__applicant",
                "invoice__application__policy__course",
                "invoice__quote",
            )

        else:
            raise ValidationError(
                "Invalid programme."
            )

        qs = self.filtered(request, qs)

        if status:
            qs = qs.filter(status=status)

        if search:
            qs = qs.filter(
                Q(invoice__application__applicant__email__icontains=search)
                | Q(invoice__application__applicant__first_name__icontains=search)
                | Q(invoice__application__applicant__last_name__icontains=search)
                | Q(provider_reference__icontains=search)
                | Q(checkout_reference__icontains=search)
            )

        def serialize(payment):

            invoice = payment.invoice
            application = invoice.application

            academic = programme == "ACADEMIC"

            allocation_filter = (
                {"academic_payment_id": payment.pk}
                if academic else
                {"professional_payment_id": payment.pk}
            )

            allocation = RevenueAllocation.objects.filter(
                **allocation_filter
            ).first()

            return {
                "id": payment.pk,
                "reference": str(payment.reference),
                "programme": programme,
                "student": identity(application.applicant),
                "programme_name": (
                    application.level.name
                    if academic
                    else application.policy.course.title
                ),
                "learning_mode": (
                    application.learning_mode
                    if academic else None
                ),
                "application_status": application.status,
                "invoice_reference": str(invoice.reference),
                "invoice_amount": str(invoice.amount),
                "invoice_status": invoice.status,
                "tuition_amount": str(invoice.quote.amount),
                "payment_plan": (
                    invoice.plan if academic else None
                ),
                "installment": (
                    invoice.installment if academic else None
                ),
                "amount": str(payment.amount),
                "currency": payment.currency,
                "provider": payment.provider,
                "provider_reference": payment.provider_reference,
                "environment": payment.environment,
                "status": payment.status,
                "created_at": payment.created_at,
                "verified_at": payment.verified_at,
                "allocation": {
                    "reference": str(allocation.reference),
                    "gross": str(allocation.gross_amount),
                    "processing_fee": str(allocation.processing_fee),
                    "distributable": str(allocation.distributable_amount),
                    "teacher": str(allocation.teacher_amount),
                    "referral": str(allocation.referral_amount),
                    "academy": str(allocation.academy_amount),
                } if allocation else None,
            }

        return self.paginate(
            request,
            qs.order_by("-created_at", "-pk"),
            serialize,
        )


class DirectorEarnings(DirectorRecordsBase):

    def get(self, request):

        kind = request.query_params.get(
            "kind", "TEACHER"
        ).upper()

        if kind not in (
            "TEACHER", "REFERRAL", "ACADEMY"
        ):
            raise ValidationError(
                "Invalid earnings category."
            )

        qs = CommissionEarning.objects.filter(
            wallet__kind=kind
        ).select_related(
            "wallet__owner",
            "allocation__student",
        )

        currency = request.query_params.get(
            "currency", "ALL"
        ).upper()

        environment = request.query_params.get(
            "environment", "LIVE"
        ).upper()

        if currency not in ("ALL", "NGN", "USD"):
            raise ValidationError("Invalid currency.")

        if environment not in ("ALL", "LIVE", "TEST"):
            raise ValidationError("Invalid environment.")

        if currency != "ALL":
            qs = qs.filter(wallet__currency=currency)

        if environment != "ALL":
            qs = qs.filter(wallet__environment=environment)

        search = request.query_params.get(
            "search", ""
        ).strip()

        status = request.query_params.get("status", "")

        if status:
            qs = qs.filter(status=status.upper())

        if search:
            qs = qs.filter(
                Q(wallet__owner__email__icontains=search)
                | Q(wallet__owner__first_name__icontains=search)
                | Q(wallet__owner__last_name__icontains=search)
                | Q(allocation__student__email__icontains=search)
            )

        def serialize(item):

            return {
                "reference": str(item.reference),
                "beneficiary": identity(item.wallet.owner),
                "student": identity(item.allocation.student),
                "allocation_reference": str(
                    item.allocation.reference
                ),
                "description": item.description,
                "amount": str(item.amount),
                "currency": item.wallet.currency,
                "environment": item.wallet.environment,
                "status": item.status,
                "created_at": item.created_at,
                "released_at": item.released_at,
                "release_after": item.release_after,
            }

        return self.paginate(
            request,
            qs.order_by("-created_at", "-pk"),
            serialize,
        )


class DirectorTermEntitlements(DirectorRecordsBase):

    def get(self, request):

        qs = AcademicTermEntitlement.objects.select_related(
            "teacher",
            "level",
            "appointment",
            "allocation__student",
        )

        qs = self.filtered(request, qs)

        teacher = request.query_params.get("teacher")
        status = request.query_params.get("status")

        if teacher:
            if not teacher.isdigit():
                raise ValidationError("Invalid teacher.")
            qs = qs.filter(teacher_id=teacher)

        if status:
            qs = qs.filter(status=status.upper())

        def serialize(item):

            return {
                "id": item.pk,
                "teacher": identity(item.teacher),
                "student": identity(item.allocation.student),
                "form": item.level.name,
                "term": item.term_number,
                "appointment_id": item.appointment_id,
                "appointment_active": (
                    item.appointment.is_active
                    if item.appointment_id else None
                ),
                "amount": str(item.amount),
                "currency": item.currency,
                "environment": item.environment,
                "status": item.status,
                "fulfilled_at": item.fulfilled_at,
                "released_at": item.released_at,
                "created_at": item.created_at,
            }

        return self.paginate(
            request,
            qs.order_by("-created_at", "-pk"),
            serialize,
        )


class DirectorLedger(DirectorRecordsBase):

    def get(self, request):

        qs = LedgerEntry.objects.select_related(
            "wallet__owner"
        )

        currency = request.query_params.get(
            "currency", "ALL"
        ).upper()

        environment = request.query_params.get(
            "environment", "LIVE"
        ).upper()

        if currency not in ("ALL", "NGN", "USD"):
            raise ValidationError("Invalid currency.")

        if environment not in ("ALL", "LIVE", "TEST"):
            raise ValidationError("Invalid environment.")

        if currency != "ALL":
            qs = qs.filter(wallet__currency=currency)

        if environment != "ALL":
            qs = qs.filter(wallet__environment=environment)

        kind = request.query_params.get("kind")

        if kind:
            qs = qs.filter(wallet__kind=kind.upper())

        bucket = request.query_params.get("bucket")

        if bucket:
            qs = qs.filter(bucket=bucket.upper())

        def serialize(item):

            return {
                "reference": str(item.reference),
                "owner": identity(item.wallet.owner),
                "wallet_kind": item.wallet.kind,
                "currency": item.wallet.currency,
                "environment": item.wallet.environment,
                "bucket": item.bucket,
                "amount": str(item.amount),
                "description": item.description,
                "source_reference": item.source_reference,
                "created_at": item.created_at,
            }

        return self.paginate(
            request,
            qs.order_by("-created_at", "-pk"),
            serialize,
        )
