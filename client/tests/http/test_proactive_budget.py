import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize('base_url,model,expected', [
    ('https://dashscope.aliyuncs.com/compatible-mode/v1', 'qwen3.8-max', {'enable_thinking': False}),
    ('https://dashscope.aliyuncs.com/compatible-mode/v1', 'qwen3.8-flash', {'enable_thinking': False}),
    ('https://example.invalid/v1', 'custom', {}),
])
def test_planning_keeps_model_without_forcing_reasoning(base_url, model, expected):
    from llm_gateway import GatewayConfig, GatewayRequestScope, OpenAICompatibleAdapter
    gateway = OpenAICompatibleAdapter(GatewayConfig(
        provider='openai_compatible', base_url=base_url, model=model))
    scope = GatewayRequestScope.PROACTIVE_PLANNING
    assert not gateway._uses_max_reasoning(scope)
    body = gateway._body([{'role': 'user', 'content': 'Decide.'}], stream=False, scope=scope)
    assert body['model'] == model
    for key, value in expected.items():
        assert body[key] == value
    assert 'reasoning_effort' not in body
    assert 'max_completion_tokens' not in body
    if not expected:
        assert 'enable_thinking' not in body and 'thinking' not in body


@pytest.mark.parametrize('outcome', ['defer', 'invalid', 'failure', 'send'])
def test_paid_planning_is_bounded_across_ticks_and_restarts(tmp_path, outcome):
    script = r'''
import asyncio, json, os
from datetime import datetime, timezone
from types import SimpleNamespace
import local_server as server
from llm_gateway import GatewayRequestScope
from runtime.reply.proactive_letters import write_json
root = server._state_root()
# Ordinary opportunity budgeting is independent of the separately tested daily floor.
import runtime.reply.daily_proactive as daily
daily.daily_candidate = lambda rows, now: None
now = [1000000.0]
server.time.time = lambda: now[0]
server._proactive_ready = lambda: True
# This test is about paid-planning call bounds, not shallow-relationship cadence.
# Keep the synthetic exchange explicitly committed so the normal candidate is due.
server.store.letters[:] = [{'letter_id':'synthetic', 'content':'past event',
    'reply_text':'reply', 'letter_status':'COMPLETED', 'created_at':now[0]-4000,
    'reply_revision':1,
    'initiative_tier':'committed', 'initiative_caution':'normal'}]
write_json(root / 'proactive/settings.json', {'enabled':True})
calls, published = [], []
real_complete = server._proactive_complete
assembled, requests = [], []
def messages(query, **kwargs):
    assembled.append(query)
    return [{'role':'system', 'content':'synthetic-persona-marker'},
            {'role':'user', 'content':query}]
async def gateway_complete(messages, **kwargs):
    requests.append((messages, kwargs))
    return SimpleNamespace(text='synthetic response')
server.letters_adapter.reply_context_messages = messages
server.letters_adapter.gateway = SimpleNamespace(
    complete_scoped=gateway_complete, timeout_seconds_for_scope=lambda *a, **kw: 10)
async def complete(intent, **kwargs):
    calls.append(intent['id'])
    if os.environ['OUTCOME'] == 'failure':
        raise ValueError('synthetic failure')
    if os.environ['OUTCOME'] == 'invalid':
        return '{}'
    return json.dumps({'decision':os.environ['OUTCOME'], 'format':'text', 'title':'later'})
async def publish(intent, plan, *, turn):
    published.append(intent['id'])
server._proactive_complete = complete
server._publish_proactive = publish
async def tick():
    try:
        await server._proactive_tick()
    except ValueError:
        pass
async def main():
    intent = {'id':'synthetic', 'source_id':'reply:synthetic:1'}
    turn = await server._prepare_proactive_turn(intent, now=datetime.fromtimestamp(now[0], timezone.utc))
    await real_complete(intent, planning=True, turn=turn)
    # Persona/history selection now precedes planning and is reused by the body.
    assert assembled == ['past event']
    assert requests[-1][1]['scope'] is GatewayRequestScope.PROACTIVE_PLANNING
    assert 'synthetic-persona-marker' in requests[-1][0][0]['content']
    await real_complete(intent, planning=False, turn=turn)
    assert assembled == ['past event']
    assert requests[-1][1]['scope'] is GatewayRequestScope.BACKGROUND_REASONING
    assert 'synthetic-persona-marker' in requests[-1][0][0]['content']
    # On the relay both stages wait as long as it may take to answer.
    from llm_gateway import RELAY_TIMEOUT_SECONDS
    from original_client_relay_api import RELAY_BASE
    waits, wait_for = [], asyncio.wait_for
    async def recorded(call, timeout):
        waits.append(timeout)
        return await wait_for(call, timeout)
    asyncio.wait_for = recorded
    server.letters_adapter.gateway.config = SimpleNamespace(base_url=RELAY_BASE)
    await real_complete(intent, planning=True, turn=turn)
    await real_complete(intent, planning=False, turn=turn)
    del server.letters_adapter.gateway.config
    asyncio.wait_for = wait_for
    assert waits == [RELAY_TIMEOUT_SECONDS] * 2, waits
    server._refresh_proactive_context()
    for _ in range(144):
        # Reset transient state as on restart; only disk state may limit calls.
        server._proactive_reason = 'waiting'
        await tick()
        now[0] += 300
    # Top-tier check-in now becomes eligible after four hours, independently
    # of the original follow-up. Each durable opportunity is still tried once.
    assert len(calls) == len(set(calls)) == 2, len(calls)
    assert len(published) == (1 if os.environ['OUTCOME'] == 'send' else 0)
    for revision in range(2, 7):
        server.store.letters[0]['reply_revision'] = revision
        server._refresh_proactive_context()
        await tick()
        now[0] += 3600
    assert len(calls) == 7, len(calls)
    # The legacy scheduler now uses the same tier-derived decision ceiling as
    # JEV: committed allows six letters and at most eighteen attempts per day.
    for revision in range(7, 27):
        server.store.letters[0]['reply_revision'] = revision
        server._refresh_proactive_context()
        await tick()
        now[0] += 1200
    assert len(calls) == 18, len(calls)
    now[0] += 86400
    server._refresh_proactive_context()
    await tick()
    assert len(calls) == 19
asyncio.run(main())
'''
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('OLIVIA_', 'OPENAI_', 'DEEPSEEK_'))}
    env.update(OLIVIA_LOCAL_DATA_ROOT=str(tmp_path), OLIVIA_MEMORY_ENABLED='0',
               OLIVIA_PRIVATE_WORLD_ENABLED='false', OLIVIA_LLM_PROVIDER='openai_compatible',
               OLIVIA_LLM_BASE_URL='https://example.invalid/v1', OLIVIA_LLM_MODEL='synthetic',
               OLIVIA_LLM_REQUIRES_API_KEY='false', PYTHONUTF8='1',
               PYTHONPATH=str(Path(__file__).resolve().parents[2]), OUTCOME=outcome)
    result = subprocess.run([sys.executable, '-c', script], env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr


def test_letters_default_on_and_old_default_off_migrates_once(tmp_path):
    from runtime.reply.proactive_letters import load_settings, write_json
    assert load_settings(tmp_path)['enabled'] is True
    old = tmp_path / 'old'
    write_json(old / 'proactive/settings.json', {'enabled': False, 'allow_voice': False})
    assert load_settings(old) == {'enabled': True, 'allow_voice': True, 'login_check_enabled': False}
    write_json(old / 'proactive/settings.json', {'enabled': False, 'allow_voice': False})  # user turns it off again
    assert load_settings(old)['enabled'] is True
