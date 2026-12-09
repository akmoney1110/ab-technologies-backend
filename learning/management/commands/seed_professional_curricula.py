import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify
from learning.models import Course, CourseModule, Lesson, Enrollment
from learning.professional_admission_models import ProfessionalAdmissionPolicy

class Command(BaseCommand):
    help = 'Validate and seed the 90 draft professional curriculum outlines.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(__file__).resolve().parents[2] / 'curriculum_data/professional/curricula.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        expected = {f'{prefix}-{i:03}' for prefix in ('SW','HW','NW') for i in range(1,31)}
        if len(data) != 90 or {c['code'] for c in data} != expected:
            raise CommandError('Invalid programme catalogue.')
        counts = {'modules_created':0,'lessons_created':0,'modules_verified':0,'lessons_verified':0}
        categories = {'SW':'software-and-digital-technology','HW':'hardware-and-electronic-technology','NW':'networking-and-communication-technology'}
        for item in data:
            code = item['code']
            slug = f"{code.lower()}-{slugify(item['title'])}"
            course = Course.objects.select_for_update().filter(slug=slug, title=item['title'], category__slug=categories[code[:2]]).first()
            if not course or course.status != 'DRAFT' or Enrollment.objects.filter(course=course).exists():
                raise CommandError(f'{code}: missing course, not draft, or existing enrollment.')
            policy = ProfessionalAdmissionPolicy.objects.select_for_update().filter(course=course, organization_id=1, is_open=False).first()
            if not policy:
                raise CommandError(f'{code}: closed academy admission policy required.')
            modules = item['modules']
            if not modules or modules[-1]['title'] != 'Capstone' or len({m['title'].casefold() for m in modules}) != len(modules):
                raise CommandError(f'{code}: invalid modules.')
            if course.modules.exclude(order__in=range(1,len(modules)+1)).exists():
                raise CommandError(f'{code}: unexpected existing module; no changes committed.')
            for order, spec in enumerate(modules,1):
                topics = spec['lessons']
                if not topics or any(not t.strip() or len(t)>255 for t in topics) or len({t.casefold() for t in topics}) != len(topics):
                    raise CommandError(f'{code}: invalid lesson topics.')
                title = spec['title']
                description = 'Curriculum scope: ' + '; '.join(topics) + '.'
                module = CourseModule.objects.filter(course=course,order=order).first()
                if module is None:
                    module = CourseModule(course=course,order=order,title=title,description=description,is_published=False)
                    module.full_clean(); module.save(); counts['modules_created']+=1
                elif module.title != title or module.is_published:
                    raise CommandError(f'{code}: existing module conflict at {order}.')
                if module.lessons.exclude(order__in=range(1,len(topics)+1)).exists():
                    raise CommandError(f'{code}: unexpected existing lesson.')
                counts['modules_verified']+=1
                for n, topic in enumerate(topics,1):
                    lesson = Lesson.objects.filter(module=module,order=n).first()
                    if lesson is None:
                        lesson = Lesson(module=module,order=n,title=topic[0].upper()+topic[1:],description=f'Planned topic in {item["title"]}: {topic}.',lesson_type='ARTICLE',content='',duration_minutes=0,is_published=False,is_free_preview=False)
                        lesson.full_clean(); lesson.save(); counts['lessons_created']+=1
                    elif lesson.title != topic[0].upper()+topic[1:] or lesson.is_published or lesson.is_free_preview:
                        raise CommandError(f'{code}: existing lesson conflict at {order}/{n}.')
                    counts['lessons_verified']+=1
            self.stdout.write(f'{code} | {course.title} | {len(modules)} modules | {sum(len(m["lessons"]) for m in modules)} lessons')
        for key,value in counts.items(): self.stdout.write(f'{key}: {value}')
        if options['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write('PASS: dry run; all database changes rolled back.')
        else:
            self.stdout.write('PASS: 90 draft curriculum outlines initialized.')
