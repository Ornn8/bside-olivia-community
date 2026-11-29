"""Photos the service generated and charged but this client never got are fetched once more (11-30).

A photo marked FAILED before 2.5.28 although the service had settled it (the client last saw the task succeeded and kept the
receipt) is fetched again at start-up and every hour for 7 days; what arrives is sent after one line. One revival per photo.
python -m pytest tests/http/test_photo_revival_1130.py -q"""
import asyncio
import io
import time
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image

from runtime import image_reply, image_understanding
from runtime.personal_chat import backend
from runtime.personal_chat.events import PersonalMessage
from runtime.personal_chat.service import PersonalChatService, photo_revive_text
from tests.http.test_image_reply_recovery import PLAN

ACCOUNT, OWNER = 'acct-1', 'owner-1'
BINDING = PersonalMessage('qq', ACCOUNT, OWNER, '', '').binding_id
TASK = 'b2' * 16
LINE = '之前那张照片其实已经拍好了，当时没发到你这儿，现在补给你。'


def failed_row(**kw):
    return {'letter_id': 'reply-one', 'channel': 'qq', 'binding_id': BINDING, 'created_at': time.time() - 3600, 'content': 'photo?',
            'reply_text': 'Here', 'image_status': 'FAILED', 'image_cloud_status': 'succeeded', 'image_cloud_task_id': TASK,
            'image_receipt_required': True, 'image_error_code': 'GPU_DOWNLOAD_FAILED', 'delivery_status': 'FAILED', **kw}


class Sender:
    def __init__(self, available=True, fail_image=False):
        self.texts, self.images, self.available, self.fail_image = [], [], available, fail_image

    async def __call__(self, text):
        self.texts.append(text)
        return 'ack-text'

    async def image(self, path):
        if self.fail_image:
            raise RuntimeError('QQ_SEND_FAILED')
        self.images.append(path)
        return 'ack-image'

    def is_available(self):
        return self.available


def service(rows, prepare, persisted=None):
    persisted = [] if persisted is None else persisted
    svc = PersonalChatService(rows, lambda: persisted.append(1), None, None, {'qq': (ACCOUNT, OWNER)}, prepare_photo=prepare)
    return svc


def prepare_ok(path='/tmp/revived.png'):
    async def prepare(work, send):
        work.update(image_status='COMPLETED', prepared_image=path)
    return prepare


def prepare_fail(code):
    async def prepare(work, send):
        work.update(image_status='FAILED', image_error_code=code)
    return prepare


def run(coro):
    return asyncio.run(coro)


def test_a_failed_paid_photo_is_fetched_again_and_sent_after_one_line_once():
    row = failed_row()
    svc, send = service([row], prepare_ok()), Sender()
    assert run(svc.revive_photos('qq', send)) == 1
    assert send.texts == [LINE] and send.images == ['/tmp/revived.png']
    assert row['image_revive'] == 'DONE' and row['image_revive_receipt'] == 'ack-image'
    assert row['image_status'] == 'FAILED' and row['delivery_status'] == 'FAILED'          # the turn's own record is untouched
    assert run(svc.revive_photos('qq', send)) == 0 and send.images == ['/tmp/revived.png']  # once


def test_the_line_has_no_money_refund_or_code_in_it():
    text = photo_revive_text()
    assert text == LINE and not any(word in text for word in ('扣', '退', '¥', '错误码', '元'))


@pytest.mark.parametrize('change', [
    {'created_at': time.time() - 8 * 86400},                 # older than 7 days
    {'image_cloud_status': 'failed'},                         # the service never made it
    {'image_cloud_status': None},
    {'image_receipt_required': False},                        # no receipt kept
    {'image_status': 'COMPLETED'},
    {'image_delivery_status': 'DELIVERED'},
    {'image_delivery_status': 'UNKNOWN'},
    {'binding_id': 'someone-else'},
    {'superseded_by': 'x'},
    {'image_revive': 'DONE'},
    {'image_revive': 'GAVE_UP'},
    {'image_revive_rounds': 3}])
def test_only_the_right_photos_are_revived(change):
    row = failed_row(**change)
    svc, send = service([row], prepare_ok()), Sender()
    assert run(svc.revive_photos('qq', send)) == 0 and not send.texts and not send.images


def test_a_failure_on_the_network_is_tried_again_an_hour_later_three_times_and_never_mentioned():
    row = failed_row()
    svc, send = service([row], prepare_fail('GPU_CONNECTION_FAILED')), Sender()
    for expected in ('TRYING', 'TRYING', 'GAVE_UP'):
        assert run(svc.revive_photos('qq', send)) == 0
        assert row['image_revive'] == expected
    assert row['image_revive_rounds'] == 3 and row['image_revive_code'] == 'GPU_CONNECTION_FAILED'
    assert run(svc.revive_photos('qq', send)) == 0
    assert not send.texts and not send.images


def test_a_result_that_cannot_be_used_is_given_up_at_once_without_a_word():
    row = failed_row()
    svc, send = service([row], prepare_fail('IMAGE_OUTPUT_INVALID')), Sender()
    assert run(svc.revive_photos('qq', send)) == 0
    assert row['image_revive'] == 'GAVE_UP' and row['image_revive_code'] == 'IMAGE_OUTPUT_INVALID'
    assert not send.texts and not send.images


def test_nothing_happens_while_the_connection_is_down_and_a_dropped_connection_is_not_a_try():
    row = failed_row()
    svc = service([row], prepare_ok())
    assert run(svc.revive_photos('qq', Sender(available=False))) == 0 and 'image_revive' not in row
    dropped = Sender()
    async def prepare(work, send):
        work.update(image_status='COMPLETED', prepared_image='/tmp/revived.png')
        dropped.available = False
    svc = service([row], prepare)
    assert run(svc.revive_photos('qq', dropped)) == 0
    assert row['image_revive'] == 'TRYING' and row['image_revive_rounds'] == 0 and not dropped.images and not dropped.texts


def test_a_photo_whose_send_failed_is_never_sent_again():
    row = failed_row()
    svc, send = service([row], prepare_ok()), Sender(fail_image=True)
    with pytest.raises(RuntimeError):
        run(svc.revive_photos('qq', send))
    assert row['image_revive'] == 'UNKNOWN' and send.texts == [LINE]
    good = Sender()
    assert run(svc.revive_photos('qq', good)) == 0 and not good.images and not good.texts


def test_a_photo_the_normal_delivery_is_working_on_is_left_alone():
    row = failed_row()
    svc, send = service([row], prepare_ok()), Sender()
    svc.photo_tasks['reply-one'] = object()
    assert run(svc.revive_photos('qq', send)) == 0 and not send.images


def test_the_loop_runs_a_pass_at_once_and_a_new_connection_replaces_it(monkeypatch):
    async def scenario():
        row = failed_row()
        svc, first, second = service([row], prepare_ok()), Sender(), Sender()
        svc.start_photo_revival('qq', first)
        await asyncio.sleep(0.05)
        assert first.images == ['/tmp/revived.png']
        old = svc.revive_tasks['qq']
        svc.start_photo_revival('qq', second)
        await asyncio.sleep(0.05)
        assert old.cancelled() or old.done()
        assert svc.revive_tasks['qq'] is not old and not second.images                 # nothing left to send
        svc.revive_tasks['qq'].cancel()
    run(scenario())


# --- the whole path with the real client code against an HTTP fake of the service --------------------------------------------------
def _png():
    buffer = io.BytesIO()
    Image.new('RGB', (768, 1024), 'gray').save(buffer, format='PNG')
    return buffer.getvalue()


def test_a_photo_that_gave_up_on_the_network_arrives_at_the_next_start(tmp_path, monkeypatch):
    async def scenario():
        hits = {'submit': 0, 'dl': 0}
        down = {'on': True}
        async def caps(request):
            return web.json_response({'kinds': ['image'], 'shared_assets': []})
        async def submit(request):
            hits['submit'] += 1
            return web.json_response({'task_id': TASK, 'status': 'queued'})
        async def status(request):
            return web.json_response({'task_id': TASK, 'status': 'succeeded', 'stage': 'completed', 'outputs': [{'url': str(request.url.with_path('/dl/photo.png'))}],
                                      'billing': {'price_status': 'settled', 'amount_cents': 25}})
        async def download(request):
            hits['dl'] += 1
            return web.Response(status=500) if down['on'] else web.Response(body=_png(), content_type='image/png')
        app = web.Application()
        app.router.add_get('/v1/capabilities', caps); app.router.add_post('/v1/tasks', submit)
        app.router.add_get('/v1/tasks/{id}', status); app.router.add_get('/dl/photo.png', download)
        gpu = TestServer(app)
        await gpu.start_server()
        try:
            monkeypatch.setenv('OLIVIA_GPU_API_URL', str(gpu.make_url('/')).rstrip('/'))
            monkeypatch.setenv('OLIVIA_GPU_API_KEY', 'synthetic-only')
            async def tools(**kwargs):
                return [SimpleNamespace(name='plan_reply_photo', arguments=dict(PLAN))]
            async def describe(*a, **kw):
                return {'source': 'generated', 'summary': 'A coffee mug'}
            monkeypatch.setattr(image_understanding, 'describe_image', describe)
            server = SimpleNamespace(video_reply_settings_store=SimpleNamespace(image_snapshot=lambda: {'enabled': True, 'resolution': '1K'}),
                letters_adapter=SimpleNamespace(gateway=SimpleNamespace(complete_with_tools=tools)),
                _persist_store_state=lambda: None, _state_root=lambda: tmp_path, media_semaphore=asyncio.Semaphore(1), PORT=1234)
            async def sleep(seconds):
                return None
            row = {'letter_id': 'reply-one', 'channel': 'qq', 'binding_id': BINDING, 'created_at': time.time() - 3600,
                   'content': 'photo?', 'reply_text': 'Here'}
            # 1. the old client: the photo is generated and charged, the download never works -> FAILED (as before 2.5.28)
            monkeypatch.setattr(image_reply, '_SETTLED_MAX_FAILURES', 1)
            monkeypatch.setattr(image_reply.asyncio, 'sleep', sleep)
            await image_reply.prepare(server, row, 'photo?', 'Here', channel='qq')
            assert row['image_status'] == 'FAILED' and row['image_cloud_status'] == 'succeeded' and row['image_receipt_required'] is True
            for key in ('image_charge', 'image_retry_notice_due'):                  # a row written by the old client has no price on it
                row.pop(key, None)
            hits['dl'] = 0
            # 2. the new client starts: the service answers now
            down['on'] = False
            monkeypatch.undo()
            monkeypatch.setenv('OLIVIA_GPU_API_URL', str(gpu.make_url('/')).rstrip('/'))
            monkeypatch.setenv('OLIVIA_GPU_API_KEY', 'synthetic-only')
            monkeypatch.setattr(image_understanding, 'describe_image', describe)
            svc = PersonalChatService([row], lambda: None, None, None, {'qq': (ACCOUNT, OWNER)},
                                      prepare_photo=lambda work, send: backend.prepare_chat_photo(server, work, send))
            send = Sender()
            assert await svc.revive_photos('qq', send) == 1
            assert send.texts == [LINE] and len(send.images) == 1
            assert hits['submit'] == 1 and hits['dl'] == 1                              # the same paid order, fetched once
            assert row['image_revive'] == 'DONE' and row['image_status'] == 'FAILED'
        finally:
            await gpu.close()
    run(scenario())
