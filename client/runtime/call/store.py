"""Finished and missed calls: kept in the local state, remembered, and visible to QQ replies.

A finished call becomes memory through the shared canonical outbox (memory_rows), like piano
recordings. The first QQ reply after a call (or a missed call) sees it once (recent_context), marked as
background she knows, never as his words: a model once read the note back to him as her reply.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import re
import uuid

from runtime import ui_language

CHUNK_CHARS = 3000
CHUNK_SPANS = 56      # memory extraction judges at most 64 sentences of one message
MEMORY_FORMAT = 2     # 2: what the user said is the message, what she said aloud is the reply
MAX_ROWS = 200
TRANSCRIPT_ROWS = 600
RECENT = timedelta(hours=24)


def _now():
    return datetime.now(timezone.utc)


def _calls(server):
    store = server.store
    if not isinstance(getattr(store, 'calls', None), list):
        store.calls = []
    return store.calls


def _keep(server, row):
    calls = _calls(server)
    calls.append(row)
    del calls[:-MAX_ROWS]
    server._persist_store_state()
    return row


def record_missed(server, reason, now=None):
    now = now or _now()
    row = {'call_id': uuid.uuid4().hex, 'started_at': now.isoformat(), 'missed': True, 'reason': reason}
    try:
        return _keep(server, row)
    except (OSError, RuntimeError):
        return row  # She did miss the call: he hears so, and the note about it is saved later.


def _clean_transcript(value):
    rows = []
    for item in value if isinstance(value, list) else []:
        if (isinstance(item, dict) and item.get('role') in ('user', 'her') and isinstance(item.get('text'), str)
                and item['text'].strip()):
            rows.append({'role': item['role'], 'text': item['text'].strip()[:1000],
                         **({'interrupted': True} if item.get('interrupted') is True else {})})
    return rows[:TRANSCRIPT_ROWS]


def _clean_notes(value):
    value = value if isinstance(value, dict) else {}
    notes = {'summary': str(value.get('summary') or '')[:600]}
    for key in ('user_shared', 'her_promises'):
        notes[key] = [str(x)[:120] for x in value.get(key) or [] if isinstance(x, str)][:12]
    return notes


def _call_language(body):
    """'en' for a call spoken in English. The cloud states the call's language in its end report; an older
    report does not, so the interface language now stands in for it."""
    language = body.get('language') if isinstance(body, dict) else None
    if isinstance(language, str) and language:
        return 'en' if language == 'en' else ''
    return 'en' if ui_language.is_english() else ''


def record_call(server, body, now=None):
    """The call page's end report. Returns the stored row (idempotent by call_id). When it cannot be saved this raises
    although the row is kept: the call did happen, and the page or the cloud holds its report and sends it again."""
    now = now or _now()
    call_id = body.get('call_id')
    if not isinstance(call_id, str) or not 8 <= len(call_id) <= 64 or not call_id.replace('-', '').isalnum():
        raise ValueError('CALL_END_INVALID')
    for row in _calls(server):
        if row.get('call_id') == call_id:
            return row
    seconds = body.get('seconds')
    seconds = int(seconds) if type(seconds) in (int, float) and 0 <= seconds <= 6 * 3600 else 0
    charge = body.get('charge_cents')
    return _keep(server, {
        'call_id': call_id, 'started_at': (now - timedelta(seconds=seconds)).isoformat(), 'ended_at': now.isoformat(),
        'seconds': seconds, 'pickup': body.get('pickup') if body.get('pickup') in ('answer', 'brief', 'sleepy') else 'answer',
        'reason': str(body.get('reason') or '')[:40],
        'charge_cents': charge if type(charge) is int and charge >= 0 else None,
        'transcript': _clean_transcript(body.get('transcript')), 'notes': _clean_notes(body.get('notes')),
        'memory_format': MEMORY_FORMAT, 'life_status': 'PENDING',
        **({'language': 'en'} if _call_language(body) == 'en' else {})})


def _label(row):
    return '她' if row['role'] == 'her' else '用户'


def _spans(text, english=False):
    # English sentences end with a full stop too; a Chinese call keeps the original count.
    return len(re.findall(r'[^.。！？!?\n]+[.。！？!?\n]*' if english else r'[^。！？!?\n]+[。！？!?\n]*', text))


def memory_rows(row):
    """Canonical memory rows of one finished call, one per stretch of it.

    Memory takes a row's message as the user's words and its reply as hers, so a stretch's message
    holds only what the user said and its reply what she said aloud, plus the call notes on the
    first. Calls kept before format 2 stay in their original rows (already delivered)."""
    if row.get('missed') or not row.get('transcript'):
        return
    if row.get('memory_format') != MEMORY_FORMAT:
        yield from _memory_rows_v1(row)
        return
    try:
        when = datetime.fromisoformat(row['ended_at'])
    except (KeyError, TypeError, ValueError):
        return
    minutes = max(1, round(row.get('seconds', 0) / 60))
    notes = row.get('notes') or {}
    english = row.get('language') == 'en'   # the call was in English: so are the frames and the notes
    note = ('通话笔记：' + notes['summary'] + (('；她答应：' + '、'.join(notes['her_promises'])) if notes.get('her_promises') else '')
            if notes.get('summary') else '')
    if english:
        note = ('Call notes: ' + notes['summary'] + (('; she promised: ' + ', '.join(notes['her_promises'])) if notes.get('her_promises') else '')
                if notes.get('summary') else '')
    stretches, user, her = [], [], []
    for item in row['transcript']:
        mine = item['role'] == 'user'
        grown_user, grown_her = user + [item['text']] * mine, her + [item['text']] * (not mine)
        too_big = (_spans('\n'.join(grown_user), english) + 1 > CHUNK_SPANS  # + the heading
                   or _spans('\n'.join(grown_her + [note] * (not stretches)), english) > CHUNK_SPANS
                   or sum(map(len, grown_user + grown_her)) > CHUNK_CHARS)
        if too_big and (user or her):
            stretches.append((user, her))
            grown_user, grown_her = [item['text']] * mine, [item['text']] * (not mine)
        user, her = grown_user, grown_her
    if user or her:
        stretches.append((user, her))
    for index, (said, answered) in enumerate(stretches):
        if english:
            part = f', part {index + 1}/{len(stretches)}' if len(stretches) > 1 else ''
            content = f'(What I said to her in the voice call, about {minutes} min{part})\n' + ('\n'.join(said) or '(I said nothing in this part)')
            reply = '\n'.join(answered) or '(She said nothing in this part)'
        else:
            part = f'，第{index + 1}/{len(stretches)}段' if len(stretches) > 1 else ''
            content = f'（语音电话里我对她说的话，约{minutes}分钟{part}）\n' + ('\n'.join(said) or '（这一段我没有说话）')
            reply = '\n'.join(answered) or '（这一段她没有说话）'
        if index == 0 and note:
            reply += '\n' + note
        identity = f"{row['call_id']}:v2:{index}"
        yield dict(letter_id='call-' + hashlib.sha256(identity.encode()).hexdigest()[:32], reply_revision=1,
                   content=content, reply_text=reply, letter_status='COMPLETED', origin='user',
                   created_at=when.timestamp(), private_world_occurred_at=when.isoformat())


def _memory_rows_v1(row):
    """The first format (whole dialogue as the message), for calls already delivered that way."""
    try:
        when = datetime.fromisoformat(row['ended_at'])
    except (KeyError, TypeError, ValueError):
        return
    chunks, current = [], ''
    for item in row['transcript']:
        line = f"{_label(item)}：{item['text']}\n"
        if current and len(current) + len(line) > CHUNK_CHARS:
            chunks.append(current)
            current = ''
        current += line
    if current:
        chunks.append(current)
    minutes = max(1, round(row.get('seconds', 0) / 60))
    notes = row.get('notes') or {}
    for index, chunk in enumerate(chunks):
        head = f'（用户和她的语音电话记录，约{minutes}分钟' + (f'，第{index + 1}/{len(chunks)}段）\n' if len(chunks) > 1 else '）\n')
        reply = ('通话笔记：' + notes['summary'] + (('；她答应：' + '、'.join(notes['her_promises'])) if notes.get('her_promises') else '')
                 if index == 0 and notes.get('summary') else '（同一通电话的后续）')
        identity = f"{row['call_id']}:{index}"
        yield dict(letter_id='call-' + hashlib.sha256(identity.encode()).hexdigest()[:32], reply_revision=1,
                   content=head + chunk.rstrip(), reply_text=reply, letter_status='COMPLETED', origin='user',
                   created_at=when.timestamp(), private_world_occurred_at=when.isoformat())


ACTIVE_SECONDS = 7 * 60   # the call page re-reads her world every 5 minutes while a call runs


def mark_active(server, now=None):
    """The call page is in a call (it asked for a ticket or re-read her world)."""
    server._call_seen_at = (now or _now()).timestamp()


def mark_ended(server):
    server._call_seen_at = 0


def quiet_reason(server, now_ts, window):
    """'in_call' while a call runs or within `window` seconds after one ended: no proactive QQ then."""
    if now_ts - getattr(server, '_call_seen_at', 0) < ACTIVE_SECONDS:
        return 'in_call'
    for row in reversed(_calls(server)):
        if row.get('missed'):
            continue
        try:
            ended = datetime.fromisoformat(row['ended_at']).timestamp()
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= now_ts - ended < window:
            return 'in_call'
        break
    return None


def diary_rows(server):
    """Finished calls as diary exchanges: what the user said, what she said, when."""
    from runtime.diary.diary import _received_at, local_day
    rows = []
    for row in _calls(server):
        if row.get('missed') or not row.get('transcript'):
            continue
        started = _received_at({'life_received_at': row.get('started_at')})
        ended = _received_at({'life_received_at': row.get('ended_at')})
        # Transcripts have no per-utterance times, so a cross-day call cannot be dated safely.
        if started is None or ended is None or local_day(started) != local_day(ended):
            continue
        user = '\n'.join(r['text'] for r in row['transcript'] if r['role'] == 'user')
        her = '\n'.join(r['text'] for r in row['transcript'] if r['role'] == 'her')
        minutes = max(1, round((row.get('seconds') or 0) / 60))
        heading = f'(Voice call, about {minutes} min)\n' if row.get('language') == 'en' else f'（语音电话，约{minutes}分钟）\n'
        rows.append({'channel': 'call', 'delivery_status': 'DELIVERED', 'life_received_at': row.get('started_at'),
                     'content': heading + user[:2000], 'reply_text': her[:2000]})
    return rows


CONTEXT_HEADER = '\n\n[语音电话·背景：你们之间刚发生的事，供你知道；不是对方这条消息里的话，不要复述，也不要照着念]'


CONTEXT_HEADER_EN = ('\n\n[Voice call - background: what just happened between the two of you, for you to know; it is not part of '
                     'their message, so do not repeat it or read it back]')


def recent_context(server, now=None) -> str:
    """A short note appended to QQ observation context, for the first reply after a call or a missed call;
    empty when nothing happened since her last delivered reply (or more than a day ago)."""
    from runtime.call.context import local_now_text
    now = now or _now()
    calls = _calls(server)
    if not calls:
        return ''
    def when(value):
        try:
            stamp = datetime.fromisoformat(value)
            return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            return None
    # Her last delivered reply, not his message being answered now (that one is newer than any call).
    chats = [when(r.get('life_received_at')) for r in getattr(server.store, 'personal_chats', [])
             if r.get('delivery_status') == 'DELIVERED']
    last_chat = max((c for c in chats if c), default=datetime.min.replace(tzinfo=timezone.utc))
    parts = []
    missed = [r for r in calls if r.get('missed') and when(r['started_at']) > last_chat
              and now - when(r['started_at']) <= RECENT]
    english = ui_language.is_english()
    if missed and english:
        parts.append(f"They called you on {local_now_text(datetime.fromisoformat(missed[-1]['started_at']), True)}; "
                     f"you were in the shower and missed it{' (they called ' + str(len(missed)) + ' times)' if len(missed) > 1 else ''}.")
    elif missed:
        parts.append(f"对方在{local_now_text(datetime.fromisoformat(missed[-1]['started_at']))}给你打过电话，"
                     f"你当时在洗澡没接到{'（打了' + str(len(missed)) + '次）' if len(missed) > 1 else ''}。")
    done = [r for r in calls if not r.get('missed') and when(r.get('ended_at')) is not None
            and when(r['ended_at']) > last_chat and now - when(r['ended_at']) <= RECENT]
    if done:
        last = done[-1]
        summary = (last.get('notes') or {}).get('summary') or ''
        minutes = max(1, round(last.get('seconds', 0) / 60))
        if english:
            parts.append(f"You two talked on the phone on {local_now_text(datetime.fromisoformat(last['ended_at']), True)} "
                         f"for about {minutes} min" + (f"; you talked about: {summary}" if summary else '') + '.')
        else:
            parts.append(f"你们在{local_now_text(datetime.fromisoformat(last['ended_at']))}通过电话，"
                         f"约{minutes}分钟" + (f"，聊了：{summary}" if summary else '') + '。')
    return ((CONTEXT_HEADER_EN if english else CONTEXT_HEADER) + ''.join(parts)) if parts else ''
