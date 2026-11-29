"""A photo the service already generated and charged is fetched again for about an hour and she is told once (11-30).

Before: 4 tries in about 35 seconds, then FAILED for ever (a file that did not pass the local check was never fetched again), and
the notice said it had not come out. 8 photos in 7 days (¥0.25 each) were settled by the service and never acknowledged.
python -m pytest tests/http/test_photo_settled_retry_1130.py -q"""
import asyncio

import pytest

from runtime import image_reply, remote_generation
from runtime.personal_chat.service import photo_failure_text, photo_notice, photo_retry_text
from tests.http.test_image_reply_recovery import setup

SETTLED = {'price_status': 'settled', 'amount_cents': 25}


def _with_charge(monkeypatch, charge):
    base = remote_generation.RemoteGeneration

    class Cloud(base):
        async def request(self, action, data):
            result = await super().request(action, data)
            if action in ('submit', 'status') and isinstance(result, dict) and charge is not None:
                result = {**result, 'charge': charge}
            return result
    monkeypatch.setattr(remote_generation, 'RemoteGeneration', Cloud)


async def _rounds(server, row, n):
    for _ in range(n):
        row['image_retry_at'] = 0
        await image_reply._prepare_once(server, row, 'coffee?', 'Here')
        if row['image_status'] != 'RETRY_PENDING':
            break


def test_a_settled_photo_survives_more_than_four_failed_fetches_and_gives_up_after_thirteen(tmp_path, monkeypatch):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure='always')
        _with_charge(monkeypatch, SETTLED)
        await _rounds(server, row, 4)
        assert row['image_status'] == 'RETRY_PENDING' and row['image_generation_failures'] == 4      # unsettled: FAILED here
        await _rounds(server, row, 20)
        assert row['image_status'] == 'FAILED' and row['image_generation_failures'] == 13
        assert row['image_error_code'] == 'GPU_CONNECTION_FAILED'
        assert len(calls['submits']) == 1                                      # the same paid order every time
        text = photo_failure_text(row)
        assert '已经生成并扣费 ¥0.25' in text and '再试一下' not in text
    asyncio.run(scenario())


def test_an_unsettled_photo_keeps_the_old_four_tries(tmp_path, monkeypatch):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure='always')
        _with_charge(monkeypatch, None)
        await _rounds(server, row, 10)
        assert row['image_status'] == 'FAILED' and row['image_generation_failures'] == 4
        assert 'image_retry_notice_due' not in row
    asyncio.run(scenario())


@pytest.mark.parametrize(('charge', 'failures'), [(SETTLED, 3), (None, 1)])
def test_a_file_that_fails_the_local_check_is_fetched_again_only_when_it_was_paid(tmp_path, monkeypatch, charge, failures):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure=None)
        row['image_reply_settings'] = {'enabled': True, 'resolution': '2K'}      # the gray 768x1024 test picture is too small for 2K
        _with_charge(monkeypatch, charge)
        await _rounds(server, row, 20)
        assert row['image_status'] == 'FAILED' and row['image_error_code'] == 'IMAGE_OUTPUT_INVALID'
        assert row['image_generation_failures'] == failures
    asyncio.run(scenario())


def test_she_is_told_once_while_a_paid_photo_is_fetched_again_and_it_arrives(tmp_path, monkeypatch):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure='download')      # the first fetch fails, the second works
        _with_charge(monkeypatch, SETTLED)
        sent = []
        async def send(text):
            sent.append(text)
            return 'ack'
        async def on_retry():
            await photo_notice(row, send, lambda: None, 'retry', photo_retry_text(row))
        async def sleep(seconds):
            row['image_retry_at'] = 0
        monkeypatch.setattr(image_reply.asyncio, 'sleep', sleep)
        await image_reply.prepare(server, row, 'coffee?', 'Here', on_retry=on_retry)
        assert row['image_status'] == 'COMPLETED'
        assert sent == ['照片已经生成并扣费 ¥0.25，但还没发出去，正在补发。']
    asyncio.run(scenario())


def test_the_notice_goes_out_once_even_when_the_fetch_keeps_failing(tmp_path, monkeypatch):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure='always')
        _with_charge(monkeypatch, SETTLED)
        sent = []
        async def send(text):
            sent.append(text)
            return 'ack'
        async def on_retry():
            await photo_notice(row, send, lambda: None, 'retry', photo_retry_text(row))
        async def sleep(seconds):
            row['image_retry_at'] = 0
        monkeypatch.setattr(image_reply.asyncio, 'sleep', sleep)
        await image_reply.prepare(server, row, 'coffee?', 'Here', on_retry=on_retry)
        assert row['image_status'] == 'FAILED' and len(sent) == 1
    asyncio.run(scenario())


def test_nothing_is_said_when_nothing_was_charged():
    assert photo_retry_text({'image_charge': {'price_status': 'not_charged'}}) == ''
    assert photo_retry_text({}) == ''


def test_the_qq_delivery_sends_the_notice_for_a_photo_she_asked_for_and_not_for_a_casual_one(tmp_path, monkeypatch):
    from runtime.personal_chat import backend
    async def scenario(primary):
        server, row, calls = setup(tmp_path, monkeypatch, failure='download')
        row.update(letter_id='reply-one', contact_id=None, content='coffee?', reply_text='Here')
        _with_charge(monkeypatch, SETTLED)
        monkeypatch.setattr('runtime.image_reply.is_companion_image', lambda r: primary)
        async def persist(srv):
            return None
        monkeypatch.setattr(backend, 'persist_chat', persist)
        async def sleep(seconds):
            row['image_retry_at'] = 0
        monkeypatch.setattr(image_reply.asyncio, 'sleep', sleep)
        sent = []
        async def send(text):
            sent.append(text)
            return 'ack'
        await backend.prepare_chat_photo(server, row, send)
        assert row['image_status'] == 'COMPLETED'
        return sent
    assert asyncio.run(scenario(True)) == ['照片已经生成并扣费 ¥0.25，但还没发出去，正在补发。']
    assert asyncio.run(scenario(False)) == []
