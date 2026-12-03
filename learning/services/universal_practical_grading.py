"""Trusted practical grading dispatcher. No database writes."""
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from .form1_practical_grader import Form1PracticalGrader
from .form2_practical_grader import Form2PracticalGrader
from .form3_practical_grader import Form3PracticalGrader
from .form4.form4_unified_grader import Form4PracticalGrader

class UniversalPracticalGradingService:
    GRADERS = {
        # FORM1_SERVER_GRADING_V1
        **{
            engine: Form1PracticalGrader
            for engine in Form1PracticalGrader.ENGINES
        },
        **{engine: Form2PracticalGrader for engine in Form2PracticalGrader.ENGINES},
        **{engine: Form3PracticalGrader for engine in Form3PracticalGrader.ENGINES},
        **{
        engine: Form4PracticalGrader
        for engine in Form4PracticalGrader.ENGINES
    },
    }

    @classmethod
    def supports(cls, engine):
        return isinstance(engine, str) and engine in cls.GRADERS

    @classmethod
    def grade_exam(cls, *, engine, frozen_tasks, workspace):
        if not cls.supports(engine):
            raise ValidationError('No trusted automatic practical grader is registered for this engine.')
        if not isinstance(frozen_tasks, list) or len(frozen_tasks) != 5:
            raise ValidationError('Exactly five frozen tasks are required.')
        if not isinstance(workspace, dict):
            raise ValidationError('Invalid practical workspace evidence.')
        try:
            maximums = {}
            for task in frozen_tasks:
                expected_engine = (
                    'form1_practical'
                    if engine in Form1PracticalGrader.ENGINES
                    else engine
                )
                if not isinstance(task, dict) or task.get('engine') != expected_engine:
                    raise ValidationError('Frozen tasks do not match the exam engine.')
                task_id = task['task_id']
                if not isinstance(task_id, (str, int)) or isinstance(task_id, bool):
                    raise ValidationError('Invalid frozen task ID.')
                task_id = str(task_id)
                if not task_id or task_id in maximums:
                    raise ValidationError('Duplicate or missing frozen task ID.')
                maximum = Decimal(str(task['max_marks']))
                if not maximum.is_finite() or maximum <= 0:
                    raise ValidationError('Invalid frozen maximum marks.')
                maximums[task_id] = maximum
            if sum(maximums.values(), Decimal('0')) != Decimal('50'):
                raise ValidationError('Practical maximum must equal 50 marks.')
            marks, total = cls.GRADERS[engine].grade_exam(frozen_tasks, workspace)
            if not isinstance(marks, dict) or set(marks) != set(maximums):
                raise ValidationError('Incomplete practical grading result.')
            checked = Decimal('0')
            for task_id, raw in marks.items():
                mark = Decimal(str(raw))
                if not mark.is_finite() or not (0 <= mark <= maximums[task_id]):
                    raise ValidationError('Out-of-range practical task mark.')
                checked += mark
            total = Decimal(str(total))
            if not total.is_finite() or total != checked:
                raise ValidationError('Inconsistent practical examination total.')
            return marks, total
        except (InvalidOperation, TypeError, ValueError, KeyError, OverflowError) as exc:
            raise ValidationError('Malformed frozen practical grading data.') from exc
