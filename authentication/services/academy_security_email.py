import mailchimp_transactional as Mailchimp
from django.conf import settings

def send_login_code(user,code):
    message={'from_email':settings.MAILCHIMP_FROM_EMAIL,'from_name':'First Tech Academy','subject':'Your Academy sign-in code','to':[{'email':user.email,'type':'to'}],'text':f'Your sign-in code is {code}. Valid for five minutes. Never share it.','html':f'<div style="font-family:Arial;color:#10254C;max-width:600px;margin:auto"><h1 style="background:#10254C;color:white;padding:24px;border-bottom:4px solid #C4A265">First Tech Academy</h1><h2>Secure sign-in</h2><p>Your verification code:</p><p style="font-size:36px;letter-spacing:8px;background:#F3F5F8;padding:24px">{code}</p><p>Valid for five minutes. Never share this code. If you did not request it, ignore this email.</p></div>','track_opens':False,'track_clicks':False}
    result=Mailchimp.Client(settings.MAILCHIMP_API_KEY).messages.send({'message':message})
    if not result or result[0].get('status') not in ('sent','queued','scheduled'): raise RuntimeError('Delivery rejected')
