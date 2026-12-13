import uuid
from django.conf import settings
from django.db import models
class InstitutionalAnnouncement(models.Model):
    title = models.CharField(max_length=200)
    message = models.TextField()
    audience = models.CharField(max_length=30)
    target_id = models.PositiveIntegerField(null=True, blank=True)
    targeting = models.JSONField(default=dict, blank=True)
    display_locations = models.JSONField(default=list, blank=True)
    priority = models.CharField(max_length=12, default='NORMAL')
    pinned = models.BooleanField(default=False)
    status = models.CharField(max_length=12, default='DRAFT')
    publish_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
class InstitutionalAnnouncementRead(models.Model):
    announcement = models.ForeignKey(InstitutionalAnnouncement, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['announcement','user'], name='fta_unique_institutional_read')]

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q, F
from django.core.validators import MinValueValidator


class Currency(models.TextChoices):
    NGN = "NGN", "Nigerian Naira"
    USD = "USD", "US Dollar"


class ReferralPartner(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending approval"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        CLOSED = "CLOSED", "Closed"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="academy_referral_partner"
    )

    code = models.CharField(
        max_length=32,
        unique=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+"
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.code


class ReferralAttribution(models.Model):

    partner = models.ForeignKey(
        ReferralPartner,
        on_delete=models.PROTECT,
        related_name="referrals"
    )

    student = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="academy_referral_attribution"
    )

    referral_code = models.CharField(max_length=32)

    attributed_at = models.DateTimeField(
        auto_now_add=True
    )

    is_eligible = models.BooleanField(default=True)

    exclusion_reason = models.TextField(blank=True)

    def __str__(self):
        return f"{self.partner.code} - {self.student_id}"


class FinanceWallet(models.Model):

    class Kind(models.TextChoices):
        REFERRAL = "REFERRAL", "Referral earnings"
        TEACHER = "TEACHER", "Teacher earnings"
        ACADEMY = "ACADEMY", "Academy revenue"

    class Environment(models.TextChoices):
        TEST = "TEST", "Test"
        LIVE = "LIVE", "Live"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="academy_finance_wallets"
    )

    kind = models.CharField(
        max_length=20,
        choices=Kind.choices
    )

    currency = models.CharField(
        max_length=3,
        choices=Currency.choices
    )

    environment = models.CharField(
        max_length=4,
        choices=Environment.choices,
        default=Environment.TEST
    )

    is_active = models.BooleanField(default=True)

    withdrawals_enabled = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "owner",
                    "kind",
                    "currency",
                    "environment"
                ],
                condition=Q(owner__isnull=False),
                name="fta_unique_personal_wallet"
            ),
            models.UniqueConstraint(
                fields=[
                    "kind",
                    "currency",
                    "environment"
                ],
                condition=Q(owner__isnull=True),
                name="fta_unique_institution_wallet"
            ),
            models.CheckConstraint(
                condition=(
                    Q(kind="ACADEMY", owner__isnull=True)
                    |
                    Q(
                        kind__in=["REFERRAL", "TEACHER"],
                        owner__isnull=False
                    )
                ),
                name="fta_valid_wallet_owner"
            )
        ]

    def __str__(self):
        return (
            f"{self.kind} | {self.currency} | "
            f"{self.environment} | {self.owner_id or 'Academy'}"
        )


class CommissionPolicy(models.Model):

    class Division(models.TextChoices):
        ACADEMIC = "ACADEMIC", "Forms"
        PROFESSIONAL = "PROFESSIONAL", "Professional"

    class Mode(models.TextChoices):
        SELF_PACED = "SELF_PACED", "Self-Paced"
        LIVE_TEACHER = "LIVE_TEACHER", "Live Teacher"

    title = models.CharField(max_length=150)

    division = models.CharField(
        max_length=20,
        choices=Division.choices
    )

    learning_mode = models.CharField(
        max_length=20,
        choices=Mode.choices
    )

    version = models.PositiveIntegerField(default=1)

    referral_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00")
    )

    teacher_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00")
    )

    referral_hold_days = models.PositiveIntegerField(
        default=14
    )

    teacher_requires_approval = models.BooleanField(
        default=True
    )

    is_active = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "division",
                    "learning_mode",
                    "version"
                ],
                name="fta_unique_commission_version"
            ),
            models.UniqueConstraint(
                fields=["division", "learning_mode"],
                condition=Q(is_active=True),
                name="fta_one_active_commission_policy"
            ),
            models.CheckConstraint(
                condition=(
                    Q(referral_percentage__gte=0)
                    & Q(teacher_percentage__gte=0)
                    & Q(
                        referral_percentage__lte=
                        Decimal("100.00") - F(
                            "teacher_percentage"
                        )
                    )
                ),
                name="fta_valid_commission_percentages"
            )
        ]

    @property
    def academy_percentage(self):
        return (
            Decimal("100.00")
            - self.referral_percentage
            - self.teacher_percentage
        )

    def __str__(self):
        return f"{self.title} v{self.version}"


class RevenueAllocation(models.Model):

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    academic_payment = models.OneToOneField(
        "learning.AcademyPaymentTransaction",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="finance_allocation"
    )

    professional_payment = models.OneToOneField(
        "learning.ProfessionalPaymentTransaction",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="finance_allocation"
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+"
    )

    policy = models.ForeignKey(
        CommissionPolicy,
        on_delete=models.PROTECT
    )

    currency = models.CharField(
        max_length=3,
        choices=Currency.choices
    )

    environment = models.CharField(
        max_length=4,
        choices=FinanceWallet.Environment.choices
    )

    provider = models.CharField(max_length=30)

    provider_reference = models.CharField(max_length=255)

    gross_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    processing_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    distributable_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    referral_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    teacher_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    academy_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    policy_snapshot = models.JSONField(default=dict)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        academic_payment__isnull=False,
                        professional_payment__isnull=True
                    )
                    |
                    Q(
                        academic_payment__isnull=True,
                        professional_payment__isnull=False
                    )
                ),
                name="fta_allocation_one_payment"
            ),
            models.UniqueConstraint(
                fields=[
                    "provider",
                    "environment",
                    "provider_reference"
                ],
                name="fta_unique_provider_allocation"
            ),
            models.CheckConstraint(
                condition=(
                    Q(gross_amount__gt=0)
                    & Q(processing_fee__gte=0)
                    & Q(distributable_amount__gte=0)
                    & Q(referral_amount__gte=0)
                    & Q(teacher_amount__gte=0)
                    & Q(academy_amount__gte=0)
                ),
                name="fta_positive_allocation_amounts"
            ),
            models.CheckConstraint(
                condition=Q(
                    gross_amount=F("processing_fee")
                    + F("distributable_amount")
                ),
                name="fta_allocation_fee_reconciliation"
            ),
            models.CheckConstraint(
                condition=Q(
                    distributable_amount=
                    F("referral_amount")
                    + F("teacher_amount")
                    + F("academy_amount")
                ),
                name="fta_allocation_balanced"
            )
        ]


class CommissionEarning(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        AVAILABLE = "AVAILABLE", "Available"
        REVERSED = "REVERSED", "Reversed"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    allocation = models.ForeignKey(
        RevenueAllocation,
        on_delete=models.PROTECT,
        related_name="earnings"
    )

    wallet = models.ForeignKey(
        FinanceWallet,
        on_delete=models.PROTECT,
        related_name="earnings"
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ]
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    description = models.CharField(max_length=255)

    release_after = models.DateTimeField(
        null=True,
        blank=True
    )

    released_at = models.DateTimeField(
        null=True,
        blank=True
    )

    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+"
    )

    entitlement_snapshot = models.JSONField(default=dict)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["allocation", "wallet"],
                name="fta_unique_wallet_earning"
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="fta_positive_earning"
            )
        ]


class LedgerEntry(models.Model):

    class Bucket(models.TextChoices):
        PENDING = "PENDING", "Pending earnings"
        AVAILABLE = "AVAILABLE", "Available earnings"
        RESERVED = "RESERVED", "Reserved withdrawals"
        PAID = "PAID", "Paid withdrawals"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    event_key = models.CharField(
        max_length=255,
        unique=True
    )

    wallet = models.ForeignKey(
        FinanceWallet,
        on_delete=models.PROTECT,
        related_name="ledger_entries"
    )

    bucket = models.CharField(
        max_length=20,
        choices=Bucket.choices
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    description = models.CharField(max_length=255)

    source_reference = models.CharField(max_length=255)

    metadata = models.JSONField(default=dict)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

        constraints = [
            models.CheckConstraint(
                condition=~Q(amount=0),
                name="fta_nonzero_ledger_entry"
            )
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError(
                "Existing ledger entries cannot be edited."
            )
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError(
            "Ledger entries cannot be deleted."
        )


class BankRecipient(models.Model):

    wallet = models.ForeignKey(
        FinanceWallet,
        on_delete=models.PROTECT,
        related_name="bank_recipients"
    )

    bank_name = models.CharField(max_length=150)

    bank_code = models.CharField(max_length=30)

    account_name = models.CharField(max_length=200)

    account_last_four = models.CharField(max_length=4)

    provider = models.CharField(
        max_length=30,
        default="PAYSTACK"
    )

    recipient_code = models.CharField(
        max_length=150,
        blank=True
    )

    is_verified = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)

    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)


class WithdrawalRequest(models.Model):

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        APPROVED = "APPROVED", "Approved"
        PROCESSING = "PROCESSING", "Processing"
        SUCCESS = "SUCCESS", "Successful"
        FAILED = "FAILED", "Failed"
        REVERSED = "REVERSED", "Reversed"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    wallet = models.ForeignKey(
        FinanceWallet,
        on_delete=models.PROTECT,
        related_name="withdrawals"
    )

    recipient = models.ForeignKey(
        BankRecipient,
        on_delete=models.PROTECT
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+"
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    transfer_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REQUESTED
    )

    recipient_snapshot = models.JSONField(default=dict)

    provider_reference = models.CharField(
        max_length=150,
        unique=True,
        null=True,
        blank=True
    )

    provider_transfer_code = models.CharField(
        max_length=150,
        blank=True
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+"
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    failure_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(amount__gt=0)
                    & Q(transfer_fee__gte=0)
                ),
                name="fta_valid_withdrawal_amount"
            )
        ]


# FTA_ALLOCATION_QUEUE_V1

class PaymentAllocationJob(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        REVIEW = "REVIEW", "Requires review"
        FAILED = "FAILED", "Failed"

    academic_payment = models.OneToOneField(
        "learning.AcademyPaymentTransaction",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="allocation_job",
    )

    professional_payment = models.OneToOneField(
        "learning.ProfessionalPaymentTransaction",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="allocation_job",
    )

    allocation = models.OneToOneField(
        "academy_finance.RevenueAllocation",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="processing_job",
    )

    environment = models.CharField(
        max_length=10,
        choices=[
            ("TEST", "Test"),
            ("LIVE", "Live"),
        ],
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    attempts = models.PositiveIntegerField(
        default=0
    )

    context_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    last_error = models.TextField(
        blank=True,
        default="",
    )

    next_attempt_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    processing_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:

        ordering = ["created_at", "pk"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        academic_payment__isnull=False,
                        professional_payment__isnull=True,
                    )
                    |
                    models.Q(
                        academic_payment__isnull=True,
                        professional_payment__isnull=False,
                    )
                ),
                name="fta_job_exactly_one_payment",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="COMPLETED",
                        allocation__isnull=False,
                        completed_at__isnull=False,
                    )
                    |
                    (
                        ~models.Q(status="COMPLETED")
                        & models.Q(allocation__isnull=True)
                        & models.Q(completed_at__isnull=True)
                    )
                ),
                name="fta_job_completion_consistency",
            ),
        ]

    def __str__(self):

        payment = (
            self.academic_payment_id
            or self.professional_payment_id
        )

        return (
            f"{self.environment} | "
            f"Payment {payment} | {self.status}"
        )


# FTA_FINANCIAL_EVIDENCE_V1

class PaymentFinancialEvidence(models.Model):

    academic_payment = models.OneToOneField(
        "learning.AcademyPaymentTransaction",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_evidence",
    )

    professional_payment = models.OneToOneField(
        "learning.ProfessionalPaymentTransaction",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_evidence",
    )

    provider = models.CharField(max_length=30)

    environment = models.CharField(
        max_length=10,
        choices=[
            ("TEST", "Test"),
            ("LIVE", "Live"),
        ],
    )

    provider_reference = models.CharField(
        max_length=255,
    )

    currency = models.CharField(
        max_length=3,
        choices=[
            ("NGN", "NGN"),
            ("USD", "USD"),
        ],
    )

    gross_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    reported_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
    )

    processing_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
    )

    distributable_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=[
            ("CAPTURED", "Captured"),
            ("REVIEW", "Requires review"),
            ("RECONCILED", "Reconciled"),
        ],
        default="CAPTURED",
        db_index=True,
    )

    evidence = models.JSONField(default=dict)

    evidence_digest = models.CharField(
        max_length=128,
    )

    review_reason = models.TextField(blank=True)

    captured_at = models.DateTimeField(
        auto_now_add=True,
    )

    reconciled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    reconciled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:

        ordering = ["-captured_at"]

        constraints = [

            models.CheckConstraint(
                condition=(
                    models.Q(
                        academic_payment__isnull=False,
                        professional_payment__isnull=True,
                    )
                    |
                    models.Q(
                        academic_payment__isnull=True,
                        professional_payment__isnull=False,
                    )
                ),
                name="fta_fin_evidence_one_payment",
            ),

            models.UniqueConstraint(
                fields=[
                    "provider",
                    "environment",
                    "provider_reference",
                ],
                name="fta_fin_evidence_unique_provider",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    gross_amount__gt=0,
                ),
                name="fta_fin_evidence_positive_gross",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(reported_fee__isnull=True)
                    |
                    models.Q(reported_fee__gte=0)
                ),
                name="fta_fin_evidence_valid_reported_fee",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        processing_fee__isnull=True,
                        distributable_amount__isnull=True,
                    )
                    |
                    models.Q(
                        processing_fee__isnull=False,
                        distributable_amount__isnull=False,
                        processing_fee__gte=0,
                        distributable_amount__gte=0,
                        gross_amount=(
                            models.F("processing_fee")
                            + models.F("distributable_amount")
                        ),
                    )
                ),
                name="fta_fin_evidence_amount_balance",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="RECONCILED",
                        processing_fee__isnull=False,
                        distributable_amount__isnull=False,
                        reconciled_at__isnull=False,
                        reconciled_by__isnull=False,
                    )
                    |
                    (
                        ~models.Q(status="RECONCILED")
                        & models.Q(
                            processing_fee__isnull=True,
                            distributable_amount__isnull=True,
                            reconciled_at__isnull=True,
                            reconciled_by__isnull=True,
                        )
                    )
                ),
                name="fta_fin_evidence_reconciliation",
            ),
        ]

    def __str__(self):

        return (
            f"{self.provider} | "
            f"{self.currency} {self.gross_amount} | "
            f"{self.status}"
        )


# FTA_SETTLEMENT_CONFIRMATION_V1

class SettlementConfirmation(models.Model):

    financial_evidence = models.OneToOneField(
        PaymentFinancialEvidence,
        on_delete=models.PROTECT,
        related_name="settlement_confirmation",
    )

    provider = models.CharField(max_length=30)

    settlement_reference = models.CharField(
        max_length=255,
        db_index=True,
    )

    currency = models.CharField(max_length=3)

    gross_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    effective_deduction = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    net_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    evidence = models.JSONField(default=dict)

    evidence_digest = models.CharField(
        max_length=128,
    )

    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
    )

    confirmed_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-confirmed_at"]

        constraints = [

            models.CheckConstraint(
                condition=models.Q(
                    gross_amount__gt=0,
                    effective_deduction__gte=0,
                    net_amount__gte=0,
                ),
                name="fta_settlement_valid_amounts",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    gross_amount=(
                        models.F("effective_deduction")
                        + models.F("net_amount")
                    ),
                ),
                name="fta_settlement_amount_balance",
            ),
        ]

    def save(self, *args, **kwargs):

        if not self._state.adding:
            raise ValueError(
                "Settlement confirmation cannot be modified."
            )

        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValueError(
            "Settlement confirmation cannot be deleted."
        )

    def __str__(self):

        return (
            f"{self.provider} | "
            f"{self.currency} {self.net_amount}"
        )


# FTA_ACADEMIC_TERM_FINANCE_V1

from django.conf import settings


class AcademicPaymentTermSnapshot(models.Model):

    payment = models.OneToOneField(
        "learning.AcademyPaymentTransaction",
        on_delete=models.PROTECT,
        related_name="term_commission_snapshot",
    )

    level = models.ForeignKey(
        "learning.AcademicLevel",
        on_delete=models.PROTECT,
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="academic_payment_term_snapshots",
    )

    currency = models.CharField(max_length=3)
    environment = models.CharField(max_length=10)

    learning_mode = models.CharField(max_length=20)

    policy_version = models.CharField(
        max_length=80,
        default="ACADEMIC_TERM_10_PERCENT_V1",
    )

    appointments = models.JSONField(default=list)

    verified_at = models.DateTimeField()
    captured_at = models.DateTimeField(auto_now_add=True)

    evidence_digest = models.CharField(max_length=128)

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError(
                "Payment appointment snapshots are immutable."
            )
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError(
            "Payment appointment snapshots cannot be deleted."
        )

    def __str__(self):
        return f"Term snapshot — Payment {self.payment_id}"


class AcademicTermEntitlement(models.Model):

    class Status(models.TextChoices):
        AWAITING_APPOINTMENT = (
            "AWAITING_APPOINTMENT",
            "Awaiting appointment",
        )
        PENDING_FULFILLMENT = (
            "PENDING_FULFILLMENT",
            "Pending fulfillment",
        )
        FULFILLED = "FULFILLED", "Fulfilled"
        AVAILABLE = "AVAILABLE", "Available"
        REVERSED = "REVERSED", "Reversed"

    allocation = models.ForeignKey(
        RevenueAllocation,
        on_delete=models.PROTECT,
        related_name="academic_term_entitlements",
    )

    snapshot = models.ForeignKey(
        AcademicPaymentTermSnapshot,
        on_delete=models.PROTECT,
        related_name="entitlements",
    )

    level = models.ForeignKey(
        "learning.AcademicLevel",
        on_delete=models.PROTECT,
    )

    term_number = models.PositiveSmallIntegerField(
        choices=[
            (1, "Term 1"),
            (2, "Term 2"),
            (3, "Term 3"),
        ]
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="academic_term_entitlements",
    )

    appointment = models.ForeignKey(
        "learning.AcademicTermAppointment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    currency = models.CharField(max_length=3)
    environment = models.CharField(max_length=10)

    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=10,
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
    )

    fulfilled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    fulfilled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_term_fulfillments",
    )

    fulfillment_evidence = models.JSONField(default=dict)

    released_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["allocation_id", "term_number"]

        constraints = [
            models.UniqueConstraint(
                fields=["allocation", "term_number"],
                name="fta_unique_payment_term_entitlement",
            ),
            models.CheckConstraint(
                condition=models.Q(term_number__in=[1, 2, 3]),
                name="fta_finance_valid_term",
            ),
            models.CheckConstraint(
                condition=models.Q(percentage=10),
                name="fta_finance_term_rate_10",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="fta_finance_term_amount_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        teacher__isnull=True,
                        appointment__isnull=True,
                        status="AWAITING_APPOINTMENT",
                    )
                    | models.Q(
                        teacher__isnull=False,
                        appointment__isnull=False,
                    )
                    | models.Q(status="REVERSED")
                ),
                name="fta_finance_term_teacher_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.level.name} — Term {self.term_number}"
            f" — {self.currency} {self.amount}"
        )



class ProfessionalPaymentCommissionSnapshot(models.Model):
    payment = models.OneToOneField('learning.ProfessionalPaymentTransaction', on_delete=models.PROTECT)
    payload = models.JSONField()
    digest = models.CharField(max_length=128)
    captured_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError('Immutable professional commission snapshot.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError('Immutable professional commission snapshot.')


# FTA_LIVE_FINANCIAL_RECOVERY_V1

class FinancialRecovery(models.Model):
    allocation = models.ForeignKey(
        RevenueAllocation,
        on_delete=models.PROTECT,
        related_name="financial_recoveries"
    )

    provider = models.CharField(max_length=30)
    provider_event_id = models.CharField(max_length=255)

    event_type = models.CharField(
        max_length=20,
        choices=[
            ("REFUND", "Refund"),
            ("CHARGEBACK", "Chargeback"),
        ]
    )

    currency = models.CharField(max_length=3)
    environment = models.CharField(
        max_length=4,
        default="LIVE"
    )

    confirmed_loss = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    evidence = models.JSONField(default=dict)
    evidence_digest = models.CharField(max_length=128)

    status = models.CharField(
        max_length=20,
        default="REVIEW",
        choices=[
            ("REVIEW", "Awaiting review"),
            ("APPROVED", "Approved"),
            ("PARTIAL", "Partially recovered"),
            ("RECOVERED", "Recovered"),
        ]
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+"
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "provider",
                    "environment",
                    "event_type",
                    "provider_event_id",
                ],
                name="fta_unique_recovery_event"
            ),
            models.CheckConstraint(
                condition=models.Q(confirmed_loss__gt=0),
                name="fta_recovery_positive_loss"
            ),
            models.CheckConstraint(
                condition=models.Q(environment="LIVE"),
                name="fta_recovery_live_only"
            ),
        ]


class FinancialRecoveryItem(models.Model):
    recovery = models.ForeignKey(
        FinancialRecovery,
        on_delete=models.PROTECT,
        related_name="items"
    )

    wallet = models.ForeignKey(
        FinanceWallet,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="recovery_items"
    )

    entitlement_reference = models.CharField(
        max_length=255
    )

    target_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2
    )

    recovered_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def outstanding_amount(self):
        return self.target_amount - self.recovered_amount

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "recovery",
                    "entitlement_reference"
                ],
                name="fta_unique_recovery_item"
            ),
            models.CheckConstraint(
                condition=models.Q(target_amount__gt=0),
                name="fta_recovery_item_positive"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(recovered_amount__gte=0)
                    & models.Q(
                        recovered_amount__lte=models.F(
                            "target_amount"
                        )
                    )
                ),
                name="fta_recovery_item_valid_amount"
            ),
        ]


class FinancialRestriction(models.Model):
    wallet = models.OneToOneField(FinanceWallet, on_delete=models.PROTECT, related_name="financial_restriction")
    block_withdrawals = models.BooleanField(default=False)
    hold_pending = models.BooleanField(default=False)
    frozen_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

class FinancialWithdrawalHold(models.Model):
    withdrawal = models.OneToOneField(WithdrawalRequest, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)

class FinancialControlEvent(models.Model):
    wallet = models.ForeignKey(FinanceWallet, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    reason = models.TextField()
    evidence = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class TuitionWaiver(models.Model):
    academic_application = models.OneToOneField('learning.AdmissionApplication', null=True, blank=True, on_delete=models.PROTECT)
    professional_application = models.OneToOneField('learning.ProfessionalAdmissionApplication', null=True, blank=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class USDWithdrawalPolicy(models.Model):
    minimum = models.DecimalField(max_digits=18, decimal_places=2)
    maximum = models.DecimalField(max_digits=18, decimal_places=2)
    fee = models.DecimalField(max_digits=18, decimal_places=2)
    updated_at = models.DateTimeField(auto_now=True)

class USDWithdrawalPolicyEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    reason = models.TextField()
    before = models.JSONField()
    after = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
