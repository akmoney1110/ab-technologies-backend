"""Internal financial previews only; no payment or receipt issuance."""
from io import BytesIO
from decimal import Decimal
from xml.sax.saxutils import escape
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from .institutional_pdf import NAVY, GOLD


def _enabled():
    if not getattr(settings, 'ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED', False):
        raise ValidationError('PDF previews disabled.')


def _render(title, rows, notice):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=54, rightMargin=54, topMargin=65, bottomMargin=65, title=title+' specimen')
    body = ParagraphStyle('body', fontName='Helvetica', fontSize=11, leading=16, textColor=NAVY)
    head = ParagraphStyle('head', parent=body, fontName='Helvetica-Bold', fontSize=24, leading=30)
    def p(value, style=body):
        return Paragraph(escape(str(value)), style)
    table = Table([[p(k),p(v)] for k,v in rows], colWidths=[145,330], hAlign='LEFT')
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),10),('LINEBELOW',(0,0),(-1,-1),0.5,HexColor('#D9DEE5'))]))
    story = [p('FIRST TECH ACADEMY',head),Spacer(1,18),p(title,head),Spacer(1,8),p('PREVIEW - NOT AN OFFICIAL DOCUMENT'),Spacer(1,20),table,Spacer(1,24),p(notice),Spacer(1,28),p('Director - signature reserved')]
    def frame(c,d):
        w,h=A4
        c.setFillColor(NAVY); c.rect(0,h-16,w,16,fill=1,stroke=0)
        c.setFillColor(GOLD); c.rect(54,h-44,w-108,2,fill=1,stroke=0)
        c.setFillColor(NAVY); c.setFont('Helvetica',9); c.drawString(54,32,'PREVIEW ONLY | First Tech Academy'); c.drawRightString(w-54,32,str(d.page))
    doc.build(story,onFirstPage=frame,onLaterPages=frame)
    return buf.getvalue()


def invoice_preview_pdf(*, user, division, reference):
    """Read an owned invoice from the database; never accept a client price."""
    _enabled()
    from learning.models import AcademyInvoice, ProfessionalInvoice
    if not getattr(user,'is_authenticated',False) or not user.is_active:
        raise ValidationError('Invoice unavailable.')
    if division not in ('ACADEMY','PROFESSIONAL'):
        raise ValidationError('Invoice unavailable.')
    model = AcademyInvoice if division=='ACADEMY' else ProfessionalInvoice
    try:
        inv = model.objects.select_related('application','quote').get(reference=reference,application__applicant=user)
    except (model.DoesNotExist, ValidationError, ValueError):
        raise ValidationError('Invoice unavailable.')
    if inv.status!='OPEN' or inv.expires_at<=timezone.now():
        raise ValidationError('Only current open invoices supported.')
    if inv.currency not in ('NGN','USD') or not isinstance(inv.amount,Decimal) or not inv.amount.is_finite() or inv.amount<=0 or inv.amount!=inv.quote.amount or inv.currency!=inv.quote.currency or inv.quote.application_id!=inv.application_id:
        raise ValidationError('Invalid invoice data.')
    app=inv.application
    title=app.level.name if division=='ACADEMY' else app.policy.course.title
    name=str(getattr(user,'full_name','') or user.get_username()).strip()
    rows=[('Invoice reference',inv.reference),('Applicant',name),('Division',division),('Programme',title),('Issued',inv.created_at.isoformat()),('Expires',inv.expires_at.isoformat()),('Status','OPEN'),('Amount requested',f'{inv.currency} {inv.amount:,.2f}')]
    return _render('Invoice',rows,'This preview is not a payment instruction or proof of payment. Use the academy portal for current billing information.')


def receipt_specimen_pdf():
    """Fixed fictional specimen; cannot accept any real payment data."""
    _enabled()
    return _render('Payment receipt specimen',[('Reference','SPECIMEN ONLY'),('Student','Example Student'),('Division','Example'),('Illustrative amount','USD 100.00'),('Settlement','NOT VERIFIED')],'Design specimen only. No payment has been received or verified by this renderer.')
