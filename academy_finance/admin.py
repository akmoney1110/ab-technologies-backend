from django.contrib import admin

from .models import (
    ReferralPartner,
    ReferralAttribution,
    FinanceWallet,
    CommissionPolicy,
    RevenueAllocation,
    CommissionEarning,
    LedgerEntry,
    BankRecipient,
    WithdrawalRequest,
)


class FinanceAdmin(admin.ModelAdmin):

    list_per_page = 50

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [
            field.name
            for field in self.model._meta.concrete_fields
        ]



# FTA_REFERRAL_APPROVAL_V1
from django.contrib import messages
from .services.referrals import (
    approve_partner,
    suspend_partner,
)
from .services.ledger import FinanceError


@admin.action(
    permissions=["view"],
    description="Approve selected referral partners",
)
def approve_referral_partners(modeladmin, request, queryset):

    if not request.user.is_superuser:
        return

    for partner in queryset:

        try:
            approve_partner(
                partner_id=partner.pk,
                director=request.user
            )

            modeladmin.message_user(
                request,
                f"Approved: {partner.code}",
                messages.SUCCESS
            )

        except FinanceError as exc:

            modeladmin.message_user(
                request,
                f"{partner.code}: {exc}",
                messages.ERROR
            )


@admin.action(
    permissions=["view"],
    description="Suspend selected referral partners",
)
def suspend_referral_partners(modeladmin, request, queryset):

    if not request.user.is_superuser:
        return

    for partner in queryset:

        try:
            suspend_partner(
                partner_id=partner.pk,
                director=request.user
            )

            modeladmin.message_user(
                request,
                f"Suspended: {partner.code}",
                messages.SUCCESS
            )

        except FinanceError as exc:

            modeladmin.message_user(
                request,
                f"{partner.code}: {exc}",
                messages.ERROR
            )


@admin.register(ReferralPartner)
class ReferralPartnerAdmin(FinanceAdmin):

    # FTA_PARTNER_ADMIN_STATUS_V3

    actions = [
        approve_referral_partners,
        suspend_referral_partners,
    ]

    list_display = (
        "code",
        "user",
        "status",
        "created_at",
        "approved_at",
        "approved_by",
    )

    list_filter = ("status",)
    search_fields = ("code", "user__email")

    def has_change_permission(self, request, obj=None):
        return (
            request.user.is_active
            and request.user.is_staff
            and request.user.is_superuser
        )

    def get_readonly_fields(self, request, obj=None):
        return [
            field.name
            for field in self.model._meta.concrete_fields
            if field.name != "status"
        ]

    def get_form(self, request, obj=None, **kwargs):
        from django.core.exceptions import ValidationError

        form = super().get_form(request, obj, **kwargs)

        if "status" not in form.base_fields:
            return form

        class PartnerStatusForm(form):

            def clean_status(self):
                target = self.cleaned_data["status"]

                current = ReferralPartner.objects.get(
                    pk=self.instance.pk
                )

                if target == current.status:
                    return target

                allowed = {
                    "PENDING": {"ACTIVE"},
                    "ACTIVE": {"SUSPENDED"},
                }

                if target not in allowed.get(current.status, set()):
                    raise ValidationError(
                        "This status transition is not supported."
                    )

                if target == "ACTIVE":
                    if not current.user.is_active:
                        raise ValidationError(
                            "Partner account is inactive."
                        )

                    if not current.user.is_email_verified:
                        raise ValidationError(
                            "Partner email must be verified."
                        )

                return target

        return PartnerStatusForm

    def save_model(self, request, obj, form, change):
        from django.core.exceptions import PermissionDenied
        from django.db import transaction

        if not change or not self.has_change_permission(request):
            raise PermissionDenied

        with transaction.atomic():

            current = ReferralPartner.objects.select_for_update().get(
                pk=obj.pk
            )

            target = form.cleaned_data["status"]

            if current.status == target:
                obj.refresh_from_db()
                return

            if current.status == "PENDING" and target == "ACTIVE":

                approve_partner(
                    partner_id=current.pk,
                    director=request.user,
                )

            elif current.status == "ACTIVE" and target == "SUSPENDED":

                suspend_partner(
                    partner_id=current.pk,
                    director=request.user,
                )

            else:
                raise PermissionDenied(
                    "Unsupported partner status transition."
                )

            obj.refresh_from_db()


@admin.register(ReferralAttribution)
class ReferralAttributionAdmin(FinanceAdmin):

    list_display = (
        "partner", "student",
        "is_eligible", "attributed_at"
    )


@admin.register(FinanceWallet)
class FinanceWalletAdmin(FinanceAdmin):

    list_display = (
        "reference", "owner", "kind",
        "currency", "environment",
        "withdrawals_enabled", "is_active"
    )

    list_filter = (
        "kind", "currency",
        "environment", "is_active"
    )


@admin.register(CommissionPolicy)
class CommissionPolicyAdmin(FinanceAdmin):

    list_display = (
        "title", "division", "learning_mode",
        "version", "referral_percentage",
        "teacher_percentage", "is_active"
    )


@admin.register(RevenueAllocation)
class RevenueAllocationAdmin(FinanceAdmin):

    list_display = (
        "reference", "student", "currency",
        "gross_amount", "referral_amount",
        "teacher_amount", "academy_amount",
        "environment"
    )


@admin.register(CommissionEarning)
class CommissionEarningAdmin(FinanceAdmin):

    list_display = (
        "wallet", "amount", "status",
        "release_after", "created_at"
    )

    list_filter = ("status", "wallet__kind")


@admin.register(LedgerEntry)
class LedgerEntryAdmin(FinanceAdmin):

    list_display = (
        "reference", "wallet", "bucket",
        "amount", "created_at"
    )

    list_filter = ("bucket", "wallet__environment")

    search_fields = (
        "event_key", "source_reference"
    )


@admin.register(BankRecipient)
class BankRecipientAdmin(FinanceAdmin):

    list_display = (
        "wallet", "bank_name",
        "account_last_four",
        "is_verified", "is_active"
    )


@admin.register(WithdrawalRequest)
class WithdrawalRequestAdmin(FinanceAdmin):

    list_display = (
        "reference", "wallet", "amount",
        "status", "created_at"
    )

    list_filter = ("status", "wallet__environment")


# FTA_ALLOCATION_QUEUE_ADMIN_V1

from .models import PaymentAllocationJob


@admin.register(PaymentAllocationJob)
class PaymentAllocationJobAdmin(FinanceAdmin):

    list_display = (
        "id",
        "academic_payment",
        "professional_payment",
        "environment",
        "status",
        "attempts",
        "created_at",
        "completed_at",
    )

    list_filter = (
        "environment",
        "status",
        "created_at",
    )

    search_fields = (
        "academic_payment__provider_reference",
        "professional_payment__provider_reference",
    )

    ordering = ("-created_at",)

    def get_readonly_fields(self, request, obj=None):

        return tuple(
            field.name
            for field in self.model._meta.concrete_fields
        )


# FTA_FINANCIAL_EVIDENCE_ADMIN_V1

from academy_finance.models import PaymentFinancialEvidence


@admin.register(PaymentFinancialEvidence)
class PaymentFinancialEvidenceAdmin(FinanceAdmin):

    list_display = (
        "id",
        "provider",
        "environment",
        "currency",
        "gross_amount",
        "reported_fee",
        "processing_fee",
        "status",
        "captured_at",
    )

    list_filter = (
        "provider",
        "environment",
        "currency",
        "status",
    )

    search_fields = (
        "provider_reference",
    )

    def get_readonly_fields(self, request, obj=None):

        return tuple(
            field.name
            for field in self.model._meta.fields
        )

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False


# FTA_SETTLEMENT_ADMIN_V1

from .models import SettlementConfirmation


@admin.register(SettlementConfirmation)
class SettlementConfirmationAdmin(FinanceAdmin):

    list_display = (
        "id",
        "provider",
        "settlement_reference",
        "currency",
        "gross_amount",
        "effective_deduction",
        "net_amount",
        "confirmed_by",
        "confirmed_at",
    )

    list_filter = (
        "provider",
        "currency",
        "confirmed_at",
    )

    search_fields = (
        "settlement_reference",
        "financial_evidence__provider_reference",
    )

    def get_readonly_fields(self, request, obj=None):

        return [
            field.name
            for field in self.model._meta.fields
        ]

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False


# FTA_TERM_FINANCE_ADMIN_V1

from academy_finance.models import (
    AcademicPaymentTermSnapshot,
    AcademicTermEntitlement,
)


if admin.site.is_registered(AcademicPaymentTermSnapshot):
    admin.site.unregister(AcademicPaymentTermSnapshot)


@admin.register(AcademicPaymentTermSnapshot)
class AcademicPaymentTermSnapshotAdmin(FinanceAdmin):

    list_display = (
        "payment",
        "level",
        "student",
        "currency",
        "environment",
        "learning_mode",
        "verified_at",
        "captured_at",
    )

    list_filter = (
        "environment",
        "currency",
        "learning_mode",
        "level",
    )


if admin.site.is_registered(AcademicTermEntitlement):
    admin.site.unregister(AcademicTermEntitlement)


@admin.register(AcademicTermEntitlement)
class AcademicTermEntitlementAdmin(FinanceAdmin):

    list_display = (
        "allocation",
        "level",
        "term_number",
        "teacher",
        "percentage",
        "amount",
        "currency",
        "status",
        "environment",
        "created_at",
    )

    list_filter = (
        "environment",
        "currency",
        "level",
        "term_number",
        "status",
    )

    search_fields = (
        "teacher__first_name",
        "teacher__last_name",
        "teacher__email",
    )

