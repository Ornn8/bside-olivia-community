"""The whole client path against a real HTTP service: a photo the service generated and charged, whose download fails
five times, still arrives (11-30). Nothing is stubbed in remote_generation: the task view's billing block really goes through
the client's response cleaning, the row records the price, and the retry policy reads it."""
import asyncio
import io
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image

from runtime import image_reply, image_understanding
from tests.http.test_image_reply_recovery import PLAN

TASK = 'a1' * 16


def _png():
    buffer = io.BytesIO()
    Image.new('RGB', (768, 1024), 'gray').save(buffer, format='PNG')
    return buffer.getvalue()


async def _service(hits, fails, billing):
    async def caps(request):
        return web.json_response({'kinds': ['image'], 'shared_assets': []})

    async def submit(request):
        hits['submit'] += 1
        return web.json_response({'task_id': TASK, 'status': 'queued'})

    async def status(request):
        hits['status'] += 1
        out = {'task_id': TASK, 'status': 'succeeded', 'stage': 'completed', 'outputs': [{'url': str(request.url.with_path('/dl/photo.png'))}]}
        if billing is not None:
            out['billing'] = billing
        return web.json_response(out)

    async def download(request):
        hits['dl'] += 1
        if hits['dl'] <= fails:
            return web.Response(status=500)
        return web.Response(body=_png(), content_type='image/png')

    app = web.Application()
    app.router.add_get('/v1/capabilities', caps)
    app.router.add_post('/v1/tasks', submit)
    app.router.add_get('/v1/tasks/{id}', status)
    app.router.add_get('/dl/photo.png', download)
    server = TestServer(app)
    await server.start_server()
    return server


@pytest.mark.parametrize(('billing', 'status_after', 'told'), [
    ({'price_status': 'settled', 'amount_cents': 25, 'mode': 'money'}, 'COMPLETED', 1),
    (None, 'FAILED', 0)])
def test_a_download_that_fails_five_times_is_recovered_only_for_a_photo_the_service_charged(tmp_path, monkeypatch, billing, status_after, told):
    async def scenario():
        hits = {'submit': 0, 'status': 0, 'dl': 0}
        service = await _service(hits, 5, billing)
        try:
            monkeypatch.setenv('OLIVIA_GPU_API_URL', str(service.make_url('/')).rstrip('/'))
            monkeypatch.setenv('OLIVIA_GPU_API_KEY', 'synthetic-only')
            async def tools(**kwargs):
                return [SimpleNamespace(name='plan_reply_photo', arguments=dict(PLAN))]
            async def describe(*a, **kw):
                return {'source': 'generated', 'summary': 'A coffee mug'}
            monkeypatch.setattr(image_understanding, 'describe_image', describe)
            server = SimpleNamespace(video_reply_settings_store=SimpleNamespace(image_snapshot=lambda: {'enabled': True, 'resolution': '1K'}),
                letters_adapter=SimpleNamespace(gateway=SimpleNamespace(complete_with_tools=tools)),
                _persist_store_state=lambda: None, _state_root=lambda: tmp_path, media_semaphore=asyncio.Semaphore(1), PORT=1234)
            row = {'letter_id': 'reply-one'}
            told_lines = []
            async def on_retry():
                told_lines.append('told')
            async def sleep(seconds):
                row['image_retry_at'] = 0
            monkeypatch.setattr(image_reply.asyncio, 'sleep', sleep)
            await image_reply.prepare(server, row, 'coffee?', 'Here', on_retry=on_retry)
            assert row['image_status'] == status_after
            assert hits['submit'] == 1                              # one paid order, fetched again, never a second one
            assert (len(told_lines) >= 1) == bool(told)             # the hook is offered every retry of a paid photo; the row key makes it one line
            if status_after == 'COMPLETED':
                assert row['image_charge'] == {'price_status': 'settled', 'amount_cents': 25}
                assert hits['dl'] == 6
            else:
                assert row['image_error_code'] == 'GPU_DOWNLOAD_FAILED' and hits['dl'] == 4
        finally:
            await service.close()
    asyncio.run(scenario())
