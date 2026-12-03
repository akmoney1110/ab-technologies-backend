"""Fail-closed private examiner fixtures for Form 4 structured practical exams.

Store private fixtures outside the web/static/media tree. This module never
creates answer keys or approves draft tasks automatically.
"""
import hashlib
import json
import os
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from .form4_grading import ENGINE_KINDS, validate_private_fixture, Form4GradingError


def snapshot_digest(engine, frozen_tasks):
    """Bind approved marking to the *entire* frozen task snapshot."""
    if not isinstance(engine, str) or not isinstance(frozen_tasks, list):
        raise ValueError('Invalid frozen exam')
    data = json.dumps({'engine': engine, 'tasks': frozen_tasks}, sort_keys=True,
                      separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def load_fixture(engine, frozen_tasks):
    """Return approved criteria or None; no fallback to mutable/public data.

    JSON structure: {engine, snapshot_sha256, approved, criteria}.
    Root must be a trusted directory provisioned by the deployment operator.
    """
    if ENGINE_KINDS.get(engine) != 'structured':
        return None
    root = getattr(settings, 'FORM4_PRIVATE_FIXTURE_DIRECTORY', None)
    if not root:
        return None
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ImproperlyConfigured('Form 4 fixture root must be a directory')
    digest = snapshot_digest(engine, frozen_tasks)
    path = root / f'{digest}.json'
    if not path.is_file() or path.is_symlink():
        return None
    if path.resolve().parent != root:
        raise ImproperlyConfigured('Fixture path escapes approved directory')
    if path.stat().st_size > 128_000:
        raise Form4GradingError('Private fixture exceeds size limit')
    with path.open('r', encoding='utf-8') as handle:
        document = json.load(handle)
    if not isinstance(document, dict) or set(document) != {'engine', 'snapshot_sha256', 'approved', 'criteria'}:
        raise Form4GradingError('Malformed private fixture')
    if document['engine'] != engine or document['snapshot_sha256'] != digest or document['approved'] is not True:
        raise Form4GradingError('Private fixture approval or snapshot binding mismatch')
    validate_private_fixture(engine, frozen_tasks, document['criteria'])
    return document['criteria']
