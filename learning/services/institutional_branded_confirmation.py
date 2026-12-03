"""Dedicated confirmation preview. No public endpoint or official signature."""
from io import BytesIO
from xml.sax.saxutils import escape
from django.conf import settings
from django.core.exceptions import ValidationError
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from .institutional_pdf import NAVY, GOLD
from .institutional_private_assets import private_assets
from .institutional_branding import verification_url, preview_qr
from reportlab.platypus import Image
from PIL import Image as PILImage

def branded_confirmation_preview_pdf(document):
    if not getattr(settings,'ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED',False):
        raise ValidationError('PDF previews disabled.')
    if document.kind != 'ADM' or document.revoked_at:
        raise ValidationError('Only non-revoked confirmations supported.')
    s=document.snapshot
    if not isinstance(s,dict) or s.get('schema_version')!=1 or s.get('division') != 'ACADEMY':
        raise ValidationError('Invalid confirmation snapshot.')
    for key in ('applicant_name','programme','application_reference','student_number','enrolled_at'):
        if not isinstance(s.get(key),str) or not s[key].strip() or len(s[key])>300:
            raise ValidationError('Invalid '+key)
    if s.get('free_enrollment') is not True or s.get('learning_mode') != 'SELF_PACED':
        raise ValidationError('Invalid enrollment type.')
    from datetime import datetime
    try:
        enrolled = datetime.fromisoformat(s['enrolled_at'])
        if enrolled.tzinfo is None: raise ValueError()
    except ValueError:
        raise ValidationError('Invalid enrollment date.')
    division='Academy' if s['division']=='ACADEMY' else 'Professional Courses'
    mode={'SELF_PACED':'Self-paced','LIVE_TEACHER':'Live teacher'}.get(s.get('learning_mode'))
    if division=='Academy' and not mode: raise ValidationError('Invalid learning mode.')
    assets=private_assets(s['division'])
    verification_url(document)  # validate only; do not embed credentials
    b=BytesIO(); doc=SimpleDocTemplate(b,pagesize=A4,leftMargin=54,rightMargin=54,topMargin=60,bottomMargin=62,title='Admission confirmation - Preview')
    body=ParagraphStyle('body',fontName='Helvetica',fontSize=11,leading=17,textColor=NAVY)
    small=ParagraphStyle('small',parent=body,fontSize=9,leading=13)
    title=ParagraphStyle('title',parent=body,fontName='Helvetica-Bold',fontSize=26,leading=32)
    def p(v,style=body): return Paragraph(escape(str(v)),style)
    reader=assets['logo']
    w,h=reader.getSize()
    stream=BytesIO()
    PILImage.frombytes('RGB',(w,h),reader.getRGBData()).save(stream,format='PNG')
    stream.seek(0)
    scale=min(100/w,42/h)
    story=[Image(stream,width=w*scale,height=h*scale,hAlign='LEFT'),Spacer(1,6),p('FIRST TECH ACADEMY',title),p('OFFICE OF THE DIRECTOR',small),Spacer(1,12),p('Admission confirmation',title),p('PREVIEW - NOT AN OFFICIAL DOCUMENT',small),Spacer(1,10)]
    rows=[('Document reference',document.number),('Issue date',document.issued_at.date().isoformat()),('Student',s['applicant_name']),('Student number',s['student_number']),('Enrollment date',enrolled.date().isoformat()),('Division',division),('Programme',s['programme']),('Application reference',s['application_reference'])]
    if mode: rows.append(('Learning mode',mode))
    t=Table([[p(k,small),p(v)] for k,v in rows],colWidths=[130,345],hAlign='LEFT'); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),HexColor('#F3F5F8')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
    story += [t,Spacer(1,12),p('Dear '+s['applicant_name']+','),Spacer(1,8),p('We are pleased to confirm your enrollment in the programme identified above at First Tech Academy.'),Spacer(1,8),p('Your enrollment is in the free self-paced learning programme. Sign in to your student portal to begin or resume learning.'),Spacer(1,8),p('This confirmation records enrollment at the time of issuance. Current learning access remains subject to academy policies. This is not a payment receipt.'),Spacer(1,12),p('Director'),p('Signature withheld - preview only',small),preview_qr(60),p('Specimen QR - not valid for verification',small)]
    def frame(c,d):
        w,h=A4; c.setFillColor(NAVY); c.rect(0,h-14,w,14,fill=1,stroke=0); c.setFillColor(GOLD); c.rect(54,h-40,w-108,2,fill=1,stroke=0); c.setFillColor(NAVY); c.setFont('Helvetica',9); c.drawString(54,30,'PREVIEW ONLY | First Tech Academy'); c.drawRightString(w-54,30,str(d.page))
    doc.build(story,onFirstPage=frame,onLaterPages=frame); return b.getvalue()
