from decimal import Decimal
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.http import FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from learning.models import (
    AcademicEnrollment, AcademicAssessment, AcademicAssessmentAttempt,
    AcademicTerm, AcademicTermResult, AcademicFormResult, AcademicFormExamResult,
    AcademicLevel, AcademicProgression, AcademicCertificate, AcademicTranscript,
    SchoolProfile, SchoolMembership, AcademicFormCycle,
)
from learning.services.term_results import TermResultService
from learning.services.grading import round_marks
from learning.services.grading_policy import AcademicGradingPolicy as Policy


def marks(value):
    return None if value is None else str(round_marks(value))


def stamp(value):
    return value.isoformat() if value else None


def level_data(level):
    return {'id': str(level.pk), 'name': level.name} if level else None


def attempt_data(attempt):
    if not attempt:
        return None
    graded = attempt.status == AcademicAssessmentAttempt.Status.GRADED
    return {
        'id': str(attempt.pk), 'number': attempt.attempt_number,
        'status': attempt.status, 'raw_score': marks(attempt.score) if graded else None,
        'raw_maximum': marks(attempt.raw_maximum_marks),
        'score': marks(attempt.normalized_score) if graded else None,
        'maximum': marks(attempt.normalized_maximum_marks),
        'percentage': marks(attempt.percentage) if graded else None,
        'graded_at': stamp(attempt.graded_at),
    }


def examination_action(enrollment, assessment, finalized=False, eligible=False, detail="", form=None, cycle=None):
    if not assessment:
        return {"id": None, "status": "NOT_CONFIGURED", "eligible": False,
                "can_resume": False, "detail": "Examination not configured."}
    from datetime import timedelta
    now = timezone.now()
    attempts = AcademicAssessmentAttempt.objects.filter(
        enrollment=enrollment, assessment=assessment, form_cycle=cycle
    )
    active = attempts.filter(status="IN_PROGRESS").order_by("-attempt_number").first()
    pending = attempts.filter(status="SUBMITTED").exists()
    used = attempts.exclude(status="CANCELLED").count()
    limit = None if assessment.scope == "FORM" else assessment.max_attempts
    remaining = None if limit is None else max(0, limit-used)
    available = bool(assessment.is_published and
        (not assessment.available_from or assessment.available_from <= now) and
        (not assessment.available_until or assessment.available_until > now))
    deadline = None
    if active:
        deadline = active.expires_at
        if not deadline and assessment.time_limit_minutes:
            deadline = active.started_at + timedelta(minutes=assessment.time_limit_minutes)
        if assessment.available_until:
            deadline = min(deadline, assessment.available_until) if deadline else assessment.available_until
    expired = bool(active and deadline and deadline <= now)
    state, start, resume = "LOCKED", False, False
    if finalized or (form and form.passed):
        state, detail = "COMPLETED", "Official result finalized."
    elif enrollment.status not in ("ENROLLED", "IN_PROGRESS"):
        state, detail = "ENROLLMENT_INACTIVE", "Enrollment is not active."
    elif pending:
        state, detail = "AWAITING_GRADING", "Submitted; awaiting teacher grading."
    elif not available:
        state, detail = "UNAVAILABLE", "Examination is unpublished or outside its availability window."
    elif form and form.next_resit_at and form.next_resit_at > now:
        state, detail = "RESIT_REQUIRED", "The 14-day resit waiting period is active."
    elif active and not expired:
        resume = not form or (form.status == "EXAM_IN_PROGRESS" and form.final_examination_attempt_id == active.pk)
        state, detail = ("IN_PROGRESS", "Resume your active attempt.") if resume else ("LOCKED", "Attempt requires academic review.")
    elif expired:
        # Start endpoint performs authoritative expiration and cooldown processing.
        state, detail = "ATTEMPT_EXPIRED", "Attempt expired. Open to let the server check your next available attempt."
        start = True
    elif remaining == 0:
        state, detail = "ATTEMPT_LIMIT_REACHED", "No attempts remain."
    elif eligible and assessment.questions.filter(is_active=True).exists():
        state, detail, start = "AVAILABLE", "Ready to start.", True
    elif eligible:
        state, detail = "NOT_CONFIGURED", "Questions have not been configured."
    return {"id": str(assessment.pk), "title": assessment.title, "scope": assessment.scope,
            "assessment_type": assessment.assessment_type, "status": state, "eligible": start,
            "can_resume": resume, "detail": detail, "maximum_marks": marks(assessment.total_marks),
            "time_limit_minutes": assessment.time_limit_minutes, "attempts_remaining": remaining,
            "available_from": stamp(assessment.available_from), "available_until": stamp(assessment.available_until),
            "latest_attempt": attempt_data(attempts.order_by("-attempt_number").first())}


class StudentAcademicPerformanceAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, enrollment_id):
        if getattr(request.user, 'role', None) != 'STUDENT':
            return Response({'detail': 'Student accounts only.'}, status=403)
        school = get_object_or_404(SchoolProfile, is_abtechbridge_school=True)
        if not SchoolMembership.objects.filter(
            organization_id=school.organization_id, user=request.user,
            role=SchoolMembership.Role.STUDENT, is_active=True,
        ).exists():
            return Response({'detail': 'Active Academy membership required.'}, status=403)
        enrollment = get_object_or_404(
            AcademicEnrollment.objects.select_related('level__programme', 'curriculum'),
            pk=enrollment_id, student=request.user, organization_id=school.organization_id,
        )
        # An active enrollment needs a current ACTIVE cycle. A completed
        # enrollment intentionally has no current cycle: read its latest
        # terminal cycle without reopening or modifying historical records.
        is_completed_enrollment = (
            enrollment.status == AcademicEnrollment.Status.COMPLETED
        )
        cycles = AcademicFormCycle.objects.filter(enrollment=enrollment)
        if is_completed_enrollment:
            cycle = (
                cycles.filter(status=AcademicFormCycle.Status.PASSED)
                .order_by('-number', '-pk')
                .first()
            )
        else:
            cycle = (
                cycles.filter(
                    is_current=True,
                    status=AcademicFormCycle.Status.ACTIVE,
                )
                .order_by('-number', '-pk')
                .first()
            )
        if cycle is None:
            return Response(
                {
                    'detail': 'No valid Form cycle exists for this enrollment.',
                    'code': 'FORM_CYCLE_UNAVAILABLE',
                    'enrollment_id': str(enrollment.pk),
                },
                status=status.HTTP_409_CONFLICT,
            )
        read_only = is_completed_enrollment
        terms = AcademicTerm.objects.filter(curriculum_id=enrollment.curriculum_id,
            level_id=enrollment.level_id, term_number__in=Policy.REQUIRED_TERMS).order_by('term_number')
        saved = {r.term_id: r for r in AcademicTermResult.objects.filter(enrollment=enrollment, form_cycle=cycle)}
        term_rows, assessment_rows = [], []
        for term in terms:
            result = saved.get(term.pk)
            finalized = bool(result and result.is_finalized)
            inspection = TermResultService.inspect_term(enrollment, term)
            selected = {
                key: attempt for key, attempt in inspection['selected_attempts'].items()
                if attempt is not None and attempt.form_cycle_id == cycle.pk
            }
            # For finalized terms use the official selected-attempt snapshot, not later attempts.
            frozen = (result.academic_snapshot or {}).get('selected_attempts', []) if finalized else []
            frozen_ids = {str(row['assessment_id']): row for row in frozen if 'assessment_id' in row}
            frozen_attempt_ids = [row['attempt_id'] for row in frozen if row.get('attempt_id')]
            frozen_attempts = {str(a.pk): a for a in AcademicAssessmentAttempt.objects.filter(
                enrollment=enrollment, form_cycle=cycle, pk__in=frozen_attempt_ids)}
            for assessment in inspection['required_assessments']:
                state = inspection['assessment_states'][assessment.pk]
                if isinstance(state, dict):
                    state = state.get('status', 'NOT_COMPLETED')
                attempt = selected.get(assessment.pk)
                if attempt is None and state == 'GRADED':
                    state = 'NOT_COMPLETED'
                if finalized:
                    row = frozen_ids.get(str(assessment.pk), {})
                    attempt = frozen_attempts.get(str(row.get('attempt_id')))
                    state = 'GRADED' if attempt else 'HISTORICAL_RECORD_UNAVAILABLE'
                assessment_rows.append({
                    'id': str(assessment.pk), 'title': assessment.title,
                    'scope': assessment.scope, 'assessment_type': assessment.assessment_type, 'term_number': term.term_number,
                    'action': examination_action(enrollment, assessment, finalized=finalized, eligible=True, cycle=cycle) if assessment.assessment_type == 'MID_TERM' and assessment.scope == 'LESSON' else None,
                    'subject': assessment.subject.name, 'status': state,
                    'counts_towards_grade': assessment.counts_towards_grade,
                    'attempt': attempt_data(attempt),
                    'maximum': marks(assessment.total_marks),
                })
            term_gate = (
                {'eligible': False, 'detail': 'Term result finalized.'}
                if finalized and read_only
                else TermResultService.check_term_exam_eligibility(
                    enrollment=enrollment, term=term
                )
            )
            term_rows.append({
                'examination': examination_action(enrollment, inspection['term_examination'], finalized=finalized, eligible=term_gate.get('eligible', False), detail=term_gate.get('detail', 'Complete required normal assessments.'), cycle=cycle),
                'id': str(term.pk), 'number': term.term_number, 'name': str(term),
                'status': result.status if result else 'PENDING', 'finalized': finalized,
                'required': result.required_assessments if finalized else inspection['required_count'],
                'graded': result.graded_assessments if finalized else inspection['graded_count'],
                'completed': result.completed_assessments if finalized else inspection['completed_count'],
                'ca': marks(result.continuous_assessment_score) if result else None,
                'exam': marks(result.examination_score) if finalized or (result and inspection['term_examination'] and selected.get(inspection['term_examination'].pk)) else None,
                'total': marks(result.total_score) if finalized else None,
                'grade': result.grade_letter if finalized else None,
                'finalized_at': stamp(result.finalized_at) if result else None,
                'configuration_issues': len(inspection['configuration_errors']) + len(inspection['missing_lessons']) if not finalized else 0,
            })
        form = AcademicFormResult.objects.filter(enrollment=enrollment).select_related('next_level','final_examination').first()
        # The Form summary is enrollment-scoped, not directly cycle-linked.
        # Its recorded cycle ID, when present, must match the displayed cycle.
        if form and str((form.academic_snapshot or {}).get('active_form_cycle_id', '')) not in ('', str(cycle.pk)):
            return Response({'detail': 'Form summary belongs to a different cycle. Administrator review required.'}, status=409)
        now = timezone.now()
        active = enrollment.status in ('ENROLLED', 'IN_PROGRESS')
        completed_terms = sum(t['finalized'] for t in term_rows)
        exam = form.final_examination if form else None
        if not exam:
            configured = list(AcademicAssessment.objects.filter(subject__term__level_id=enrollment.level_id, subject__term__curriculum_id=enrollment.curriculum_id, subject__term__term_number=3, scope='FORM')[:2])
            exam = configured[0] if len(configured) == 1 else None
        available = bool(exam and exam.is_published and (not exam.available_from or exam.available_from <= now) and (not exam.available_until or exam.available_until > now))
        cooldown = bool(form and form.next_resit_at and form.next_resit_at > now)
        eligible = bool(active and form and not form.passed and completed_terms == 3 and form.all_requirements_met and available and not cooldown and form.status in ('EXAM_ELIGIBLE','RESIT_REQUIRED'))
        current_form_graded = AcademicAssessmentAttempt.objects.filter(
            enrollment=enrollment, form_cycle=cycle, assessment__scope='FORM',
            status=AcademicAssessmentAttempt.Status.GRADED,
        ).exists()
        history = []
        if form:
            history = [{'number': h.attempt_number, 'is_resit': h.is_resit,
                'ca': marks(h.continuous_assessment_score), 'exam': marks(h.examination_score),
                'total': marks(h.overall_score), 'outcome': h.outcome, 'grade': h.grade_letter,
                'graded_at': stamp(h.graded_at), 'resit_available_at': stamp(h.resit_available_at)}
                for h in AcademicFormExamResult.objects.filter(form_result=form).order_by('-graded_at', '-pk')]
        progression = AcademicProgression.objects.filter(from_enrollment=enrollment).first()
        levels = AcademicLevel.objects.filter(programme_id=enrollment.level.programme_id, is_active=True).order_by('order','pk')
        passed_levels = set(AcademicFormResult.objects.filter(enrollment__student=request.user,
            enrollment__organization_id=school.organization_id, enrollment__curriculum_id=enrollment.curriculum_id,
            enrollment__level__programme_id=enrollment.level.programme_id, passed=True, status='PASSED').values_list('enrollment__level_id', flat=True))
        roadmap = []
        for level in levels:
            state = 'LOCKED'
            if level.pk in passed_levels: state = 'COMPLETED'
            elif level.pk == enrollment.level_id: state = 'CURRENT'
            elif form and form.passed and form.promotion_unlocked and form.next_level_id == level.pk and progression and progression.decision == 'PROMOTED' and not progression.is_accepted: state = 'UNLOCKED'
            roadmap.append({**level_data(level), 'status': state})
        certificates = AcademicCertificate.objects.filter(enrollment__student=request.user,
            enrollment__organization_id=school.organization_id, enrollment__level__programme_id=enrollment.level.programme_id,
            enrollment__curriculum_id=enrollment.curriculum_id, is_valid=True).select_related('enrollment__level')
        transcripts = AcademicTranscript.objects.filter(organization=school, student=request.user, is_valid=True,
            programme_id=enrollment.level.programme_id).select_related('enrollment__level')
        documents = [{'id': str(c.pk), 'kind': 'CERTIFICATE', 'title': f'{c.enrollment.level.name} Certificate',
            'number': c.certificate_number, 'verification_code': c.verification_code, 'issued_at': stamp(c.issued_at),
            'file_ready': bool(c.certificate_file)} for c in certificates]
        documents += [{'id': str(t.pk), 'kind': 'TRANSCRIPT', 'title': f'{t.enrollment.level.name} Transcript' if t.enrollment_id else 'Cumulative Transcript',
            'number': t.transcript_number, 'verification_code': t.verification_code, 'issued_at': stamp(t.issued_at),
            'file_ready': bool(t.file)} for t in transcripts]
        lesson_scores = [Decimal(a['attempt']['score']) for a in assessment_rows if a['scope']=='LESSON' and a['counts_towards_grade'] and a['attempt'] and a['attempt']['score'] is not None]
        response = Response({
            'enrollment_id': str(enrollment.pk), 'form_cycle_id': str(cycle.pk),
            'read_only': read_only,
            'specialization_required': bool(
                read_only and enrollment.level.code in ('FORM-3', 'FORM_3')
                and form and form.passed
                and not AcademicProgression.objects.filter(
                    from_enrollment=enrollment, is_accepted=True
                ).exists()
            ),
            'form_cycle': {
                'id': str(cycle.pk), 'number': cycle.number,
                'status': cycle.status, 'is_current': cycle.is_current,
            },
            'form_cycle_number': cycle.number, 'server_time': stamp(now),
            'level': level_data(enrollment.level), 'programme': enrollment.level.programme.name,
            'summary': {'required': sum(t['required'] for t in term_rows), 'graded': sum(t['graded'] for t in term_rows),
                'completed_terms': completed_terms, 'required_terms': len(Policy.REQUIRED_TERMS),
                'lesson_average': marks(sum(lesson_scores, Decimal(0))/len(lesson_scores)) if lesson_scores else None},
            'terms': term_rows, 'assessments': assessment_rows,
            'form': {'status': form.status if form else 'IN_PROGRESS', 'passed': bool(form and form.passed),
                'ca': marks(form.continuous_assessment_score) if form and (form.academic_snapshot or {}).get('term_scores_frozen') else None,
                'exam': marks(form.final_examination_score) if form and form.overall_score is not None and (current_form_graded or read_only) else None,
                'total': marks(form.overall_score) if form and (current_form_graded or read_only) else None, 'grade': form.grade_letter if form and form.overall_score is not None and (current_form_graded or read_only) else None,
                'passing_score': marks(Policy.PROMOTION_PASS_MARK), 'eligible': eligible,
                'exam_available': available, 'exam_id': str(exam.pk) if exam else None,
                'examination': examination_action(enrollment, exam, eligible=eligible, detail='Complete and finalize all three terms.', form=form, cycle=cycle),
                'next_resit_at': stamp(form.next_resit_at) if form else None, 'resit_locked': cooldown,
                'failed_attempts': form.failed_attempts if form else 0,
                'promotion_unlocked': bool(form and form.passed and form.promotion_unlocked),
                'next_level': level_data(form.next_level) if form else None,
                'programme_completed': bool(form and form.passed and form.programme_completed),
                'promotion_accepted': bool(progression and progression.is_accepted),
                'history': history},
            'roadmap': roadmap, 'documents': documents,
        })
        response['Cache-Control'] = 'private, no-store'
        return response


class StudentAcademicDocumentDownloadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, kind, document_id):
        if getattr(request.user, 'role', None) != 'STUDENT':
            return Response({'detail': 'Student accounts only.'}, status=403)
        school = get_object_or_404(SchoolProfile, is_abtechbridge_school=True)
        if not SchoolMembership.objects.filter(organization_id=school.organization_id,
            user=request.user, role=SchoolMembership.Role.STUDENT, is_active=True).exists():
            return Response({'detail': 'Active Academy membership required.'}, status=403)
        if kind == 'certificate':
            record = get_object_or_404(AcademicCertificate, pk=document_id,
                enrollment__student=request.user, enrollment__organization_id=school.organization_id, is_valid=True)
            file = record.certificate_file
        elif kind == 'transcript':
            record = get_object_or_404(AcademicTranscript, pk=document_id,
                student=request.user, organization=school, is_valid=True)
            file = record.file
        else:
            raise Http404
        if not file:
            raise Http404('Document file has not been generated.')
        try:
            handle = file.open('rb')
        except (FileNotFoundError, OSError):
            raise Http404('Document file is unavailable.')
        response = FileResponse(handle, as_attachment=True, filename=file.name.rsplit('/', 1)[-1])
        response['Cache-Control'] = 'private, no-store'
        return response
