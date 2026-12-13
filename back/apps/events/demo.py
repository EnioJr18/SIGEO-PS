"""Persistent identifiers for the academic demonstration, without schema changes."""

import re


DEMO_PREFIX = 'SIGEO-DEMO-2026-12-16'
DEMO_NOTICE = (
    'Este é um evento fictício criado exclusivamente para demonstração acadêmica do SIGEO-PS. '
    'Não representa uma atividade real e não haverá realização presencial.'
)
_MARKER = re.compile(r'^\[SIGEO-DEMO-2026-12-16:[a-z_]+\]\n')
_ORGANIZERS = {'sigeo_demo_matheus', 'sigeo_demo_david'}


def demo_description(key, title):
    return f'[{DEMO_PREFIX}:{key}]\nAtividade social temática: {title}.\n\n{DEMO_NOTICE}'


def is_demo_event(event):
    owner = getattr(event, 'organizador', None)
    return bool(
        owner and owner.username in _ORGANIZERS
        and _MARKER.match(event.descricao or '')
        and (event.descricao or '').endswith(DEMO_NOTICE)
    )


def public_demo_description(event):
    if not is_demo_event(event):
        return event.descricao
    return _MARKER.sub('', event.descricao, count=1)


def preserve_demo_description(event, text):
    """Keep the persistent marker and notice when a demo organizer edits text."""
    if not is_demo_event(event):
        return text
    marker = _MARKER.match(event.descricao).group()
    body = _MARKER.sub('', text or '', count=1).strip()
    if body.endswith(DEMO_NOTICE):
        body = body[:-len(DEMO_NOTICE)].strip()
    return f'{marker}{body}\n\n{DEMO_NOTICE}'
