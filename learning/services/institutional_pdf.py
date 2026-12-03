"""Internal PDF preview foundation. Not an issuance or download endpoint."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_CENTER
from django.conf import settings
from django.core.exceptions import ValidationError

NAVY = HexColor('#142B49')
GOLD = HexColor('#B49A59')
TITLES = {'OFR':'Admission offer', 'ADM':'Admission confirmation', 'IDC':'Student identity record'}

def preview_pdf(document):
    if not getattr(settings, 'ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED', False):
        raise ValidationError('PDF previews disabled.')
    if document.kind not in TITLES or document.revoked_at:
        raise ValidationError('Unsupported or revoked document.')
    s = document.snapshot
    if not isinstance(s, dict) or s.get('schema_version') != 1 or s.get('division') not in ('ACADEMY','PROFESSIONAL'):
        raise ValidationError('Unsupported snapshot.')
    fields = [('Applicant', 'applicant_name'), ('Division','division')]
    if document.kind != 'IDC': fields += [('Programme','programme')]
    if document.kind != 'OFR': fields += [('Student number','student_number')]
    for _, key in fields:
        if not isinstance(s.get(key), str) or not s[key].strip():
            raise ValidationError('Missing snapshot field: '+key)
    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=54,rightMargin=54,topMargin=65,bottomMargin=65,title='First Tech Academy - Preview')
    body = ParagraphStyle('body',fontName='Helvetica',fontSize=11,leading=16,textColor=NAVY,splitLongWords=True)
    heading = ParagraphStyle('heading',parent=body,fontName='Helvetica-Bold',fontSize=22,leading=28)
    small = ParagraphStyle('small',parent=body,fontSize=9,leading=13)
    def p(value, style=body):
        return Paragraph(escape(str(value)),style)
    story=[p('FIRST TECH ACADEMY',heading),Spacer(1,12),p(TITLES[document.kind],heading),Spacer(1,8),p('PREVIEW — NOT AN OFFICIAL DOCUMENT',small),Spacer(1,24)]
    rows=[[p('Document number',small),p(document.number)],[p('Issued',small),p(document.issued_at.date().isoformat())]]
    for label,key in fields + [('Learning mode','learning_mode'),('Enrollment date','enrolled_at')]:
        if s.get(key): rows.append([p(label,small),p(s[key])])
    table=Table(rows,colWidths=[125,362],hAlign='LEFT')
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),10),('LINEBELOW',(0,0),(-1,-1),0.35,HexColor('#D9DEE5'))]))
    story += [table,Spacer(1,24),p(s.get('notice','')),Spacer(1,30),p('Director'),p('Signature not applied — preview only',small)]
    def frame(c,d):
        w,h=A4
        c.setFillColor(NAVY); c.rect(0,h-16,w,16,fill=1,stroke=0)
        c.setFillColor(GOLD); c.rect(54,h-44,w-108,2,fill=1,stroke=0)
        c.setFont('Helvetica',9); c.setFillColor(NAVY); c.drawString(54,32,'PREVIEW ONLY | First Tech Academy'); c.drawRightString(w-54,32,str(d.page))
    pdf.build(story,onFirstPage=frame,onLaterPages=frame)
    return buf.getvalue()
