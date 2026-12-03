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

SIZE=(85.60*mm,53.98*mm)

def identity_card_preview_pdf(document):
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
    b=BytesIO(); doc=SimpleDocTemplate(b,pagesize=SIZE,leftMargin=10,rightMargin=10,topMargin=31,bottomMargin=19,title='Student identity card specimen')
    def p(value,size=8,bold=False):
        return Paragraph(escape(str(value)),ParagraphStyle('card',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size+2,textColor=NAVY,spaceAfter=2))
    name=s['applicant_name']; story=[p('PERMANENT STUDENT IDENTITY',8,True),Spacer(1,3),p('Student name',7),p(name,10 if len(name)<=45 else 8,True),p('Student number',7),p(s['student_number'],10,True),PageBreak(),p('CARD RECORD',9,True),p('Document reference',7),p(document.number,8,True),p('Issued: '+document.issued_at.date().isoformat(),8),p('Director - signature reserved',8),p('Identity only. Does not confirm current enrollment or payment.',7)]
    def frame(c,d):
        w,h=SIZE; c.setFillColor(NAVY); c.rect(0,h-25,w,25,fill=1,stroke=0); c.setFillColor(GOLD); c.rect(0,h-27,w,2,fill=1,stroke=0); c.setFillColor(HexColor('#FFFFFF')); c.setFont('Helvetica-Bold',11); c.drawString(12,h-16,'FIRST TECH ACADEMY'); c.setFillColor(NAVY); c.rect(0,0,w,15,fill=1,stroke=0); c.setFillColor(HexColor('#FFFFFF')); c.setFont('Helvetica-Bold',7); c.drawCentredString(w/2,5,'PREVIEW - NOT AN OFFICIAL DOCUMENT')
    doc.build(story,onFirstPage=frame,onLaterPages=frame)
    if doc.page!=2: raise ValidationError('Card content exceeds available space.')
    return b.getvalue()
