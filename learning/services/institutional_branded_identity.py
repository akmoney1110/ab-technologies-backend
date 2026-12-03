"""Two-sided CR80-sized identity card specimen; never an official credential."""
from io import BytesIO
from xml.sax.saxutils import escape
from django.conf import settings
from django.core.exceptions import ValidationError
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from .institutional_pdf import NAVY, GOLD
from .institutional_private_assets import private_assets
from .institutional_branding import verification_url, preview_qr
from reportlab.graphics import renderPDF

SIZE=(85.60*mm,53.98*mm)

def branded_identity_preview_pdf(document):
    if not getattr(settings,'ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED',False):
        raise ValidationError('PDF previews disabled.')
    if document.kind!='IDC' or document.revoked_at:
        raise ValidationError('Only non-revoked identity cards supported.')
    s=document.snapshot
    if not isinstance(s,dict) or s.get('schema_version')!=1 or s.get('division')!='ACADEMY':
        raise ValidationError('Unsupported identity snapshot.')
    for key,value,limit in [('applicant_name',s.get('applicant_name'),100),('student_number',s.get('student_number'),32),('number',document.number,40)]:
        if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(c)<32 for c in value):
            raise ValidationError('Invalid '+key)
    assets=private_assets(s["division"])
    verification_url(document)  # validate only; never embed live credentials
    b=BytesIO(); doc=SimpleDocTemplate(b,pagesize=SIZE,leftMargin=10,rightMargin=10,topMargin=31,bottomMargin=19,title='Student identity card specimen')
    def p(value,size=8,bold=False,back=False):
        return Paragraph(escape(str(value)),ParagraphStyle('card',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size+2,textColor=NAVY,spaceAfter=2,rightIndent=48 if back else 0))
    name=s['applicant_name']; story=[p('PERMANENT STUDENT IDENTITY',8,True),Spacer(1,3),p('Student name',7),p(name,10 if len(name)<=45 else 8,True),p('Student number',7),p(s['student_number'],10,True),PageBreak(),p('CARD RECORD',9,True,True),p('Document reference',7,back=True),p(document.number,8,True,True),p('Issued: '+document.issued_at.date().isoformat(),8,back=True),p('Director - signature withheld',7,back=True),p('Identity only; not proof of enrollment or payment.',7,back=True)]
    def frame(c,d):
        w,h=SIZE; c.setFillColor(NAVY); c.rect(0,h-25,w,25,fill=1,stroke=0); c.setFillColor(GOLD); c.rect(0,h-27,w,2,fill=1,stroke=0); c.setFillColor(HexColor('#FFFFFF')); c.setFont('Helvetica-Bold',11); c.drawString(42,h-16,'FIRST TECH ACADEMY'); c.setFillColor(HexColor('#FFFFFF')); c.rect(8,h-23,29,21,fill=1,stroke=0); c.drawImage(assets['logo'],9,h-22,27,19,preserveAspectRatio=True,anchor='c',mask='auto');
        if d.page==2:
            renderPDF.draw(preview_qr(40),c,w-49,49); c.setFillColor(NAVY); c.setFont('Helvetica',5); c.drawCentredString(w-29,44,'SPECIMEN QR')
        c.setFillColor(NAVY); c.rect(0,0,w,15,fill=1,stroke=0); c.setFillColor(HexColor('#FFFFFF')); c.setFont('Helvetica-Bold',7); c.drawCentredString(w/2,5,'PREVIEW - NOT AN OFFICIAL DOCUMENT')
    doc.build(story,onFirstPage=frame,onLaterPages=frame)
    if doc.page!=2: raise ValidationError('Card content exceeds available space.')
    return b.getvalue()
