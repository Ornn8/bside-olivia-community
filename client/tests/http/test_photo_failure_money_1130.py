"""A failed QQ photo tells her the reason, the error code, and whether she was charged (11-30 fix/photo-retry-settled).

Before: 「照片这次没生成成功，没能发给你。稍后再试一下。」 for every failure, with no code and nothing about money, also when the
service had generated and settled the photo (¥0.25) and only the download / delivery to her failed.
python -m pytest tests/http/test_photo_failure_money_1130.py -q"""
import asyncio

from aiohttp import web
from aiohttp.test_utils import TestServer

from runtime.personal_chat.service import photo_failure_text, photo_money_words
from runtime.remote_generation import RemoteGeneration


def row(**kw):
    return {'image_status': 'FAILED', 'image_cloud_task_id': 'a' * 32, 'image_cloud_status': 'succeeded', **kw}


def test_a_generated_and_settled_photo_that_could_not_be_sent_says_it_was_charged_and_the_code():
    text = photo_failure_text(row(image_charge={'price_status': 'settled', 'amount_cents': 25}, image_error_code='GPU_CONNECTION_FAILED'))
    assert '已经生成并扣费 ¥0.25' in text and '没能发给你' in text and '错误码 GPU_CONNECTION_FAILED' in text
    assert '再试一下' not in text                        # a retry would be a second charge
    assert photo_money_words(row(image_charge={'price_status': 'settled', 'amount_cents': 125}))[0].count('¥1.25') == 1


def test_a_photo_that_was_not_generated_says_nothing_was_charged_and_keeps_the_old_sentence():
    for r in (row(image_cloud_status='failed', image_error_code='GPU_TASK_FAILED'),
              row(image_cloud_status='cancelled'),
              row(image_charge={'price_status': 'not_charged'}, image_error_code='IMAGE_OUTPUT_INVALID'),
              {'image_status': 'FAILED', 'image_error_code': 'GPU_NOT_CONFIGURED'}):          # never submitted
        text = photo_failure_text(r)
        assert text.startswith('照片这次没生成成功，没能发给你。稍后再试一下。') and '这次没有扣费' in text
    assert '错误码 GPU_TASK_FAILED' in photo_failure_text(row(image_cloud_status='failed', image_error_code='GPU_TASK_FAILED'))


def test_unknown_money_is_not_claimed_either_way():
    text = photo_failure_text(row(image_error_code='IMAGE_OUTPUT_INVALID'))       # succeeded, no price known
    assert '扣费' not in text and '没有扣' not in text and '错误码 IMAGE_OUTPUT_INVALID' in text


def test_a_refused_balance_still_asks_for_a_top_up():
    text = photo_failure_text({'image_error_code': 'GPU_INSUFFICIENT_BALANCE'})
    assert text.startswith('照片这次没生成成功，没能发给你。Olivia 可用余额不足，请充值后重试。') and '这次没有扣费' in text


def test_the_service_task_view_gives_the_settled_amount_or_not_charged_and_nothing_else():
    views = {'settled': {'billing': {'price_status': 'settled', 'amount_cents': 25, 'mode': 'money', 'meter': {'secret': 1}}},
             'released': {'billing': {'price_status': 'released', 'amount_cents': None}},
             'not_charged': {'billing': {'price_status': 'not_charged'}},
             'pending': {'billing': {'price_status': 'reserved', 'amount_cents': None}},
             'bad': {'billing': {'price_status': 'settled', 'amount_cents': -5}},
             'none': {}}
    async def scenario():
        async def status(request):
            name = request.query.get('v')
            return web.json_response({'task_id': 'synthetic', 'status': 'succeeded', 'stage': 'completed', **views[name]})
        app = web.Application(); app.router.add_get('/v1/tasks/{id}', status)
        async with TestServer(app) as server:
            api = RemoteGeneration(str(server.make_url('/')), 'synthetic')
            got = {}
            for name in views:
                async def fixed(self, action, method, path, *a, _n=name, **k):
                    return await orig(self, action, method, path + '?v=' + _n, *a, **k)
                orig = RemoteGeneration._request_json
                RemoteGeneration._request_json = fixed
                try:
                    got[name] = (await api.request('status', {'task_id': 'synthetic'})).get('charge')
                finally:
                    RemoteGeneration._request_json = orig
            return got
    got = asyncio.run(scenario())
    assert got == {'settled': {'price_status': 'settled', 'amount_cents': 25}, 'released': {'price_status': 'not_charged'},
                   'not_charged': {'price_status': 'not_charged'}, 'pending': None, 'bad': None, 'none': None}
