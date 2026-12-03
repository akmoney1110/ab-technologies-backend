"""Private deterministic rubric; never send to candidate during attempt."""
import re

def grade(s):
    m=s['sent'] or {}; body=m.get('body','').casefold(); norm=lambda x:' '.join(x.casefold().split())
    share=s['sharing'].get('Team Report.pdf',{})
    groups=[
      [s['network']=='Academy Secure','https://library.example/' in s['visited'],{'internet','safety'}<=set(re.findall(r'\w+',s['query'].casefold())), 'Internet Guide.pdf' in s['downloads'],'https://library.example/internet' in s['bookmarks']],
      [norm(m.get('to',''))=='tutor@academy.example',norm(m.get('subject',''))=='project report',bool(re.search(r'\b(dear|hello|hi)\b',body) and 'please find attached my project report' in norm(body) and re.search(r'\b(regards|sincerely|thank you|best wishes)\b',body)), 'Team Report.pdf' in m.get('attachments',[]),s['sent'] is not None],
      ['Coursework' in s['folders'],'Team Report.pdf' in s['cloud'],s['cloud'].get('Team Report.pdf')=='Coursework','partner@academy.example' in share,share=={'partner@academy.example':'Viewer'}],
      [s['meeting']=='project-301',s['meeting']=='project-301' and not s['mic'],s['meeting']=='project-301' and not s['camera'],s['meeting']=='project-301' and any(norm(x)=='ready for the meeting' for x in s['chat']),s['meeting']=='project-301' and s['hand']],
      [s['password_set'],s['two_factor'],set(s['reported'])=={'account-alert'},s['visibility']=='Private','Team Report.pdf' in s['backups']]
    ]
    scores=[4*sum(map(bool,g)) for g in groups]; return sum(scores),scores
