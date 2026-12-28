"""The memory outbox goes through a long history once, then only through what changed (12-28)."""
import asyncio
import json

import pytest

from runtime import store_rows
from runtime.memory import conversation_memory_outbox as module
from runtime.memory.conversation_memory_delivery import CanonicalMemoryDeliveryResult, CanonicalMemoryDeliveryStatus

AT = '2026-12-01T05:30:00+00:00'


class Committer:
    def __init__(self, status=CanonicalMemoryDeliveryStatus.WRITTEN):
        self.status, self.calls, self.refreshed = status, [], 0
    async def commit(self, delivery):
        self.calls.append(delivery)
        return CanonicalMemoryDeliveryResult(self.status, delivery.source_id,
            **({'memory_count': 1} if self.status is CanonicalMemoryDeliveryStatus.WRITTEN else {'error_code': 'MEM0_WRITE_FAILED'}))
    async def refresh_relationship_memory(self, user_id):
        self.refreshed += 1


def row(name, **extra):
    return dict(letter_id=name, letter_status='COMPLETED', delivery_status='DELIVERED', channel='qq', binding_id='b',
                source_messages={'m-' + name: '你好 ' + name}, content='你好 ' + name, reply_text='在呢 ' + name,
                reply_revision=1, created_at=1764567000.0, private_world_occurred_at=AT, pad={'x': [1, 2]}, **extra)


def full_store():
    video = [{'event_id': 'v1', 'text': '发过一段视频', 'delivered_at': AT}]
    cover = dict(cover_status='DELIVERED', cover_completed_at=AT, cover_title='晴天')
    heard = [{'input_id': 'a' * 64, 'summary': '一段语音', 'observed_at': AT, 'kind': 'audio'}]
    from runtime.personal_chat.daily_video_memory import KEY
    return {'letters': [dict(row('letter-1'), channel='letter'), dict(row('letter-2'), letter_status='FAILED', channel='letter')],
            'personal_chats': [row('a', **cover), row('b', **{KEY: video}), dict(row('c'), delivery_status='FAILED'),
                               row('d', incoming_media_observations=heard)],
            'midi_jobs': [], 'calls': [], 'settings': {}, 'letter_maintenance': {'k': {'created_at': AT}}}


def box(tmp_path, committer, name='delivery'):
    return module.CanonicalMemoryOutbox(tmp_path / 'state.json', tmp_path / (name + '.sqlite3'), committer)


def save(tmp_path, payload, texts):
    path = tmp_path / 'state.json'
    snapshot = texts.snapshot(payload)
    path.write_bytes(snapshot.data())
    store_rows.publish(path, snapshot)


def test_the_saved_rows_give_the_same_memories_in_the_same_order_as_the_file(tmp_path, monkeypatch):
    payload, texts = full_store(), store_rows.RowTexts()
    save(tmp_path, payload, texts)
    ours = box(tmp_path, Committer())._read_work(1)
    monkeypatch.setattr(store_rows, '_saved', None)
    outbox = box(tmp_path, Committer())
    file = outbox._read_work(1)
    assert ours == file and len(file.deliveries) >= 6
    assert file.deliveries == tuple(d for d in (module._delivery_from_row(r, user_id='local-user') for r in outbox._read_letters()) if d)
    from runtime.memory.received_user_originals import received_originals, undelivered_letter_sources
    rows = outbox._read_received_rows()
    assert received_originals(file.received) == received_originals(rows) and received_originals(rows)
    assert undelivered_letter_sources(file.received) == undelivered_letter_sources(rows) != ()


def test_only_changed_rows_are_parsed_and_an_unchanged_store_is_left_alone(tmp_path, monkeypatch):
    payload, texts, committer = full_store(), store_rows.RowTexts(), Committer()
    save(tmp_path, payload, texts)
    outbox = box(tmp_path, committer)
    monkeypatch.setattr(outbox, '_read_state', lambda: pytest.fail('the whole file was read'))
    asyncio.run(outbox.poll())
    first = len(committer.calls)
    parsed = []
    native = json.loads
    monkeypatch.setattr(module.json, 'loads', lambda text, *a, **k: (parsed.append(text), native(text, *a, **k))[1])
    asyncio.run(outbox.poll())                                   # delivered something last time: looks once more
    scans = []
    scan = outbox.scan_once
    monkeypatch.setattr(outbox, 'scan_once', lambda: (scans.append(1), scan())[1])
    refreshed = committer.refreshed
    assert asyncio.run(outbox.poll()).status == 'available'
    assert scans == [] and parsed == [] and len(committer.calls) == first
    assert committer.refreshed == refreshed + 1                  # its own paced work goes on
    payload['personal_chats'].append(row('new'))
    save(tmp_path, payload, texts)
    asyncio.run(outbox.poll())
    assert scans == [1] and [d.letter_id for d in committer.calls[first:]] == ['new']
    assert sum(b'letter_id' in text for text in parsed) == 1
    monkeypatch.setattr(module, 'QUIET_SECONDS', 0)
    asyncio.run(outbox.poll()); asyncio.run(outbox.poll())
    assert len(scans) == 3                                       # and it looks again now and then anyway


def test_a_delivery_still_waiting_is_tried_on_every_poll(tmp_path):
    payload = {'letters': [], 'personal_chats': [row('a')]}
    save(tmp_path, payload, store_rows.RowTexts())
    committer = Committer(CanonicalMemoryDeliveryStatus.UNAVAILABLE)
    outbox = box(tmp_path, committer)
    for _ in range(3):
        assert asyncio.run(outbox.poll()).pending == 1
    assert len(committer.calls) == 3


def test_a_store_replaced_from_outside_is_read_again(tmp_path):
    save(tmp_path, {'letters': [], 'personal_chats': [row('a')]}, store_rows.RowTexts())
    committer = Committer()
    outbox = box(tmp_path, committer)
    asyncio.run(outbox.poll()); asyncio.run(outbox.poll())
    (tmp_path / 'state.json').write_text(json.dumps({'letters': [], 'personal_chats': [row('a'), row('restored')]}), encoding='utf-8')
    asyncio.run(outbox.poll())
    assert [d.letter_id for d in committer.calls] == ['a', 'restored']
