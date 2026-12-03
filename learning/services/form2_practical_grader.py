"""Server-side evidence grading for the 15 official Form 2 practical tasks.

Use only frozen private expected outcomes. Never expose them through student APIs.
This module computes marks; it does not write to the database.
"""
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError





def obj(v):
    return v if isinstance(v, dict) else {}


def arr(v):
    return v if isinstance(v, list) else []


def norm(v):
    return str(v if v is not None else '').strip().casefold()


def ident(v):
    return str(v.get('id', v.get('name', ''))) if isinstance(v, dict) else str(v)


def marks(checks, maximum):
    if not checks:
        raise ValidationError('The frozen marking rubric contains no criteria.')
    result = Decimal(str(maximum)) * Decimal(sum(bool(c) for c in checks)) / Decimal(len(checks))
    return result.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


class Form2PracticalGrader:
    ENGINES = {
        'form2_internet': {'browser_navigation', 'web_search', 'network_connection', 'file_transfer', 'cloud_storage'},
        'form2_communication': {'professional_email', 'video_meeting', 'team_messaging', 'document_sharing', 'collaborative_document'},
        'form2_safety': {'account_security', 'phishing_investigation', 'threat_response', 'privacy_configuration', 'backup_restore'},
    }

    @classmethod
    def grade_task(cls, *, engine, activity, expected, state, maximum=10):
        if engine not in cls.ENGINES or activity not in cls.ENGINES[engine]:
            raise ValidationError(f'Unsupported Form 2 practical activity: {engine}/{activity}')
        if not isinstance(expected, dict) or not expected:
            raise ValidationError(f'Missing private marking rubric for {activity}.')
        v, r = obj(state), expected
        checks = []
        if activity == 'browser_navigation':
            visits = [obj(x) for x in arr(v.get('visited'))]
            checks = [any(norm(x.get('url')) == norm(r['target_url']) for x in visits),
                      any(norm(x.get('matched_site_id')) == norm(r['target_site_id']) for x in visits)]
        elif activity == 'web_search':
            searches = [norm(x) for x in arr(v.get('searches'))]
            keywords = [norm(x) for x in r['topic_keywords']]
            checks = [any(all(k in s for k in keywords) for s in searches),
                      str(r['required_result_id']) in [str(x) for x in arr(v.get('selected_result_ids'))]]
        elif activity == 'network_connection':
            target = str(r['required_network_id'])
            checks = [str(v.get('connected_network_id')) == target,
                      any(obj(a).get('type') == 'connect' and str(obj(a).get('network_id')) == target for a in arr(v.get('actions')))]
        elif activity == 'file_transfer':
            actions = [obj(x) for x in arr(v.get('actions'))]
            checks = [any(a.get('type') == req['type'] and str(a.get('file_id')) == str(req['file_id']) for a in actions)
                      for req in r['required_actions']]
        elif activity == 'cloud_storage':
            folders = [obj(x) for x in arr(v.get('folders'))]
            matching = [str(x.get('id')) for x in folders if norm(x.get('name')) == norm(r['folder_name'])]
            checks = [bool(matching), str(obj(v.get('file_locations')).get(str(r['file_id']))) in matching]
        elif activity == 'professional_email':
            sent = [obj(x) for x in arr(v.get('sent'))]
            to = norm(r['recipient']); subject = norm(r['subject']); attachment = str(r['required_attachment_id'])
            checks = [any(norm(x.get('to')) == to for x in sent),
                      any(norm(x.get('subject')) == subject for x in sent),
                      any(attachment in [str(a) for a in arr(x.get('attachments'))] for x in sent),
                      any(len(str(x.get('body', '')).strip()) >= 35 and not any(z in norm(x.get('body')) for z in ('idiot', 'stupid', 'shut up')) for x in sent)]
        elif activity == 'video_meeting':
            actions = [obj(x) for x in arr(v.get('actions'))]
            checks = [any(a.get('type') == t for a in actions) for t in r['required_actions']]
            checks.append(any(a.get('type') == 'toggle_microphone' and a.get('muted') is True for a in actions))
            # Student must have left after joining; the final state is not a substitute for the action log.
            checks.append(v.get('joined') is False)
        elif activity == 'team_messaging':
            messages = [norm(obj(x).get('text')) for x in arr(v.get('sent_messages'))]
            checks = [any(word in m for m in messages) for word in r['required_meaning']]
            checks.append(any(all(word in m for word in r['required_meaning']) for m in messages))
        elif activity == 'document_sharing':
            file_id = str(r['file_id']); permission = str(r['permission'])
            actions = [obj(x) for x in arr(v.get('actions'))]
            checks = [obj(v.get('permissions')).get(file_id) == permission,
                      any(a.get('type') == 'permission_change' and str(a.get('file_id')) == file_id and a.get('permission') == permission for a in actions)]
        elif activity == 'collaborative_document':
            saved = [obj(x) for x in arr(v.get('saved_versions'))]
            required = norm(r['required_text'])
            checks = [required in norm(v.get('content')),
                      any(required in norm(x.get('content')) for x in saved),
                      bool(saved) if r['must_save_version'] else True]
        elif activity == 'account_security':
            p = obj(v.get('password_policy_evidence'))
            checks = [v.get('password_updated') is True, int(p.get('length') or 0) >= int(r['min_length'])]
            checks += [p.get(field) is True for field in ('has_upper', 'has_lower', 'has_digit', 'has_symbol') if r.get({'has_upper':'upper','has_lower':'lower','has_digit':'digit','has_symbol':'symbol'}[field])]
            checks.append(v.get('two_factor_enabled') is r['two_factor_enabled'])
        elif activity in {'phishing_investigation', 'threat_response'}:
            decisions = obj(v.get('decisions'))
            checks = [decisions.get(k) == answer for k, answer in r['decisions'].items()]
        elif activity == 'privacy_configuration':
            settings = obj(v.get('settings'))
            checks = [settings.get(k) is answer for k, answer in r['settings'].items()]
        elif activity == 'backup_restore':
            file_id = str(r['file_id'])
            actions = [obj(x) for x in arr(v.get('actions')) if str(obj(x).get('file_id')) == file_id]
            types = [x.get('type') for x in actions]
            checks = [file_id in [str(x) for x in arr(v.get('backups'))],
                      all(t in types for t in r['required_actions'])]
            if 'backup' in types and 'restore' in types:
                checks.append(types.index('backup') < types.index('restore'))
            else:
                checks.append(False)
        return marks(checks, maximum)

    @classmethod
    def grade_exam(cls, frozen_tasks, workspace):
        if not isinstance(frozen_tasks, list) or len(frozen_tasks) != 5:
            raise ValidationError('Expected exactly five frozen Form 2 practical tasks.')
        if not isinstance(workspace, dict):
            raise ValidationError('Invalid practical workspace.')
        results = {}
        total_max = Decimal('0')
        for task in frozen_tasks:
            if not isinstance(task, dict):
                raise ValidationError('Malformed frozen practical task.')
            task_id = str(task['task_id'])
            if task_id in results:
                raise ValidationError('Duplicate frozen task ID.')
            config = obj(task.get('configuration'))
            student = obj(config.get('student'))
            activity = student.get('activity') or config.get('activity')
            expected = task.get('expected_outcome')
            if not isinstance(expected, dict) or not expected:
                raise ValidationError(f'Missing frozen private expected outcome for task {task_id}.')
            maximum = Decimal(str(task['max_marks']))
            if maximum <= 0:
                raise ValidationError('Invalid frozen maximum marks.')
            total_max += maximum
            results[task_id] = cls.grade_task(
                engine=task['engine'], activity=activity, expected=expected,
                state=workspace.get(task_id, {}), maximum=maximum,
            )
        if total_max != Decimal('50'):
            raise ValidationError('Form 2 practical maximum must equal 50.')
        return results, sum(results.values(), Decimal('0'))
