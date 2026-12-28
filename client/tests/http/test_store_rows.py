"""12-28: an account with 3,236 chats (45 MB state.json) waited 7 minutes for a reply. Every save turned the whole
history into text twice and back once, and the memory outbox read the file twice every five seconds."""
import asyncio
import json
import threading
import time

import pytest

from runtime import store_rows
from runtime.store_rows import CHECK_EVERY, Follower, RowTexts

NOW = time.time()


def chats(count, **extra):
    return [dict(letter_id=f'chat-{i}', channel='qq', content=f'第{i}句 "引号" \\ 😀', delivery_status='DELIVERED',
                 created_at=NOW - (count - i) * 3600, plan={'b': [1, 2.5, None], 'a': {'深': True}}, **extra)
            for i in range(count)]


def whole(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()


def payload_of(rows, letters=()):
    return {'letters': list(letters), 'personal_chats': rows, 'settings': {'b': 1, 'a': '好'}, 'calls': [], 'legacy_letters': [{'x': 1}]}


def test_the_file_is_what_one_dump_of_the_store_gives():
    odd = [{'letter_id': 'same', 'n': 1}, {'letter_id': 'same', 'n': 2}, {'content': '没有编号'}, {'letter_id': 7}]
    texts = RowTexts()
    for payload in (payload_of([]), payload_of(chats(3), odd), payload_of(chats(400), odd)):
        for full in (True, False, False):
            assert texts.snapshot(payload, full=full, now=NOW).data() == whole(payload)


def test_a_quick_save_reuses_old_rows_and_sees_every_change_of_a_field():
    rows = chats(500)
    payload, texts = payload_of(rows), RowTexts()
    first = dict(texts.snapshot(payload, now=NOW).items())
    second = texts.snapshot(payload, full=False, now=NOW)
    assert not second.full and texts.unchecked
    assert all(text is first[key] for key, text in second.items())     # nothing changed: not a second copy in memory
    rows[3]['image_status'] = 'READY'                                  # an old row
    rows[4]['plan'] = {'replaced': True}
    rows[-1]['plan']['a']['深'] = False                                 # inside a recent one
    del rows[10]
    assert texts.snapshot(payload, full=False, now=NOW).data() == whole(payload)


def test_a_change_inside_an_old_row_is_written_by_the_next_full_save_and_soon_by_quick_ones():
    rows = chats(500)
    payload, texts = payload_of(rows), RowTexts()
    texts.snapshot(payload, now=NOW)
    rows[5]['plan']['a']['深'] = '改了'
    assert any(texts.snapshot(payload, full=False, now=NOW).data() == whole(payload) for _ in range(CHECK_EVERY))
    rows[6]['plan']['a']['深'] = '又改了'
    full = texts.snapshot(payload, now=NOW)
    assert full.full and full.data() == whole(payload) and not texts.unchecked


@pytest.mark.parametrize('field', [{'created_at': NOW - 3600}, {'image_status': 'PENDING'}, {'created_at': None},
                                   {'consumer_error_code': 'PERSONAL_CHAT_CONSUMER_TIMEOUT'}])
def test_a_young_or_unfinished_row_is_never_taken_on_trust(field):
    rows = chats(500)
    rows[5].update(field)
    payload, texts = payload_of(rows), RowTexts()
    for turn in range(3):
        texts.snapshot(payload, full=False, now=NOW)
        rows[5]['plan']['a']['深'] = turn
        assert texts.snapshot(payload, full=False, now=NOW).data() == whole(payload)


def test_a_follower_gets_changed_rows_and_the_same_ones_again_until_it_succeeds():
    rows, clock = chats(5), [0.0]
    payload, texts, follower = payload_of(rows), RowTexts(), Follower(clock=lambda: clock[0])
    def ids(snapshot, token='a'):
        return [row['letter_id'] for row in follower.changed(snapshot, token)]
    saved = texts.snapshot(payload, now=NOW)
    assert len(ids(saved)) == 5 and len(ids(saved)) == 5     # it failed the first time
    follower.done(saved)
    assert ids(saved) == []
    rows[2]['delivery_status'] = 'FAILED'
    saved = texts.snapshot(payload, now=NOW)
    assert ids(saved) == ['chat-2']
    follower.done(saved)
    assert len(ids(saved, 'another consumer')) == 5
    follower.done(saved)
    clock[0] += store_rows.FULL_PASS_SECONDS + 1
    assert len(ids(saved, 'another consumer')) == 5


def test_a_file_somebody_else_wrote_is_not_taken_for_ours(tmp_path):
    path = tmp_path / 'state.json'
    snapshot = RowTexts().snapshot(payload_of(chats(2)), now=NOW)
    path.write_bytes(snapshot.data())
    store_rows.publish(path, snapshot)
    assert store_rows.saved(path) is snapshot
    assert store_rows.saved(tmp_path / 'other.json') is None
    path.write_text('{"letters": []}', encoding='utf-8')
    assert store_rows.saved(path) is None
    path.unlink()
    assert store_rows.saved(path) is None


@pytest.fixture
def server(monkeypatch, tmp_path):
    import local_server
    monkeypatch.setattr(local_server, 'store', local_server.Store())
    monkeypatch.setattr(local_server, '_state_root', lambda: tmp_path)
    monkeypatch.setattr(local_server, '_store_state_error_code', None)
    monkeypatch.setattr(local_server, '_store_texts', RowTexts())
    monkeypatch.setattr(local_server, '_store_backup_at', 0.0)
    return local_server


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def test_saves_asked_for_during_a_write_share_the_next_one(server, monkeypatch, tmp_path):
    started, release, writes = threading.Event(), threading.Event(), []
    original = server._atomic_write_store_file
    def write(path, data):
        if path.name == 'state.json':
            writes.append(json.loads(data)['settings'])
            if len(writes) == 1:
                started.set()
                assert release.wait(5)
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', write)
    async def one(number):
        server.store.settings[f'change-{number}'] = number
        await server._persist_store_state_async()
        assert read(tmp_path / 'state.json')['settings'][f'change-{number}'] == number   # on disk when it returns
    async def scenario():
        first = asyncio.create_task(one(0))
        while not started.is_set():
            await asyncio.sleep(.001)
        others = [asyncio.create_task(one(number)) for number in range(1, 9)]
        await asyncio.sleep(.02)
        assert not any(task.done() for task in others)
        release.set()
        await asyncio.gather(first, *others)
    asyncio.run(scenario())
    assert len(writes) == 2 and len(writes[1]) == 9


def test_a_failed_shared_save_fails_everyone_who_waited_for_it(server, monkeypatch):
    def write(path, data):
        time.sleep(.02)
        raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    async def scenario():
        first = asyncio.create_task(server._persist_store_state_async())
        await asyncio.sleep(0)
        rest = [asyncio.create_task(server._persist_store_state_async()) for _ in range(3)]
        return await asyncio.gather(first, *rest, return_exceptions=True)
    monkeypatch.setattr(server, '_atomic_write_store_file', write)
    assert all(isinstance(result, server.StoreStateUnavailable) for result in asyncio.run(scenario()))


def test_a_chat_save_of_a_big_store_renews_the_backup_once_a_minute(server, monkeypatch, tmp_path):
    monkeypatch.setattr(server, '_STORE_BACKUP_BIG', 1000)
    server.store.personal_chats[:] = chats(400)
    server._persist_store_state()
    backup = tmp_path / 'state.json.bak'
    assert backup.read_bytes() == (tmp_path / 'state.json').read_bytes()
    server.store.settings['tick'] = 1
    asyncio.run(server._persist_store_state_async())
    assert read(tmp_path / 'state.json')['settings'] == {'tick': 1} and read(backup)['settings'] == {}
    monkeypatch.setattr(server, '_store_backup_at', time.monotonic() - 61)
    asyncio.run(server._persist_store_state_async())
    assert read(backup)['settings'] == {'tick': 1}
    server.store.settings['tick'] = 2
    server._persist_store_state()                       # a full save always renews it
    assert read(backup)['settings'] == {'tick': 2}


def test_stopping_writes_out_rows_a_quick_save_took_on_trust(server, tmp_path):
    rows = server.store.personal_chats
    rows[:] = chats(500)
    server._persist_store_state()
    asyncio.run(server._persist_store_state_async())
    assert server._store_texts.unchecked
    rows[5]['plan']['a']['深'] = '停机前改的'
    asyncio.run(server._stop_reply_tasks(None))
    assert read(tmp_path / 'state.json')['personal_chats'][5]['plan']['a']['深'] == '停机前改的'
    assert not server._store_texts.unchecked


def test_relationship_tables_follow_changed_and_deleted_rows(server, monkeypatch, tmp_path):
    from types import SimpleNamespace
    import sqlite3
    from contextlib import contextmanager
    path = tmp_path / 'world.sqlite3'
    class Ledger:
        _database_path = path
        @contextmanager
        def _connection(self):
            db = sqlite3.connect(path)
            try:
                with db: yield db
            finally: db.close()
    monkeypatch.setattr(server, 'private_world_relationship_committer', SimpleNamespace(ledger=Ledger()))
    seen = []
    from runtime import relationship_batch
    native = relationship_batch.BatchQueue.sync
    monkeypatch.setattr(relationship_batch.BatchQueue, 'sync',
                        lambda self, rows, now, ids=None: (seen.append([r['letter_id'] for r in rows]), native(self, rows, now, ids))[1])
    def queued():
        with sqlite3.connect(path) as db:
            return {row[0] for row in db.execute('SELECT message_id FROM relationship_queue')}
    rows = server.store.personal_chats
    rows[:] = chats(3, reply_text='好', private_world_occurred_at='2026-12-28T00:00:00+00:00')
    for row in rows: row['private_world_delivery_id'] = row['letter_id'] + ':1'
    server._persist_store_state()
    assert queued() == {'chat-0', 'chat-1', 'chat-2'}
    rows[1]['tick'] = 1
    server._persist_store_state()
    del rows[0]
    server._persist_store_state()
    assert seen == [['chat-0', 'chat-1', 'chat-2'], ['chat-1'], []]
    assert queued() == {'chat-1', 'chat-2'}


def count_writes(server, monkeypatch):
    writes, original = [], server._atomic_write_store_file
    monkeypatch.setattr(server, '_atomic_write_store_file', lambda path, data: (writes.append(path.name), original(path, data))[1])
    return writes


def test_a_save_without_a_change_leaves_both_files_alone(server, monkeypatch, tmp_path):
    """12-28: a backend nobody talked to wrote 1.6 GB a minute, the same 45 MB over and over."""
    server.store.personal_chats[:] = chats(400)
    writes = count_writes(server, monkeypatch)
    server._persist_store_state()
    assert writes == ['state.json', 'state.json.bak']
    async def many():
        for _ in range(5):
            await server._persist_store_state_async()
            server._persist_store_state()
    asyncio.run(many())
    assert len(writes) == 2
    server.store.personal_chats[399]['plan']['a']['深'] = 'neu'
    server._persist_store_state()
    assert writes[2:] == ['state.json', 'state.json.bak']
    for lost in ('state.json', 'state.json.bak'):          # deleted or changed by someone else: written again
        (tmp_path / lost).unlink()
        server._persist_store_state()
        assert writes[4:] == [lost]
        del writes[4:]
    (tmp_path / 'state.json').write_text('{}', encoding='utf-8')
    server._persist_store_state()
    assert read(tmp_path / 'state.json')['personal_chats'][399]['plan']['a']['深'] == 'neu'


def test_a_save_that_failed_is_written_by_the_next_one_without_a_new_change(server, monkeypatch, tmp_path):
    server.store.personal_chats[:] = chats(3)
    server._persist_store_state()
    original = server._atomic_write_store_file
    def full_disk(path, data):
        raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    server.store.settings['kept'] = 1
    with pytest.raises(server.StoreStateUnavailable):
        server._persist_store_state()
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    monkeypatch.setattr(server, '_store_state_error_code', None)
    server._persist_store_state()
    assert read(tmp_path / 'state.json')['settings'] == {'kept': 1}


def test_rows_given_up_on_are_not_saved_again_by_every_recovery_pass(server, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from runtime.personal_chat import backend
    rows = server.store.personal_chats
    done = dict(letter_status='COMPLETED', reply_text='好', private_world_status='COMMITTED', daily_life_status='COMMITTED',
                legacy_memory_delivered=True)
    rows[:] = chats(6, **done)
    photo = dict(image_delivery_status='DELIVERED', image_status='COMPLETED', prepared_image=str(tmp_path / 'p.png'),
                 image_world_status='PENDING', image_description_attempts=3)
    rows[0].update(photo, image_description_retry_status='TERMINAL_REJECTION')
    rows[1].update(photo, image_description_retry_status='EXHAUSTED', image_description_retry_at=1)
    rows[2].update(photo)                                      # its last try is used up: this pass writes that down
    rows[3].update(photo, image_description={'source': 'generated', 'summary': '一只猫', 'sha256': 'a' * 64,
                   'observed_at': '2026-12-01T00:00:00+00:00', 'evidence_kind': 'visual_observation'})
    rows[4].update(candidate_analysis_retry_status='EXHAUSTED', candidate_analysis_attempts=3)
    def refuse(item): raise ValueError('synthetic: the world store never takes this one')
    from runtime.private_world.daily_life import DailyLifeStore
    world = DailyLifeStore(tmp_path / 'life.sqlite3')
    monkeypatch.setattr(world, 'record_image_observation', refuse)
    monkeypatch.setattr(server, 'daily_life_runtime', SimpleNamespace(store=world))
    saves, native = [], server._persist_store_state_async
    async def saving(): saves.append(1); await native()
    monkeypatch.setattr(server, '_persist_store_state_async', saving)
    async def scenario():
        async def commit_all():
            for row in list(rows):
                await backend.recoverable_commit(server, row)
        service = SimpleNamespace(recover=commit_all)
        runtime = dict(stop=asyncio.Event(), service=service, status={}, errors={})
        loop = asyncio.create_task(backend._recover_chat_loop(server, runtime, interval_seconds=.01))
        await asyncio.sleep(.5)
        first = len(saves)
        await asyncio.sleep(.5)
        runtime['stop'].set()
        await loop
        assert runtime['errors'] == {} and len(saves) == first
    asyncio.run(scenario())
    assert saves
    assert rows[2]['image_description_retry_status'] == 'EXHAUSTED' and 'image_description_retry_at' not in rows[1]
    assert read(tmp_path / 'state.json')['personal_chats'] == rows
