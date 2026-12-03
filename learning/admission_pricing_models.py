from django.db import models
from django.db.models import Q
from django.core.validators import MinValueValidator
from decimal import Decimal
import uuid

class AcademyFormPrice(models.Model):
    level = models.ForeignKey('learning.AcademicLevel', on_delete=models.PROTECT)
    region = models.CharField(max_length=16, choices=[('NIGERIA','Nigeria'),('AFRICA','Other Africa'),('GLOBAL','Rest of world')])
    learning_mode = models.CharField(max_length=20, choices=[('SELF_PACED','Self-paced'),('LIVE_TEACHER','Live teacher')])
    currency = models.CharField(max_length=3, choices=[('NGN','NGN'),('USD','USD')])
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    is_active = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['level','region','learning_mode'], name='unique_academy_form_price'), models.CheckConstraint(condition=Q(amount__gt=0), name='academy_price_positive'), models.CheckConstraint(condition=Q(region='NIGERIA',currency='NGN')|Q(region__in=['AFRICA','GLOBAL'],currency='USD'), name='academy_price_region_currency')]

class AcademyAdmissionQuote(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    application = models.ForeignKey('learning.AdmissionApplication',on_delete=models.PROTECT,related_name='price_quotes')
    price = models.ForeignKey(AcademyFormPrice,on_delete=models.PROTECT,null=True,blank=True)
    country = models.CharField(max_length=2)
    region = models.CharField(max_length=16)
    currency = models.CharField(max_length=3)
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gte=0),name='academy_quote_nonnegative')]
