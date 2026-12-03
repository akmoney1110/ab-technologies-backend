import uuid
from django.db import models
from django.db.models import Q

class ProfessionalPrice(models.Model):
    policy = models.ForeignKey('learning.ProfessionalAdmissionPolicy', on_delete=models.PROTECT)
    region = models.CharField(max_length=16, choices=[(x,x) for x in ('NIGERIA','AFRICA','GLOBAL')])
    currency = models.CharField(max_length=3, choices=[(x,x) for x in ('NGN','USD')])
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=False)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['policy','region'],name='pro_price_region_unique'), models.CheckConstraint(condition=Q(amount__gt=0),name='pro_price_positive'), models.CheckConstraint(condition=Q(region='NIGERIA',currency='NGN')|Q(region__in=['AFRICA','GLOBAL'],currency='USD'),name='pro_price_currency')]

class ProfessionalQuote(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    application = models.ForeignKey('learning.ProfessionalAdmissionApplication',on_delete=models.PROTECT)
    price = models.ForeignKey(ProfessionalPrice,on_delete=models.PROTECT)
    country = models.CharField(max_length=2)
    region = models.CharField(max_length=16)
    currency = models.CharField(max_length=3)
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    expires_at = models.DateTimeField()
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0),name='pro_quote_positive')]

class ProfessionalInvoice(models.Model):
    reference = models.UUIDField(default=uuid.uuid4,unique=True,editable=False)
    application = models.ForeignKey('learning.ProfessionalAdmissionApplication',on_delete=models.PROTECT)
    quote = models.OneToOneField(ProfessionalQuote,on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=16,default='OPEN',choices=[(x,x) for x in ('OPEN','PAID','VOID')])
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0),name='pro_invoice_positive'),models.CheckConstraint(condition=Q(currency__in=['NGN','USD']),name='pro_invoice_currency'),models.UniqueConstraint(fields=['application'],condition=Q(status__in=['OPEN','PAID']),name='pro_invoice_current_unique')]
