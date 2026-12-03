from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from learning.admission_models import AdmissionApplication, ApplicantProfile
from learning.admission_pricing_models import AcademyFormPrice, AcademyAdmissionQuote
AFRICA=set('DZ AO BJ BW BF BI CV CM CF TD KM CG CD DJ EG GQ ER SZ ET GA GM GH GN GW CI KE LS LR LY MG MW ML MR MU MA MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW EH'.split())
ISO=set('AF AX AL DZ AS AD AO AI AQ AG AR AM AW AU AT AZ BS BH BD BB BY BE BZ BJ BM BT BO BQ BA BW BV BR IO BN BG BF BI CV KH CM CA KY CF TD CL CN CX CC CO KM CG CD CK CR CI HR CU CW CY CZ DK DJ DM DO EC EG SV GQ ER EE SZ ET FK FO FJ FI FR GF PF TF GA GM GE DE GH GI GR GL GD GP GU GT GG GN GW GY HT HM VA HN HK HU IS IN ID IR IQ IE IM IL IT JM JP JE JO KZ KE KI KP KR KW KG LA LV LB LS LR LY LI LT LU MO MG MW MY MV ML MT MH MQ MR MU YT MX FM MD MC MN ME MS MA MZ MM NA NR NP NL NC NZ NI NE NG NU NF MK MP NO OM PK PW PS PA PG PY PE PH PN PL PT PR QA RE RO RU RW BL SH KN LC MF PM VC WS SM ST SA SN RS SC SL SG SX SK SI SB SO ZA GS SS ES LK SD SR SJ SE CH SY TW TJ TZ TH TL TG TK TO TT TN TR TM TC TV UG UA AE GB US UM UY UZ VU VE VN VG VI WF EH YE ZM ZW'.split())
def region_for(country):
    if country not in ISO: raise ValidationError('Invalid country code.')
    return 'NIGERIA' if country=='NG' else 'AFRICA' if country in AFRICA else 'GLOBAL'
@transaction.atomic
def create_quote(*, user, reference):
    app=AdmissionApplication.objects.select_for_update().filter(applicant=user,reference=reference).first()
    if not app or app.status not in ('QUALIFIED','PAYMENT_REQUIRED'): raise ValidationError('Application is not eligible for pricing.')
    profile=ApplicantProfile.objects.filter(user=user).first()
    if not profile: raise ValidationError('Complete applicant profile.')
    country=profile.country; region=region_for(country); currency='NGN' if region=='NIGERIA' else 'USD'
    price=None
    if app.free_enrollment:
        if app.level_id!=1 or app.learning_mode!='SELF_PACED': raise ValidationError('Invalid free enrollment configuration.')
        amount=Decimal('0.00')
    else:
        price=AcademyFormPrice.objects.select_for_update().filter(level=app.level,region=region,learning_mode=app.learning_mode,currency=currency,is_active=True).first()
        if not price: raise ValidationError('Price has not been configured.')
        amount=price.amount
    now=timezone.now()
    existing=AcademyAdmissionQuote.objects.filter(application=app,country=country,region=region,currency=currency,amount=amount,price=price,expires_at__gt=now).order_by('-created_at').first()
    # TUITION_PLAN_SWITCH_V1
    # Never reuse a quotation already attached to an invoice.
    from learning.admission_billing_models import AcademyInvoice

    if existing and AcademyInvoice.objects.filter(
        quote=existing
    ).exists():
        existing = None

    return existing or AcademyAdmissionQuote.objects.create(
        application=app,
        price=price,
        country=country,
        region=region,
        currency=currency,
        amount=amount,
        expires_at=now+timedelta(minutes=30),
    )
