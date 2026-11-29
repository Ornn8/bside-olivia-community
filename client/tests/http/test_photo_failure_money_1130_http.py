"""The price the service settled for a photo reaches the row, so a failed delivery can say it was charged (11-30 fix/photo-retry-settled)."""
import asyncio

from runtime import image_reply, remote_generation
from runtime.personal_chat.service import photo_failure_text
from tests.http.test_image_reply_recovery import setup


def _with_charge(monkeypatch, charge):
    base = remote_generation.RemoteGeneration

    class Cloud(base):
        async def request(self, action, data):
            result = await super().request(action, data)
            if action in ('submit', 'status') and isinstance(result, dict) and charge is not None:
                result = {**result, 'charge': charge}
            return result
    monkeypatch.setattr(remote_generation, 'RemoteGeneration', Cloud)


def test_a_photo_settled_by_the_service_but_not_downloadable_says_it_was_charged(tmp_path, monkeypatch):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure='always')
        _with_charge(monkeypatch, {'price_status': 'settled', 'amount_cents': 25})
        await image_reply._prepare_once(server, row, 'coffee?', 'Here')
        assert row['image_charge'] == {'price_status': 'settled', 'amount_cents': 25}
        row['image_status'] = 'FAILED'
        text = photo_failure_text(row)
        assert '已经生成并扣费 ¥0.25' in text and '错误码 GPU_CONNECTION_FAILED' in text and '再试一下' not in text
    asyncio.run(scenario())


def test_a_service_that_reports_no_price_leaves_the_row_and_the_notice_silent_about_money(tmp_path, monkeypatch):
    async def scenario():
        server, row, calls = setup(tmp_path, monkeypatch, failure='always')
        _with_charge(monkeypatch, None)
        await image_reply._prepare_once(server, row, 'coffee?', 'Here')
        assert 'image_charge' not in row
        row['image_status'] = 'FAILED'
        text = photo_failure_text(row)
        assert '扣费' not in text and '没有扣' not in text and '错误码 GPU_CONNECTION_FAILED' in text
    asyncio.run(scenario())
