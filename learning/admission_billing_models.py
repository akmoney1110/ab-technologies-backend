import uuid
from django.db import models
from django.db.models import Q

class AcademyInvoice(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    installment = models.PositiveSmallIntegerField(default=1)
    plan = models.CharField(max_length=12, default="FULL", choices=[("FULL","Full"),("FLEXIBLE","70/30")])
    quote = models.ForeignKey('learning.AcademyAdmissionQuote', on_delete=models.PROTECT)
    application = models.ForeignKey('learning.AdmissionApplication', on_delete=models.PROTECT, related_name='academy_invoices')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, choices=[('NGN','NGN'),('USD','USD')])
    status = models.CharField(max_length=16, choices=[('OPEN','Open'),('PAID','Paid'),('VOID','Void')], default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0),name='academy_invoice_positive'), models.CheckConstraint(condition=Q(currency__in=['NGN','USD']),name='academy_invoice_currency'), models.UniqueConstraint(fields=['application','installment'],condition=Q(status__in=['OPEN','PAID']),name='academy_one_billable_installment')]

class AcademyPaymentTransaction(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    invoice = models.ForeignKey(AcademyInvoice,on_delete=models.PROTECT,related_name='transactions')
    provider = models.CharField(max_length=16,choices=[('PAYSTACK','Paystack'),('FLUTTERWAVE','Flutterwave')])
    environment = models.CharField(max_length=8, default="LEGACY", choices=[("LEGACY","Legacy"),("TEST","Test"),("LIVE","Live")])
    checkout_reference = models.CharField(max_length=80, unique=True, null=True, blank=True)
    checkout_url = models.URLField(max_length=1000, blank=True, default="")
    provider_reference = models.CharField(max_length=128,null=True,blank=True)
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    currency = models.CharField(max_length=3,choices=[('NGN','NGN'),('USD','USD')])
    status = models.CharField(max_length=16,choices=[('PENDING','Pending'),('VERIFIED','Verified'),('FAILED','Failed'),('REVIEW','Review')],default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True,blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0),name='academy_payment_positive'),models.UniqueConstraint(fields=['provider','provider_reference'],name='academy_provider_reference_unique'),models.UniqueConstraint(fields=['invoice'],condition=Q(status='VERIFIED'),name='academy_one_verified_payment'),models.UniqueConstraint(fields=['invoice','provider','environment'],condition=Q(status='PENDING'),name='academy_pending_per_provider_env')]
