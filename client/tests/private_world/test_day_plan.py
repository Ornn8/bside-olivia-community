"""A day's authored candidates replace the fixed catalog; Jev still chooses."""
import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from runtime.private_world import day_plan
from runtime.private_world.daily_life import DailyLifeStore

NOW = datetime(2026, 9, 30, 1, tzinfo=timezone.utc)  # 09:00 Shanghai


def draft():
    path = lambda outcome, status='partial': {'obstacle': '第二乐章的分谱记号很乱', 'response': '先用铅笔重新标一遍',
                                              'status': status, 'outcome': outcome}
    activities = [{'kind': kind, 'focus': focus, 'paths': [path(focus + '整理了一半'), path(focus + '做完了', 'completed')]}
                  for kind, focus in (('practice', '乐团分谱第二乐章'), ('reading', '和声学作业第三题'),
                                      ('creative', '随手记的四小节动机'), ('housework', '阳台上的衣物'),
                                      ('walk', '校园东门的银杏道'), ('errand', '菜鸟驿站的快递'))]
    return {'activities': activities, 'meals': {'breakfast': ['楼下的煎饼果子', '二食堂的豆浆油条'],
            'lunch': ['二食堂的番茄牛腩饭', '外卖的酸辣粉'], 'dinner': ['和同学去的麻辣香锅', '三食堂的鸡排饭'],
            'snack': ['便利店的关东煮', '橘子']}}


class Gateway:
    def __init__(self, value=None, fail=False):
        self.calls, self.value, self.fail = [], value or draft(), fail

    async def complete_structured_scoped(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        if self.fail:
            raise RuntimeError('offline')
        return SimpleNamespace(text=json.dumps(self.value, ensure_ascii=False))


def test_plan_is_drafted_once_per_day_with_last_week_as_input(tmp_path):
    store = DailyLifeStore(tmp_path / 'life.db')
    store.publish_day('day:old', {'location': '家里', 'activity': '练琴：乐句衔接', 'note': '在家练琴。'}, [],
                      occurred_at=datetime(2026, 9, 29, 3, tzinfo=timezone.utc), activity_kind='practice')
    gateway = Gateway()
    plan = asyncio.run(day_plan.ensure(store, gateway, now=NOW, persona='音乐专业大学生'))
    again = asyncio.run(day_plan.ensure(store, gateway, now=NOW, persona='音乐专业大学生'))
    assert plan == again and len(gateway.calls) == 1
    packet = json.loads(gateway.calls[0][0][1]['content'])
    assert '练琴：乐句衔接' in packet['recent_week']['activities']
    assert gateway.calls[0][1]['response_format'] == day_plan.FORMAT
    assert day_plan.focuses(plan, 'practice', ('乐句衔接',)) == ('乐团分谱第二乐章',)
    assert day_plan.foods(plan, 'lunch', ('鸡肉盖饭',)) == ('二食堂的番茄牛腩饭', '外卖的酸辣粉')


def test_failed_draft_falls_back_and_does_not_retry_every_refresh(tmp_path):
    store = DailyLifeStore(tmp_path / 'life.db')
    day_plan._FAILED_AT.clear()
    gateway = Gateway(fail=True)
    assert asyncio.run(day_plan.ensure(store, gateway, now=NOW, persona='')) is None
    assert asyncio.run(day_plan.ensure(store, gateway, now=NOW, persona='')) is None
    assert len(gateway.calls) == 1
    assert day_plan.focuses(None, 'practice', ('乐句衔接',)) == ('乐句衔接',)
    day_plan._FAILED_AT.clear()


def test_slow_reasoning_draft_is_still_accepted(tmp_path, monkeypatch):
    # Drafts routinely take minutes; waiting only 60 s discarded paid, finished plans.
    store = DailyLifeStore(tmp_path / 'life.db')
    day_plan._FAILED_AT.clear()
    waited = []
    real_wait_for = asyncio.wait_for
    async def recording_wait_for(call, timeout):
        waited.append(timeout)
        return await real_wait_for(call, timeout)
    monkeypatch.setattr(day_plan.asyncio, 'wait_for', recording_wait_for)
    assert asyncio.run(day_plan.ensure(store, Gateway(), now=NOW, persona='')) is not None
    assert waited == [day_plan.PLAN_TIMEOUT_SECONDS] and waited[0] >= 240


@pytest.mark.parametrize('bad', ['{"activities": [], "meals": {}}', '[[image:linli-01]]'])
def test_invalid_draft_is_rejected(bad):
    with pytest.raises(Exception):
        day_plan.validate(json.loads(bad) if bad.startswith('{') else {**draft(), 'activities': [
            {'kind': 'practice', 'focus': bad, 'paths': draft()['activities'][0]['paths']}] * 6})


def test_world_options_use_the_plan_and_keep_it_out_of_jev_state():
    from runtime.private_world import jev_world
    plan = day_plan.validate(draft())
    data = {'allowed_activity_kinds': ['practice', 'meal'], 'world': {'schedule': {}, 'meals': []},
            'time': NOW.isoformat(), 'day_plan': plan}
    options = jev_world._activities(data)
    assert {value['focus'] for value in options.values() if value['kind'] == 'practice'} == {'乐团分谱第二乐章'}
    assert '二食堂的番茄牛腩饭' in {value['food'] for value in jev_world._meals(data).values()}
    assert 'day_plan' not in jev_world._compact_context({**data, 'persona': '[]', 'recent_life': [], 'projects': []})


def test_episode_uses_todays_authored_outcomes():
    from runtime.private_world import life_episode
    plan = day_plan.validate(draft())
    seen = {}

    class Port:
        async def ask(self, state, questions, *, purpose):
            seen.update(state=state, questions=questions)
            return {'trigger': 'own_activity', 'experience': 'plan_1:ordinary:none'}

    episode = asyncio.run(life_episode.create(Port(), 'day:new', NOW, 'reading',
        {'day_plan': plan, 'selected_activity': {'kind': 'reading', 'focus': '和声学作业第三题'}}))
    assert episode['result']['detail'] == '和声学作业第三题做完了'
    assert set(seen['state']['paths']) == {'plan_0', 'plan_1', 'pause'}


def test_unusable_answers_stop_after_three_in_a_day_and_a_cut_off_one_asks_for_less(tmp_path, monkeypatch):
    """12-14..12-28: DeepSeek plans cut off at 8,192 tokens were written again every hour."""
    from llm_gateway import ProviderProtocolError
    class CutOff(Gateway):
        async def complete_structured_scoped(self, messages, **kwargs):
            self.calls.append((messages, kwargs))
            raise ProviderProtocolError('structured_truncated')
    store, gateway = DailyLifeStore(tmp_path / 'life.db'), CutOff()
    for _ in range(6):
        day_plan._FAILED_AT.clear()      # an hour passed, or the app was started again
        assert asyncio.run(day_plan.ensure(store, gateway, now=NOW, persona='')) is None
    assert len(gateway.calls) == day_plan.MAX_SPOILED
    assert day_plan.SHORTER not in gateway.calls[0][0][0]['content']
    assert all(call[0][0]['content'].endswith(day_plan.SHORTER) for call in gateway.calls[1:])
    day_plan._FAILED_AT.clear()
    tomorrow = Gateway()
    assert asyncio.run(day_plan.ensure(store, tomorrow, now=datetime(2026, 10, 1, 1, tzinfo=timezone.utc), persona='')) is not None
    assert day_plan.SHORTER not in tomorrow.calls[0][0][0]['content']


def test_a_connection_that_failed_does_not_use_up_the_day(tmp_path):
    store, offline = DailyLifeStore(tmp_path / 'life.db'), Gateway(fail=True)
    for _ in range(5):
        day_plan._FAILED_AT.clear()
        assert asyncio.run(day_plan.ensure(store, offline, now=NOW, persona='')) is None
    day_plan._FAILED_AT.clear()
    assert len(offline.calls) == 5
    assert asyncio.run(day_plan.ensure(store, Gateway(), now=NOW, persona='')) is not None


def test_a_model_that_never_answers_is_not_asked_every_hour(tmp_path):
    """12-26..12-28: two accounts asked for 14, 26 and 24 plans a day that Fable or Gemini never answered, one an hour."""
    from llm_gateway import ProviderRetryableError
    class Silent(Gateway):
        async def complete_structured_scoped(self, messages, **kwargs):
            self.calls.append((messages, kwargs))
            raise ProviderRetryableError(504)
    store, gateway = DailyLifeStore(tmp_path / 'life.db'), Silent()
    for _ in range(6):
        day_plan._FAILED_AT.clear()
        assert asyncio.run(day_plan.ensure(store, gateway, now=NOW, persona='')) is None
    day_plan._FAILED_AT.clear()
    assert len(gateway.calls) == day_plan.MAX_SPOILED
    assert day_plan.SHORTER not in gateway.calls[-1][0][0]['content']


def test_only_a_plan_on_the_relay_is_written_with_little_or_no_thinking():
    from llm_gateway import GatewayConfig, GatewayRequestScope, OpenAICompatibleAdapter
    from original_client_relay_api import RELAY_BASE
    def body(model, request_id, base=RELAY_BASE):
        gateway = OpenAICompatibleAdapter(GatewayConfig(base_url=base, model=model))
        return gateway._body(({'role': 'user', 'content': 'x'},), stream=False,
                             scope=GatewayRequestScope.BACKGROUND_REASONING, request_id=request_id)
    assert body('deepseek-flash', 'day-plan:2026-12-28')['reasoning_effort'] == 'none'
    assert body('gemini-4-argon', 'day-plan:2026-12-28')['reasoning_effort'] == 'low'
    assert 'reasoning_effort' not in body('gemini-4-argon', 'personal-chat:1')
    assert 'reasoning_effort' not in body('deepseek-flash', 'diary:2026-12-28')
    assert 'reasoning_effort' not in body('claude-haiku-5-5', 'day-plan:2026-12-28')
    assert 'reasoning_effort' not in body('deepseek-flash', 'day-plan:2026-12-28', 'https://api.example.com/v1')


def test_after_a_day_without_a_plan_the_next_day_is_tried_twice(tmp_path):
    """A model that never manages a plan was asked three times a day, every day."""
    from datetime import timedelta
    from llm_gateway import ProviderProtocolError
    class CutOff(Gateway):
        async def complete_structured_scoped(self, messages, **kwargs):
            self.calls.append((messages, kwargs))
            raise ProviderProtocolError('structured_truncated')
    store = DailyLifeStore(tmp_path / 'life.db')
    def tries(day, gateway):
        for _ in range(5):
            day_plan._FAILED_AT.clear()
            asyncio.run(day_plan.ensure(store, gateway, now=NOW + timedelta(days=day), persona=''))
        day_plan._FAILED_AT.clear()
        return len(gateway.calls)
    assert [tries(day, CutOff()) for day in range(3)] == [day_plan.MAX_SPOILED, 2, 2]
    assert tries(3, Gateway()) == 1 and day_plan.load(store, NOW + timedelta(days=3)) is not None
    assert tries(4, CutOff()) == day_plan.MAX_SPOILED     # it can write one again


@pytest.mark.parametrize('trouble', ['too long unless told to be short', 'one bad moment'])
def test_a_lost_day_does_not_cost_the_days_after_it_their_plan(tmp_path, trouble):
    """With one try a day the request for a shorter plan was never made: a model that writes too long lost every day."""
    from datetime import timedelta
    from llm_gateway import ProviderProtocolError, ProviderRetryableError
    class Service(Gateway):
        day, down = None, True
        async def complete_structured_scoped(self, messages, **kwargs):
            self.calls.append((messages, kwargs))
            first, self.day = self.day != kwargs['request_id'], kwargs['request_id']
            if self.down or trouble == 'one bad moment' and first:
                error = ProviderRetryableError()
                error.status = 502
                raise error
            if trouble != 'one bad moment' and day_plan.SHORTER not in messages[0]['content']:
                raise ProviderProtocolError('structured_truncated')
            return SimpleNamespace(text=json.dumps(self.value, ensure_ascii=False))
    store, gateway, planned = DailyLifeStore(tmp_path / 'life.db'), Service(), []
    for day in range(5):
        gateway.down = day == 0                            # the first day is lost, whatever the reason
        for _ in range(5):
            day_plan._FAILED_AT.clear()
            asyncio.run(day_plan.ensure(store, gateway, now=NOW + timedelta(days=day), persona=''))
        planned.append(day_plan.load(store, NOW + timedelta(days=day)) is not None)
    day_plan._FAILED_AT.clear()
    assert planned == [False, True, True, True, True]
