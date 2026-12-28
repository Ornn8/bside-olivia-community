"""A day lost to a slow or broken service is written later instead of never."""
import asyncio
import time

import pytest

from runtime.diary import diary
from runtime.diary.diary import DiaryStore, MAX_ATTEMPTS, due_days, record_failure
from tests.memory.test_diary import NOW
from tests.memory.test_diary_lost_replies import DAY_KEY, ENTRY, Scripted, fail_once, reopen, run

DAY_SECONDS = 86400


def used_store(tmp_path):
    """The diary of someone who has used the app for a while: the one-time reopenings are behind it."""
    store = DiaryStore(tmp_path / 'diary.db')
    with store._db() as db:
        db.executemany('INSERT INTO diary_settings VALUES (?,?)', [(key, '1') for key, _ in diary.RETRY_ONCE_KEYS])
    return store


def lose(store, day, reason='TimeoutError', days_ago=0.0):
    """All tries of a day used up, the last one days_ago days back."""
    for _ in range(MAX_ATTEMPTS):
        store.failed(day, reason, model='gemini-4-argon')
    age(store, day, days_ago)


def age(store, day, days_ago):
    with store._db() as db:
        db.execute('UPDATE diary_attempts SET last_at=? WHERE day=?', (time.time() - days_ago * DAY_SECONDS, day))


@pytest.mark.parametrize('reason', ['TimeoutError', 'ProviderRetryableError', 'ProviderTimeout'])
def test_a_day_lost_to_a_slow_service_comes_back_a_day_later(tmp_path, reason):
    store = used_store(tmp_path)
    lose(store, DAY_KEY, reason, days_ago=0.9)
    assert DAY_KEY not in due_days(store, NOW)
    age(store, DAY_KEY, 1.1)
    assert due_days(store, NOW)[0] == DAY_KEY
    assert due_days(store, NOW).count(DAY_KEY) == 1              # asked again before the try: still one try


def test_days_lost_before_the_update_and_older_than_the_week_are_written(tmp_path):
    # Four days lost in the last two weeks, two of them no longer among the days that are caught up.
    store = used_store(tmp_path)
    lost = ['2026-09-26', '2026-09-30', '2026-10-05', '2026-10-06']
    for day in lost:
        lose(store, day, days_ago=1.5)
    assert due_days(store, NOW)[:4] == lost


def test_the_later_try_goes_to_another_writer_and_the_day_is_written(tmp_path):
    store = used_store(tmp_path)
    for _ in range(MAX_ATTEMPTS):
        record_failure(store, DAY_KEY, fail_once(store, Scripted(TimeoutError(), model='gemini-4-argon'), offered=None))
        reopen(store)
    age(store, DAY_KEY, 2)
    assert DAY_KEY in due_days(store, NOW)
    writer = Scripted(ENTRY, {'narrator': 'linli'}, model='gemini-4-argon')
    assert run(store, writer) == 'written' and writer.models[0] == 'deepseek-flash'
    assert store.entry(DAY_KEY)['title'] == ENTRY['title'] and DAY_KEY not in due_days(store, NOW)


def test_the_later_tries_are_few_and_one_at_a_time(tmp_path):
    store = used_store(tmp_path)
    lose(store, DAY_KEY, days_ago=30)
    tries = 0
    for _ in range(10):
        if DAY_KEY not in due_days(store, NOW):
            break
        tries += 1
        store.failed(DAY_KEY, 'TimeoutError')
        assert not store.may_attempt(DAY_KEY)                   # one try each time, not three
        assert DAY_KEY not in due_days(store, NOW)              # and the next one waits again
        age(store, DAY_KEY, 30)
    assert tries == len(diary.LATER_WAITS)


def test_other_lost_days_stay_closed(tmp_path):
    store = used_store(tmp_path)
    store.skip('2026-10-01', 'EMPTY_DAY')
    lose(store, '2026-10-02', 'DIARY_REFUSED')                  # three writers refused: asking again buys the same
    lose(store, '2026-10-03', 'PermissionError')
    lose(store, '2026-08-01')                                   # too long ago
    lose(store, '2026-10-04')
    store.delete('2026-10-04')
    lose(store, '2026-10')                                      # a month's memoir is only written when asked for
    for day in ('2026-10-01', '2026-10-02', '2026-10-03', '2026-08-01', '2026-10-04', '2026-10'):
        age(store, day, 40)
    due = due_days(store, NOW)
    assert not {'2026-10-01', '2026-10-02', '2026-10-03', '2026-08-01', '2026-10-04', '2026-10'} & set(due)


def test_the_list_of_writers_is_asked_twice_and_an_older_one_is_better_than_none(monkeypatch):
    import local_server
    from runtime import cloud_events
    answers = [TimeoutError(), {'data': [{'id': 'deepseek-flash'}, {'id': 'gemini-4-argon'}]}]
    calls = []

    async def request(method, path, payload=None):
        calls.append(path)
        answer = answers.pop(0) if answers else TimeoutError()
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(cloud_events, 'request', request)
    monkeypatch.setattr(local_server, '_diary_offered_cache', {'at': 0.0, 'ids': None})
    names = {'deepseek-flash', 'gemini-4-argon'}
    assert asyncio.run(local_server._diary_offered_models()) == names and len(calls) == 2
    local_server._diary_offered_cache['at'] = time.monotonic() - 3600
    assert asyncio.run(local_server._diary_offered_models()) == names and len(calls) == 4
    local_server._diary_offered_cache.update(at=0.0, ids=None)
    assert asyncio.run(local_server._diary_offered_models()) is None
