
"""
First Tech Academy
Official institutional admission email template.

Brand identity:
    Royal Navy:    #10254C
    Academy Gold:  #C4A265
    Deep Navy:     #091831
    Academy Grey:  #F3F5F8
"""

import base64
from io import BytesIO
from html import escape
from pathlib import Path

from PIL import Image
from django.conf import settings
from django.utils import timezone


NAVY = "#10254C"
GOLD = "#C4A265"
DEEP_NAVY = "#091831"
GREY = "#F3F5F8"


def _inline_image(path, name, size, opacity=1.0):
    """Prepare optimized email-safe branding images."""

    with Image.open(Path(path)) as source:
        image = source.convert("RGBA")

    image.thumbnail(size, Image.Resampling.LANCZOS)

    if opacity < 1:
        alpha = image.getchannel("A")
        alpha = alpha.point(lambda value: int(value * opacity))
        image.putalpha(alpha)

    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)

    return {
        "type": "image/png",
        "name": name,
        "content": base64.b64encode(
            buffer.getvalue()
        ).decode("ascii"),
    }


def build_admission_email(*, doc, app, dashboard_url):

    snapshot = doc.snapshot

    name = escape(str(snapshot["applicant_name"]))
    programme = escape(str(snapshot["programme"]))

    mode = escape(
        app.learning_mode.replace("_", " ").title()
    )

    number = escape(str(doc.number))

    student_number = escape(
        str(snapshot.get("student_number", ""))
    )

    url = escape(dashboard_url, quote=True)

    year = timezone.localdate().year

    issued_at = doc.issued_at

    if timezone.is_aware(issued_at):
        issued_at = timezone.localtime(issued_at)

    admission_date = escape(
        issued_at.strftime("%d %B %Y")
    )

    # Embedded branding: no public asset hosting required.
    images = [
        _inline_image(
            settings.ACADEMY_DOCUMENT_LOGO_PATH,
            "academy_logo",
            (400, 220),
        ),
        _inline_image(
            settings.ACADEMY_DOCUMENT_CREST_PATH,
            "academy_crest",
            (150, 170),
        ),
        _inline_image(
            settings.ACADEMY_DOCUMENT_CREST_PATH,
            "academy_watermark",
            (440, 480),
            opacity=0.065,
        ),
    ]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">
    <meta name="color-scheme" content="light">

    <title>Official Admission — First Tech Academy</title>

    <style>
        body, table, td, a {{
            -webkit-text-size-adjust: 100%;
            -ms-text-size-adjust: 100%;
        }}

        table {{
            border-collapse: collapse;
            mso-table-lspace: 0pt;
            mso-table-rspace: 0pt;
        }}

        img {{
            border: 0;
            outline: none;
            text-decoration: none;
        }}

        @media only screen and (max-width: 620px) {{
            .container {{
                width: 100% !important;
            }}

            .content {{
                padding: 26px 22px !important;
            }}

            .hero-title {{
                font-size: 30px !important;
            }}

            .detail-value {{
                font-size: 13px !important;
            }}

            .cta {{
                display: block !important;
                text-align: center !important;
            }}
        }}
    </style>
</head>

<body style="
    margin:0;
    padding:0;
    background:#EDF0F5;
    font-family:Arial,Helvetica,sans-serif;
    color:#10254C;
">

<!-- Inbox preview -->
<div style="
    display:none;
    max-height:0;
    overflow:hidden;
    opacity:0;
    mso-hide:all;
">
    Congratulations! Your admission to First Tech Academy
    has been confirmed. Your official admission letter is attached.
</div>

<table role="presentation"
       width="100%"
       cellpadding="0"
       cellspacing="0"
       bgcolor="#EDF0F5">

<tr>
<td align="center" style="padding:32px 12px;">

<table role="presentation"
       class="container"
       width="640"
       cellpadding="0"
       cellspacing="0"
       bgcolor="#FFFFFF"
       style="
           width:100%;
           max-width:640px;
           border:1px solid #DCE2EA;
           border-radius:12px;
           overflow:hidden;
       ">

<!-- Institutional top bar -->

<tr>
<td bgcolor="#091831"
    align="center"
    style="
        padding:13px 20px;
        font-size:10px;
        font-weight:bold;
        letter-spacing:2px;
        color:#E3D2AE;
    ">
    OFFICIAL INSTITUTIONAL CORRESPONDENCE
</td>
</tr>

<!-- Academy identity -->

<tr>
<td align="center"
    bgcolor="#FFFFFF"
    style="padding:32px 24px 26px;">

    <img src="cid:academy_logo"
         alt="First Tech Academy"
         width="190"
         style="
             display:block;
             width:190px;
             max-width:100%;
             height:auto;
             margin:0 auto;
         ">

    <div style="
        font-size:23px;
        font-weight:800;
        letter-spacing:1px;
        color:#10254C;
        margin-top:12px;
    ">
        FIRST TECH ACADEMY
    </div>

    <div style="
        margin-top:9px;
        font-size:10px;
        letter-spacing:3px;
        color:#96743D;
        font-weight:bold;
    ">
        OFFICE OF ADMISSIONS
    </div>

</td>
</tr>

<tr>
<td bgcolor="#C4A265"
    height="4"
    style="height:4px;font-size:0;">
    &nbsp;
</td>
</tr>

<!-- Admission announcement -->

<tr>
<td bgcolor="#10254C"
    align="center"
    style="padding:42px 28px;">

    <div style="
        display:inline-block;
        padding:9px 16px;
        border:1px solid #C4A265;
        color:#E8D8B7;
        font-size:10px;
        font-weight:bold;
        letter-spacing:2px;
    ">
        ADMISSION CONFIRMED
    </div>

    <h1 class="hero-title"
        style="
            font-family:Georgia,Times New Roman,serif;
            font-size:38px;
            font-weight:normal;
            line-height:1.2;
            color:#FFFFFF;
            margin:24px 0 14px;
        ">
        Welcome to<br>
        First Tech Academy.
    </h1>

    <p style="
        font-size:14px;
        color:#CCD5E5;
        line-height:1.7;
        margin:0;
    ">
        A new chapter in your technology education begins here.
    </p>

</td>
</tr>

<!-- Main content with crest watermark -->

<tr>
<td class="content"
    background="cid:academy_watermark"
    bgcolor="#FFFFFF"
    style="
        padding:40px;
        background-image:url('cid:academy_watermark');
        background-position:center center;
        background-repeat:no-repeat;
        background-size:350px auto;
    ">

    <div style="
        font-size:11px;
        color:#96743D;
        letter-spacing:1.5px;
        font-weight:bold;
        margin-bottom:20px;
    ">
        OFFICIAL ADMISSION NOTIFICATION
    </div>

    <p style="
        font-size:18px;
        font-weight:bold;
        color:#10254C;
        margin:0 0 20px;
    ">
        Dear {name},
    </p>

    <p style="
        font-size:15px;
        line-height:1.9;
        color:#344054;
        margin:0 0 18px;
    ">
        On behalf of the Office of the Director, we are
        pleased to formally welcome you to
        <strong>First Tech Academy.</strong>
    </p>

    <p style="
        font-size:15px;
        line-height:1.9;
        color:#344054;
        margin:0 0 18px;
    ">
        Congratulations on your successful admission.
        Your enrollment has been confirmed, and you
        are now eligible to begin your academic journey
        within your enrolled programme.
    </p>

    <p style="
        font-size:15px;
        line-height:1.9;
        color:#344054;
        margin:0;
    ">
        At First Tech Academy, we believe that technology
        education should extend beyond theory. Our approach
        emphasizes practical experience, meaningful
        understanding, innovation and the development of
        real-world technical competence.
    </p>

</td>
</tr>

<!-- Admission information -->

<tr>
<td class="content"
    style="padding:0 40px 32px;">

<table role="presentation"
       width="100%"
       cellpadding="0"
       cellspacing="0"
       style="
           border:1px solid #DED5C4;
           background:#FAF8F3;
           border-radius:8px;
       ">

<tr>
<td colspan="2"
    bgcolor="#F1EBDF"
    style="
        padding:18px 20px;
        border-bottom:1px solid #DED5C4;
    ">

    <div style="
        color:#96743D;
        font-size:10px;
        letter-spacing:2px;
        font-weight:bold;
    ">
        ACADEMIC RECORD
    </div>

    <div style="
        font-size:18px;
        font-weight:bold;
        color:#10254C;
        margin-top:6px;
    ">
        Your Admission Details
    </div>

</td>
</tr>

<tr>
<td style="padding:17px 20px;color:#667085;font-size:13px;">
    Student name
</td>
<td class="detail-value"
    align="right"
    style="padding:17px 20px;font-weight:bold;font-size:14px;">
    {name}
</td>
</tr>

<tr>
<td style="padding:14px 20px;color:#667085;font-size:13px;
           border-top:1px solid #E8E1D4;">
    Student number
</td>
<td class="detail-value"
    align="right"
    style="padding:14px 20px;font-weight:bold;font-size:14px;
           border-top:1px solid #E8E1D4;">
    {student_number}
</td>
</tr>

<tr>
<td style="padding:14px 20px;color:#667085;font-size:13px;
           border-top:1px solid #E8E1D4;">
    Academic programme
</td>
<td class="detail-value"
    align="right"
    style="padding:14px 20px;font-weight:bold;font-size:14px;
           border-top:1px solid #E8E1D4;">
    {programme}
</td>
</tr>

<tr>
<td style="padding:14px 20px;color:#667085;font-size:13px;
           border-top:1px solid #E8E1D4;">
    Learning mode
</td>
<td class="detail-value"
    align="right"
    style="padding:14px 20px;font-weight:bold;font-size:14px;
           border-top:1px solid #E8E1D4;">
    {mode}
</td>
</tr>

<tr>
<td style="padding:14px 20px;color:#667085;font-size:13px;
           border-top:1px solid #E8E1D4;">
    Admission number
</td>
<td class="detail-value"
    align="right"
    style="padding:14px 20px;font-weight:bold;font-size:12px;
           border-top:1px solid #E8E1D4;">
    {number}
</td>
</tr>

<tr>
<td style="padding:14px 20px;color:#667085;font-size:13px;
           border-top:1px solid #E8E1D4;">
    Letter issued
</td>
<td class="detail-value"
    align="right"
    style="padding:14px 20px;font-weight:bold;font-size:14px;
           border-top:1px solid #E8E1D4;">
    {admission_date}
</td>
</tr>

<tr>
<td style="padding:18px 20px;color:#667085;font-size:13px;
           border-top:1px solid #E8E1D4;">
    Enrollment status
</td>
<td align="right"
    style="padding:18px 20px;border-top:1px solid #E8E1D4;">

    <span style="
        display:inline-block;
        padding:7px 12px;
        background:#E8F3EC;
        color:#21643B;
        font-size:11px;
        font-weight:bold;
        border-radius:4px;
    ">
        CONFIRMED
    </span>

</td>
</tr>

</table>
</td>
</tr>

<!-- Official attachment -->

<tr>
<td class="content"
    style="padding:0 40px 32px;">

<table role="presentation"
       width="100%"
       cellpadding="0"
       cellspacing="0"
       bgcolor="#F3F5F8"
       style="border:1px solid #DFE5ED;border-radius:8px;">

<tr>
<td width="80"
    align="center"
    valign="middle"
    style="padding:20px 10px 20px 20px;">

    <img src="cid:academy_crest"
         alt="Academic crest"
         width="65"
         style="display:block;height:auto;">

</td>

<td style="padding:22px 20px 22px 8px;">

    <div style="
        color:#96743D;
        font-size:10px;
        font-weight:bold;
        letter-spacing:1.4px;
    ">
        OFFICIAL DOCUMENT ATTACHED
    </div>

    <div style="
        color:#10254C;
        font-size:17px;
        font-weight:bold;
        margin:8px 0;
    ">
        Your Admission Letter
    </div>

    <p style="
        color:#667085;
        font-size:13px;
        line-height:1.7;
        margin:0;
    ">
        Your officially authorized admission letter is
        attached to this email in PDF format. Please
        retain a copy for your academic records.
    </p>

    <div style="
        font-size:11px;
        color:#96743D;
        font-weight:bold;
        margin-top:12px;
    ">
        {number}.pdf
    </div>

</td>
</tr>
</table>

</td>
</tr>

<!-- Academic onboarding -->

<tr>
<td class="content"
    style="padding:0 40px 36px;">

    <h2 style="
        font-family:Georgia,Times New Roman,serif;
        font-size:25px;
        font-weight:normal;
        color:#10254C;
        margin:0 0 22px;
    ">
        Your next chapter
    </h2>

    <table role="presentation"
           width="100%"
           cellpadding="0"
           cellspacing="0">

        <tr>
            <td width="42" valign="top"
                style="padding-bottom:22px;">
                <span style="
                    display:inline-block;
                    background:#F1EBDF;
                    color:#96743D;
                    font-weight:bold;
                    padding:10px;
                    border-radius:4px;
                ">01</span>
            </td>
            <td style="padding:0 0 22px 10px;">
                <strong style="font-size:14px;">
                    Access your academy dashboard
                </strong>
                <p style="font-size:13px;line-height:1.7;
                          color:#667085;margin:5px 0 0;">
                    View your academic programme, enrollment
                    information and available learning resources.
                </p>
            </td>
        </tr>

        <tr>
            <td width="42" valign="top"
                style="padding-bottom:22px;">
                <span style="
                    display:inline-block;
                    background:#F1EBDF;
                    color:#96743D;
                    font-weight:bold;
                    padding:10px;
                    border-radius:4px;
                ">02</span>
            </td>
            <td style="padding:0 0 22px 10px;">
                <strong style="font-size:14px;">
                    Explore your learning environment
                </strong>
                <p style="font-size:13px;line-height:1.7;
                          color:#667085;margin:5px 0 0;">
                    Familiarize yourself with your curriculum,
                    lessons, practical laboratories and
                    academic assessments.
                </p>
            </td>
        </tr>

        <tr>
            <td width="42" valign="top">
                <span style="
                    display:inline-block;
                    background:#F1EBDF;
                    color:#96743D;
                    font-weight:bold;
                    padding:10px;
                    border-radius:4px;
                ">03</span>
            </td>
            <td style="padding-left:10px;">
                <strong style="font-size:14px;">
                    Begin your academic journey
                </strong>
                <p style="font-size:13px;line-height:1.7;
                          color:#667085;margin:5px 0 0;">
                    Learn consistently, participate actively
                    and develop the practical skills required
                    to progress through your programme.
                </p>
            </td>
        </tr>

    </table>

</td>
</tr>

<!-- Dashboard button -->

<tr>
<td align="center"
    class="content"
    style="padding:0 40px 40px;">

<table role="presentation"
       cellpadding="0"
       cellspacing="0"
       width="100%">

<tr>
<td align="center"
    bgcolor="#10254C"
    style="border-radius:6px;">

    <a class="cta"
       href="{url}"
       style="
           display:block;
           padding:19px 24px;
           color:#FFFFFF;
           font-size:15px;
           font-weight:bold;
           text-decoration:none;
           border:1px solid #10254C;
           border-radius:6px;
       ">
        Open Academy Dashboard &#8594;
    </a>

</td>
</tr>
</table>

<p style="
    font-size:11px;
    color:#98A2B3;
    line-height:1.6;
    margin:15px 0 0;
">
    Sign in using your registered academy account.
</p>

</td>
</tr>

<!-- Director closing -->

<tr>
<td class="content"
    style="
        padding:30px 40px 38px;
        border-top:1px solid #E7EBF0;
    ">

    <p style="
        font-size:15px;
        color:#344054;
        line-height:1.9;
        margin:0 0 20px;
    ">
        We look forward to supporting your growth,
        encouraging your curiosity and celebrating
        your achievements throughout your time with us.
    </p>

    <p style="
        font-family:Georgia,Times New Roman,serif;
        font-size:20px;
        color:#10254C;
        margin:0 0 24px;
    ">
        Welcome to First Tech Academy.
    </p>

    <div style="
        width:42px;
        height:3px;
        background:#C4A265;
        margin-bottom:15px;
    "></div>

    <div style="
        font-size:16px;
        font-weight:bold;
        color:#10254C;
    ">
        Office of the Director
    </div>

    <div style="
        font-size:13px;
        color:#96743D;
        margin-top:6px;
    ">
        First Tech Academy
    </div>

    <div style="
        font-size:11px;
        color:#98A2B3;
        margin-top:7px;
    ">
        Academic Administration
    </div>

</td>
</tr>

<!-- Important notice -->

<tr>
<td bgcolor="#F3F5F8"
    class="content"
    style="padding:24px 40px;">

    <div style="
        font-size:11px;
        font-weight:bold;
        color:#10254C;
        letter-spacing:1px;
        margin-bottom:10px;
    ">
        IMPORTANT INFORMATION
    </div>

    <p style="
        font-size:12px;
        line-height:1.8;
        color:#667085;
        margin:0;
    ">
        This notification confirms your admission and
        enrollment. It does not constitute a payment
        receipt or confirmation of full tuition settlement.
        All applicable academic, enrollment and financial
        policies remain in effect.
    </p>

</td>
</tr>

<tr>
<td height="3"
    bgcolor="#C4A265"
    style="height:3px;font-size:0;">
    &nbsp;
</td>
</tr>

<!-- Institutional footer -->

<tr>
<td align="center"
    bgcolor="#091831"
    style="padding:34px 28px;">

    <div style="
        color:#E1CCA5;
        font-size:16px;
        font-weight:bold;
        letter-spacing:1.5px;
    ">
        FIRST TECH ACADEMY
    </div>

    <p style="
        font-size:11px;
        color:#C4CDDA;
        line-height:1.8;
        margin:12px 0;
    ">
        Technology Education &bull;
        Practical Learning &bull;
        Innovation
    </p>

    <div style="
        height:1px;
        background:#34445E;
        margin:22px 0;
    "></div>

    <p style="
        font-size:11px;
        line-height:1.8;
        color:#9BA9BF;
        margin:0;
    ">
        This email was generated by the official
        First Tech Academy admissions system.
    </p>

    <p style="
        font-size:11px;
        color:#9BA9BF;
        margin:14px 0 0;
    ">
        &copy; {year} First Tech Academy.
        All rights reserved.
    </p>

</td>
</tr>

</table>
</td>
</tr>
</table>

</body>
</html>
"""

    text = f"""
FIRST TECH ACADEMY
OFFICE OF ADMISSIONS

OFFICIAL ADMISSION NOTIFICATION

Dear {snapshot["applicant_name"]},

Congratulations on your successful admission to
First Tech Academy.

Your enrollment has been officially confirmed.

ADMISSION DETAILS

Student name: {snapshot["applicant_name"]}
Student number: {snapshot.get("student_number", "")}
Programme: {snapshot["programme"]}
Learning mode: {app.learning_mode.replace("_", " ").title()}
Admission number: {doc.number}
Letter issued: {issued_at.strftime("%d %B %Y")}
Enrollment status: CONFIRMED

Your official admission letter is attached to this email.
Please retain a copy for your academic records.

YOUR NEXT STEPS

1. Access your academy dashboard.
2. Explore your learning environment.
3. Begin your academic journey.

Academy Dashboard:
{dashboard_url}

We look forward to supporting your growth and
celebrating your academic achievements.

Office of the Director
First Tech Academy

This notification is not a payment receipt or confirmation
of full tuition settlement. Applicable academic and
financial policies remain in effect.

Copyright {year} First Tech Academy.
All rights reserved.
""".strip()

    return {
        "subject": (
            "Official Admission Confirmation | First Tech Academy"
        ),
        "html": html,
        "text": text,
        "images": images,
    }
