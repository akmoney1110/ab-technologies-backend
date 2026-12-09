import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from learning.models import Course, CourseModule, Lesson, Enrollment

class Command(BaseCommand):
    help = 'Apply proposed V2 curriculum extensions to the exact V1 draft snapshot.'
    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
    @transaction.atomic
    def handle(self, *args, **opts):
        path = Path(__file__).resolve().parents[2] / 'curriculum_data/professional/upgrade_v2.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        if len(data) != 90 or len({c['slug'] for c in data}) != 90:
            raise CommandError('Invalid dataset')
        for c in data:
            course = Course.objects.select_for_update().get(slug=c['slug'])
            if course.pk != c['id'] or course.title != c['title'] or course.status != 'DRAFT' or Enrollment.objects.filter(course=course).exists():
                raise CommandError(f'Unsafe course state: {course.slug}')
            mods = list(CourseModule.objects.select_for_update().filter(course=course).order_by('order'))
            if len(mods) != len(c['modules']) or any(m.is_published for m in mods):
                raise CommandError(f'Module state differs from V1: {course.slug}')
            for m, old in zip(mods,c['modules']):
                if (m.pk,m.title,m.order,m.description) != (old['id'],old['title'],old['order'],old['description']):
                    raise CommandError(f'Module changed: {m.pk}')
                lessons=list(Lesson.objects.select_for_update().filter(module=m).order_by('order'))
                if len(lessons)!=len(old['lessons']): raise CommandError(f'Lesson count changed: {m.pk}')
                for l,s in zip(lessons,old['lessons']):
                    if (l.pk,l.title,l.order,l.description,l.duration_minutes)!=(s['id'],s['title'],s['order'],s['description'],s['duration_minutes']) or l.is_published or l.content or l.video_url or l.resource_file:
                        raise CommandError(f'Lesson changed or contains material: {l.pk}')
            if mods[-1].title != 'Capstone': raise CommandError('Expected final capstone')
            add=c['addition']; titles=add['lessons']; existing={l['title'].casefold() for m in c['modules'] for l in m['lessons']}
            if len(titles)!=5 or len(set(t.casefold() for t in titles))!=5 or any(t.casefold() in existing for t in titles):
                raise CommandError(f'Duplicate extension topic: {course.slug}')
            cap=mods[-1]; order=cap.order; cap.order+=1; cap.save(update_fields=['order','updated_at'])
            m=CourseModule(course=course,title=add['title'],description='Proposed V2 extension: '+ '; '.join(titles)+'.',order=order,is_published=False)
            m.full_clean(); m.save()
            for i,t in enumerate(titles,1):
                l=Lesson(module=m,title=t,description='Draft curriculum topic; detailed objectives and teaching materials pending.',lesson_type='ARTICLE',order=i,is_published=False)
                l.full_clean(); l.save()
            if course.pk==1:
                l=Lesson.objects.get(pk=24,module__course=course)
                l.title='API contract and integration validation'; l.description='Validate API request and response contracts and compatibility between services.'; l.save(update_fields=['title','description','updated_at'])
            self.stdout.write(f'{course.slug}: 1 module, 5 lessons added')
        if opts['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.SUCCESS('PASS: dry run; rolled back all changes.'))
        else:
            self.stdout.write(self.style.SUCCESS('PASS: 90 modules and 450 lessons added; existing IDs preserved.'))
