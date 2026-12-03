"""Internal signed rendering only. No public release or persistence."""
from io import BytesIO
from hmac import compare_digest
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import InstitutionalDocument, InstitutionalDocumentAuthorization
from .institutional_authorization import document_fingerprint
from .institutional_approval import approve_document
from .institutional_private_assets import private_assets
from .institutional_branding import verification_url, qr_drawing
from reportlab.pdfgen import canvas
from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import simpleSplit
import hashlib

@transaction.atomic
def render_authorized_pdf(*, director, reference):
    if getattr(settings,'ACADEMY_DOCUMENT_OFFICIAL_RENDERING_ENABLED',False) is not True or getattr(settings,'ACADEMY_DOCUMENT_VERIFICATION_ENABLED',False) is not True:
        raise ValidationError('Official rendering disabled.')
    doc=InstitutionalDocument.objects.select_for_update().filter(reference=reference,revoked_at__isnull=True).first()
    if not doc: raise ValidationError('Document unavailable.')
    approval=InstitutionalDocumentAuthorization.objects.select_for_update().filter(document=doc).first()
    if not approval or not compare_digest(approval.fingerprint,document_fingerprint(doc)):
        raise ValidationError('Existing matching approval required.')
    # Revalidate actor and current eligibility; cannot create first approval here.
    approve_document(director=director,reference=reference)
    assets=private_assets(doc.snapshot['division'])
    payload=verification_url(doc)
    data=_render(doc,assets,payload)
    return data,hashlib.sha256(data).hexdigest()

def _render(doc,assets,payload):
    if doc.kind == 'ADM':
        from .institutional_admission_pdf import render_admission_pdf
        return render_admission_pdf(doc, assets, payload)

    if doc.kind == 'RCT':
        from .institutional_receipt_pdf import render_receipt_pdf
        return render_receipt_pdf(doc, assets, payload)

    s=doc.snapshot; card=doc.kind=='IDC'; size=(85.6*mm,53.98*mm) if card else A4
    b=BytesIO(); c=canvas.Canvas(b,pagesize=size); w,h=size
    c.setTitle('First Tech Academy - '+doc.kind)
    navy=HexColor('#142B49'); gold=HexColor('#B49A59')
    def text(value,x,y,limit,fs=11,bold=False):
        value=str(value); font='Helvetica-Bold' if bold else 'Helvetica'
        if any(ord(ch)<32 or ord(ch)>255 for ch in value): raise ValidationError('Unsupported text; Unicode font integration required.')
        if stringWidth(value,font,fs)>limit: raise ValidationError('Document text exceeds layout.')
        c.setFillColor(navy); c.setFont(font,fs); c.drawString(x,y,value)
    def header():
        c.setFillColor(gold); c.rect(0,h-4,w,4,fill=1,stroke=0)
        c.drawImage(assets['logo'],12 if card else 45,h-(30 if card else 95),30 if card else 100,22 if card else 70,preserveAspectRatio=True,mask='auto')
        text('FIRST TECH ACADEMY',48 if card else 160,h-(22 if card else 58),w-(55 if card else 205),10 if card else 22,True)
    header()
    if card:
        text('PERMANENT STUDENT IDENTITY',12,110,w-24,9,True)
        lines=simpleSplit(s['applicant_name'],'Helvetica-Bold',10,w-24)
        if len(lines)>3: raise ValidationError('Name exceeds card layout.')
        for i,line in enumerate(lines): text(line,12,92-i*12,w-24,10,True)
        text(s['student_number'],12,43,w-24,11,True); c.showPage(); header()
        text(doc.number,12,111,w-24,9,True); text(doc.issued_at.date().isoformat(),12,97,w-24,8)
        c.drawImage(assets['signature'],12,48,80,35,preserveAspectRatio=True,mask='auto'); text('Director',12,39,90,8)
        renderPDF.draw(qr_drawing(payload,78),c,w-90,28)
        text('Identity only; not proof of enrollment or payment.',12,12,w-24,7)
    else:
        title='Admission offer' if doc.kind=='OFR' else 'Admission confirmation'
        text(title,45,h-135,w-90,24,True)
        rows=[('Document',doc.number),('Issued',doc.issued_at.date().isoformat()),('Name',s['applicant_name']),('Programme',s['programme']),('Division',s['division']),('Application',s['application_reference'])]
        if s.get('learning_mode'): rows.append(('Learning mode',s['learning_mode']))
        if doc.kind=='ADM': rows.extend([('Student number',s['student_number']),('Enrolled',s['enrolled_at'])])
        y=h-175
        for label,value in rows:
            text(label,45,y,105,10,True)
            lines=simpleSplit(str(value),'Helvetica',11,w-200)
            for line in lines: text(line,155,y,w-200); y-=15
            y-=8
        message=('Admission is offered subject to completion of enrollment activation.' if s.get('free_enrollment') else 'Admission is offered subject to payment and enrollment activation.') if doc.kind=='OFR' else 'Enrollment is confirmed as of the recorded enrollment date.'
        message+= ' This document is not a payment receipt.'
        if doc.kind=='OFR': message+=' This offer does not confirm enrollment or learning access.'
        for line in simpleSplit(message,'Helvetica',11,w-90): text(line,45,y,w-90); y-=16
        if y<190: raise ValidationError('Letter exceeds one-page layout.')
        c.drawImage(assets['signature'],45,90,130,65,preserveAspectRatio=True,mask='auto'); text('Director',45,75,130,11,True)
        renderPDF.draw(qr_drawing(payload,115),c,w-160,65)
        text('Scan to verify',w-160,50,115,9)
    c.showPage(); c.save(); return b.getvalue()
