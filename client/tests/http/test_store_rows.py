"""12-28: an account with 3,236 chats (45 MB state.json) waited 7 minutes for a reply. Every save turned the whole
history into text twice and back once, and the memory outbox read the file twice every five seconds."""
import asyncio
import json
import os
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
    with pytest.raises(server.StoreStateUnavailable):   # the disk is still full: every save says so
        asyncio.run(server._persist_store_state_async())
    server._require_store_state_available()             # and none of them locks the store until a restart
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    server._persist_store_state()
    assert read(tmp_path / 'state.json')['settings'] == {'kept': 1} and server._store_state_error_code is None


def test_a_file_that_could_not_be_read_is_never_written_over(server, tmp_path):
    for name in ('state.json', 'state.json.bak'):
        (tmp_path / name).write_text('{"letters": [', encoding='utf-8')
    server._load_store_state()
    with pytest.raises(server.StoreStateUnavailable):
        server._persist_store_state()
    with pytest.raises(server.StoreStateUnavailable):
        asyncio.run(server._persist_store_state_async())
    assert (tmp_path / 'state.json').read_text(encoding='utf-8') == '{"letters": ['


def held(server, monkeypatch, tries):
    """state.json is held by another program for this many reads (a virus scan, a backup tool)."""
    reads, read_file = [], server._read_store_state
    def reader(path):
        if path.name == 'state.json':
            reads.append(path)
            if len(reads) <= tries:
                raise PermissionError(13, 'held by another program')
        return read_file(path)
    monkeypatch.setattr(server, '_read_store_state', reader)
    return reads


def two_versions(server, tmp_path):
    """The backup is one message behind the store."""
    server.store.personal_chats[:] = chats(2)
    server._persist_store_state()
    older = (tmp_path / 'state.json').read_bytes()
    server.store.personal_chats[:] = chats(3)
    server._persist_store_state()
    (tmp_path / 'state.json.bak').write_bytes(older)
    server.store.personal_chats = []
    return (tmp_path / 'state.json').read_bytes(), older


def test_a_file_held_for_a_moment_is_not_replaced_by_the_older_backup(server, monkeypatch, tmp_path):
    newest, _ = two_versions(server, tmp_path)
    reads = held(server, monkeypatch, 2)
    server._load_store_state(waits=(0, 0, 0))
    assert len(reads) == 3 and len(server.store.personal_chats) == 3 and server._store_state_error_code is None
    assert (tmp_path / 'state.json').read_bytes() == newest
    assert sorted(path.name for path in tmp_path.glob('state.json*')) == ['state.json', 'state.json.bak']


def test_a_file_that_cannot_be_read_is_kept_when_the_backup_takes_its_place(server, monkeypatch, tmp_path):
    newest, older = two_versions(server, tmp_path)
    held(server, monkeypatch, 4)
    server._load_store_state(waits=(0, 0, 0))
    assert len(server.store.personal_chats) == 2 and server._store_state_error_code is None
    assert json.loads((tmp_path / 'state.json').read_bytes()) == json.loads(older)
    kept, = tmp_path.glob('state.json.unreadable-*')
    assert kept.read_bytes() == newest


def test_a_damaged_file_is_kept_too_and_stays_in_place_while_the_disk_is_full(server, monkeypatch, tmp_path):
    two_versions(server, tmp_path)
    (tmp_path / 'state.json').write_bytes(b'{"letters": [')
    original = server._atomic_write_store_file
    def full_disk(path, data):
        raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    server._load_store_state()
    assert (tmp_path / 'state.json').read_bytes() == b'{"letters": [' and not [*tmp_path.glob('*.unreadable-*')]
    with pytest.raises(server.StoreStateUnavailable):    # the backup was read, but letters stay closed
        server._require_store_state_available()
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    upkeep(server)                                       # room again: opened without a restart
    assert server._store_state_error_code is None and len(read(tmp_path / 'state.json')['personal_chats']) == 2
    kept, = tmp_path.glob('state.json.unreadable-*')
    assert kept.read_bytes() == b'{"letters": ['


@pytest.mark.skipif(os.name != 'nt', reason='Windows file sharing')
def test_a_file_another_program_really_holds_is_left_alone_and_read_once_it_lets_go(server, tmp_path):
    import ctypes
    newest, older = two_versions(server, tmp_path)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    handle = kernel.CreateFileW(str(tmp_path / 'state.json'), 0x80000000, 0, None, 3, 0, None)   # shared with nobody
    assert handle not in (None, ctypes.c_void_p(-1).value)
    try:
        server._load_store_state(waits=(0, 0))
        chat_service_rows = server.store.personal_chats     # the service starts after this and keeps the list
        with pytest.raises(server.StoreStateUnavailable):
            server._persist_store_state()
        chat_service_rows.append({'letter_id': 'came-meanwhile', 'content': '在吗'})
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))
    assert (tmp_path / 'state.json').read_bytes() == newest and not [*tmp_path.glob('*.unreadable-*')]
    upkeep(server)
    assert server.store.personal_chats is chat_service_rows and server._store_state_error_code is None
    chat_service_rows.append({'letter_id': 'later', 'content': '还在'})
    server._persist_store_state()
    assert [row['letter_id'] for row in read(tmp_path / 'state.json')['personal_chats']] == [
        'chat-0', 'chat-1', 'chat-2', 'came-meanwhile', 'later']


def send_letter(server, content, path='/toy/letter/send'):
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    async def send():
        app = web.Application()
        app.router.add_route('*', '/{tail:.*}', server.handler)
        async with TestClient(TestServer(app, access_log=None)) as client:
            response = await client.post(path, json=content if isinstance(content, dict) else {'content': content})
            return response.status, await response.json()
    return asyncio.run(send())


def test_chats_that_come_after_a_letter_failed_on_a_full_disk_are_in_the_file_and_there_after_a_restart(
        server, monkeypatch, tmp_path):
    from runtime.personal_chat.events import PersonalMessage
    from runtime.personal_chat.service import PersonalChatService
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *args, **kwargs: None)
    server.store.personal_chats[:] = chats(2)
    server._persist_store_state()
    async def unused(*args):
        raise AssertionError('nothing is answered here')
    def chat_service():
        return PersonalChatService(server.store.personal_chats, server._persist_store_state_async, unused, unused,
                                   {'qq': ('a', 'owner')})
    service, original = chat_service(), server._atomic_write_store_file
    def message(number):
        return PersonalMessage('qq', 'a', 'owner', f'm{number}', f'第{number}条')
    def full_disk(path, data):
        raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    assert send_letter(server, 'a letter on a full disk')[0] == 503
    for number in (1, 2, 3):
        with pytest.raises(server.StoreStateUnavailable):
            asyncio.run(service.ingest(message(number)))
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    upkeep(server)                                        # room again, and nobody writes anything
    came = ['第1条', '第2条', '第3条']
    assert [row['content'] for row in read(tmp_path / 'state.json')['personal_chats'][2:]] == came
    asyncio.run(service.ingest(message(4)))               # the running service still adds to the list that is saved
    server.store = server.Store()
    server._load_store_state()
    assert [row['content'] for row in server.store.personal_chats[2:]] == [*came, '第4条'] and server.store.letters == []
    assert {row['delivery_status'] for row in server.store.personal_chats[2:]} == {'RECEIVED'}     # to be answered


def test_a_letter_that_cannot_be_saved_does_not_take_unsaved_chats_and_replies_with_it(server, monkeypatch, tmp_path):
    """The file was read again after the failed save: messages it did not hold yet were gone, and the chat service went
    on adding to a list that no save looks at."""
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *args, **kwargs: None)
    writing = {'letter_id': 'in-work', 'content': '', 'origin': 'proactive', 'letter_status': 'PROCESSING',
               'created_at': NOW}                         # one she writes on her own
    server.store.letters[:] = [writing]
    server.store.personal_chats[:] = chats(2)
    server._persist_store_state()
    chat_service_rows, original = server.store.personal_chats, server._atomic_write_store_file
    def full_disk(path, data):
        raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    chat_service_rows.append({'letter_id': 'unsaved', 'content': '磁盘满的时候发的'})
    with pytest.raises(server.StoreStateUnavailable):
        server._persist_store_state()
    status, answer = send_letter(server, 'a letter on a full disk')
    assert status == 503 and answer['data']['error_code'] == 'STORE_STATE_UNAVAILABLE'
    chat_service_rows.append({'letter_id': 'after', 'content': '之后又发的'})
    writing.update(letter_status='COMPLETED', reply_text='写好的信')     # it was being written all the while
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    upkeep(server)
    saved = read(tmp_path / 'state.json')
    assert [row['letter_id'] for row in saved['personal_chats']] == ['chat-0', 'chat-1', 'unsaved', 'after']
    assert [(row['letter_id'], row.get('reply_text')) for row in saved['letters']] == [('in-work', '写好的信')]


def test_closing_the_client_does_not_wait_for_a_save_that_is_failing(server, monkeypatch):
    writing, go_on = threading.Event(), threading.Event()
    def slow_full_disk(path, data):
        writing.set()
        go_on.wait(5)
        raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', slow_full_disk)
    monkeypatch.setattr(server, '_store_state_error_code', server._SaveFailed('STORE_STATE_UNAVAILABLE'))
    async def scenario():
        loop = asyncio.create_task(server._store_upkeep_loop(.01))
        await asyncio.to_thread(writing.wait, 5)
        loop.cancel()
        await asyncio.sleep(.05)
        go_on.set()
        done, _ = await asyncio.wait({loop}, timeout=3)
        stopped = loop in done and loop.cancelled()
        loop.cancel()
        return stopped
    assert asyncio.run(scenario())


def test_an_unexpected_error_does_not_end_the_upkeep_loop(server, monkeypatch, capsys):
    rounds = []
    def renew(root):
        rounds.append(root)
        if len(rounds) == 1:
            raise KeyError('a bug')
    monkeypatch.setattr(server, '_renew_store_backup', renew)
    upkeep(server)
    assert len(rounds) > 1
    logged = capsys.readouterr().out
    assert 'store_upkeep_failed' in logged and 'STORE_UPKEEP_KEYERROR' in logged and 'a bug' not in logged


def upkeep(server, seconds=.3):
    async def scenario():
        loop = asyncio.create_task(server._store_upkeep_loop(.02))
        await asyncio.sleep(seconds)
        loop.cancel()
        await asyncio.gather(loop, return_exceptions=True)
    asyncio.run(scenario())


def test_a_failed_save_is_repeated_when_the_disk_has_room_and_nobody_writes(server, monkeypatch, tmp_path):
    server.store.personal_chats[:] = chats(3)
    server._persist_store_state()
    original, tries = server._atomic_write_store_file, []
    def full_disk(path, data):
        tries.append(path.name)
        if len(tries) < 3:
            raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    server.store.settings['kept'] = 1
    with pytest.raises(server.StoreStateUnavailable):
        server._persist_store_state()
    upkeep(server)
    assert tries == ['state.json'] * 3 + ['state.json.bak'] and server._store_state_error_code is None
    assert read(tmp_path / 'state.json')['settings'] == read(tmp_path / 'state.json.bak')['settings'] == {'kept': 1}


def test_the_backup_catches_up_without_another_save_and_then_nothing_is_written(server, monkeypatch, tmp_path):
    monkeypatch.setattr(server, '_STORE_BACKUP_BIG', 1000)
    server.store.personal_chats[:] = chats(400)
    server._persist_store_state()
    server.store.settings['tick'] = 1
    asyncio.run(server._persist_store_state_async())
    writes = count_writes(server, monkeypatch)
    upkeep(server, .1)
    assert writes == []                                # the last backup is not a minute old yet
    monkeypatch.setattr(server, '_store_backup_at', time.monotonic() - 61)
    upkeep(server)
    assert writes == ['state.json.bak'] and read(tmp_path / 'state.json.bak')['settings'] == {'tick': 1}


def test_a_backup_that_failed_is_written_by_the_next_save_even_without_a_change(server, monkeypatch, tmp_path):
    server.store.personal_chats[:] = chats(3)
    original = server._atomic_write_store_file
    def no_backup(path, data):
        if path.name.endswith('.bak'):
            raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', no_backup)
    server._persist_store_state()                       # the store itself is saved: no error for the caller
    assert not (tmp_path / 'state.json.bak').exists() and server._store_state_error_code is None
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    writes = count_writes(server, monkeypatch)
    server._persist_store_state()
    assert writes == ['state.json.bak'] and read(tmp_path / 'state.json.bak') == read(tmp_path / 'state.json')


@pytest.mark.parametrize('origin', ['user', 'proactive'])
def test_a_letter_read_after_its_video_came_stays_read_after_a_restart(server, monkeypatch, tmp_path, origin):
    """The finished video marks its letter as new again; reading it was only kept in memory."""
    monkeypatch.setattr(server, '_refresh_proactive_context', lambda: None)
    server.store.letters.append(dict(letter_id='video', content='你好', reply_text='看看这个', letter_status='COMPLETED',
        audit_status=2, origin=origin, created_at=int(NOW) - 60, video_completed_at=NOW, is_read=0,
        reply_mode='text_letter', media_status='NOT_REQUESTED'))
    server._persist_store_state()
    async def opened():
        return await server.route('GET', '/toy/letter/detail', {}, {'letter_id': 'video'})
    assert asyncio.run(opened())['code'] == 0
    assert read(tmp_path / 'state.json')['letters'][0]['is_read'] == 1
    writes = count_writes(server, monkeypatch)
    asyncio.run(opened())
    assert writes == []
    server.store.letters[0]['is_read'] = 0              # a full disk does not keep the letter closed
    def full_disk(path, data): raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    server.store.settings['changed'] = 1
    assert asyncio.run(opened())['code'] == 0


def test_why_a_picture_from_qq_was_not_seen_is_in_the_file(server, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from runtime import image_understanding
    async def slow(url, target): raise TimeoutError()
    monkeypatch.setattr(image_understanding, '_download_qq_image', slow)
    monkeypatch.setattr(image_understanding, '_DOWNLOAD_PAUSE', 0)
    server.store.personal_chats[:] = chats(1)
    server._persist_store_state()
    event = SimpleNamespace(images=[('a', 'https://multimedia.nt.qq.com.cn/x')])
    asyncio.run(image_understanding.understand_incoming(server, event, server.store.personal_chats[0]))
    saved = read(tmp_path / 'state.json')['personal_chats'][0]
    assert saved['incoming_image_status'] == 'PARTIAL' and saved['incoming_image_reasons'] == ['QQ_IMAGE_TimeoutError']


PIANO = dict(title='夜曲', composer=None, key=None, tempo_bpm=72, seconds=30, section='开头')
SEEN = {'source': 'generated', 'summary': '一只猫', 'sha256': 'a' * 64,
        'observed_at': '2026-12-01T00:00:00+00:00', 'evidence_kind': 'visual_observation'}


@pytest.mark.parametrize('count', [12, 3000])
def test_an_idle_minute_costs_no_disk_writes_whatever_the_history_holds(server, monkeypatch, tmp_path, count):
    """An old store, small and big, with recordings, pictures and stickers: once each row has settled, the recovery
    pass and the upkeep loop neither write the files nor turn the history into text."""
    from types import SimpleNamespace
    from runtime.personal_chat import backend
    from runtime.private_world.daily_life import DailyLifeStore
    done = dict(letter_status='COMPLETED', reply_text='好' * 200, private_world_status='COMMITTED',
                daily_life_status='COMMITTED', legacy_memory_delivered=True, candidate_delivery_status='CREATED')
    rows = server.store.personal_chats
    rows[:] = chats(count, **done)
    photo = dict(image_delivery_status='DELIVERED', image_status='COMPLETED', prepared_image=str(tmp_path / 'p.png'),
                 image_world_status='PENDING')
    for row in rows[:3]:
        row.update(piano_delivery_status='DELIVERED', piano_status='COMPLETED', piano_meta=dict(PIANO),
                   piano_input={'source': 'midi'}, piano_notice_status='DELIVERED')
    rows[3].update(photo, image_description=dict(SEEN))                       # recognised, and kept in her world
    rows[4].update(photo, image_description_attempts=3, image_description_retry_status='TERMINAL_REJECTION')
    rows[5].update(incoming_image_status='COMPLETED', incoming_image_observations=[
        dict(SEEN, source='user', input_id='b' * 64)])                        # sent by the user
    rows[6].update(incoming_image_status='PARTIAL', incoming_image_reasons=['QQ_IMAGE_TimeoutError'])
    rows[7].update(sticker_id='wave', sticker_status='DELIVERED')
    server.store.letters[:] = [dict(letter_id=f'letter-{i}', letter_status='COMPLETED', reply_text='信', is_read=1,
                                    created_at=NOW - 9e5) for i in range(count // 10)]
    monkeypatch.setattr(server, 'daily_life_runtime', SimpleNamespace(store=DailyLifeStore(tmp_path / 'life.sqlite3')))
    monkeypatch.setattr(server, '_STORE_BACKUP_SECONDS', 0)
    written, small, captured = [], [], []
    original, capture = server._atomic_write_store_file, server._submit_store_state
    def write(path, data):
        (written if path.name.startswith('state.json') else small).append(len(data))
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', write)
    monkeypatch.setattr(server, '_submit_store_state', lambda full=True: (captured.append(1), capture(full))[1])
    passes = []
    async def scenario():
        async def commit_all():
            for row in list(rows):
                await backend.recoverable_commit(server, row)
            passes.append((len(written), len(captured)))
        runtime = dict(stop=asyncio.Event(), service=SimpleNamespace(recover=commit_all), status={}, errors={})
        tasks = [asyncio.create_task(backend._recover_chat_loop(server, runtime, interval_seconds=.01)),
                 asyncio.create_task(server._store_upkeep_loop(.01))]
        while len(passes) < 8:                                                # four minutes of recovery passes
            await asyncio.sleep(.02)
        runtime['stop'].set()
        await tasks[0]
        tasks[1].cancel()
        await asyncio.gather(tasks[1], return_exceptions=True)
        assert runtime['errors'] == {}
    asyncio.run(scenario())
    assert written and passes[-1] == passes[3], passes                       # it settled, and then nothing at all
    assert read(tmp_path / 'state.json')['personal_chats'] == rows
    assert read(tmp_path / 'state.json.bak') == read(tmp_path / 'state.json')
    assert all(row['piano_completed_at'] for row in rows[:3])
    assert sum(small) < 2000 * len(small)                                    # the status file of a pass, a few hundred bytes


def test_a_full_disk_does_not_end_the_recovery_loop(server, monkeypatch):
    from types import SimpleNamespace
    from runtime.personal_chat import backend
    def full_disk(path, data): raise server.StoreStateUnavailable(server.StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    passes = []
    async def scenario():
        async def recover(): passes.append(1)
        runtime = dict(stop=asyncio.Event(), service=SimpleNamespace(recover=recover), status={}, errors={})
        loop = asyncio.create_task(backend._recover_chat_loop(server, runtime, interval_seconds=.01))
        await asyncio.sleep(.2)
        runtime['stop'].set()
        await loop
    asyncio.run(scenario())
    assert len(passes) > 2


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
