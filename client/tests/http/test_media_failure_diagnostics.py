import ast
import asyncio
import json
from pathlib import Path
import re
from types import MappingProxyType, SimpleNamespace

import pytest

from music_reply import _persist_provider_failure


def test_voice_direction_rejection_category_reaches_support_export(tmp_path):
    import local_server as server
    from runtime.media.voice_direction import VoiceDirectionError
    from runtime.diagnostics.support_bundle import _project_media_tail

    server._record_media_job_failure(
        VoiceDirectionError("VOICE_DIRECTION_INVALID_SENTENCE_ORDER"),
        "voice_plan", {"OLIVIA_LOCAL_DATA_ROOT": str(tmp_path)},
    )
    records = [json.loads(line) for line in (tmp_path / "logs/media-provider.jsonl").read_text().splitlines()]
    records[0]["private_input"] = "private-letter"
    exported = _project_media_tail(records)
    assert b"VOICE_DIRECTION_INVALID_SENTENCE_ORDER" in exported
    assert b"voice_plan" in exported
    assert b"private-letter" not in exported


@pytest.mark.parametrize("failure_stage", ["prepare", "voice_plan", "render"])
@pytest.mark.parametrize("message", ["VOICE_PLAN_NOT_READY", "private letter text and key at C:/private", "GPU_TLS_FAILED"])
def test_media_failure_logs_only_stage_type_and_safe_code(tmp_path, failure_stage, message, remote=False):
    source = Path(__file__).resolve().parents[2] / "local_server.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    names = {"_record_media_job_failure", "_render_media_job"}
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names]
    assert {node.name for node in nodes} == names
    asset = tmp_path / "asset"
    asset.write_bytes(b"fixture")
    letter = {"letter_id": "fixture", "music_duration_seconds": 60}
    def fail():
        cause_message = "SONG_PLAN_SCHEMA_INVALID" if message == "VOICE_PLAN_NOT_READY" else "private cause"
        from runtime.cloud_service import CloudError
        if message == 'GPU_TLS_FAILED': raise CloudError(message) from TypeError(cause_message)
        raise ValueError(message) from TypeError(cause_message)
    async def plan(*args):
        if failure_stage == "voice_plan":
            fail()
        return object()
    def render(*args, **kwargs):
        if failure_stage == "render":
            fail()
        return {}
    env = {"OLIVIA_LOCAL_DATA_ROOT": str(tmp_path)}
    if remote:
        env['OLIVIA_GPU_ROUTE'] = 'remote'
        env['OLIVIA_TTS_CONFIG'] = 'obsolete-relative-config.json'
    namespace = {
        "Mapping": dict, "Path": Path, "json": json, "_re": re,
        "VIDEO_REPLY_MUSIC_DURATION_SECONDS": 110,
        "_persist_provider_failure": _persist_provider_failure,
        "asyncio": asyncio, "store": SimpleNamespace(letters=[letter]),
        "media_semaphore": asyncio.Semaphore(1), "video_media_semaphore": asyncio.Semaphore(1),
        "_persist_media_state": lambda: None,
        "_persist_media_state_or_later": lambda: True,
        "MappingProxyType": MappingProxyType, "_os": SimpleNamespace(environ=env),
        "_local_data_root": lambda environment: tmp_path,
        "require_breeze_hardware": fail if failure_stage == "prepare" else lambda: None,
        "configured_media_path": lambda *args: None if remote else asset,
        "ReplyMode": SimpleNamespace(SPOKEN_VIDEO=SimpleNamespace(value="spoken"), MUSICAL_VIDEO=SimpleNamespace(value="music")),
        "_music_voice_plan_for_letter": plan, "_current_music_performance": lambda env: None if remote else asset,
        "render_musical_reply": render, "letters_adapter": SimpleNamespace(gateway=None),
        "ReplyMediaError": RuntimeError, "MusicReplyError": RuntimeError,
        "VoiceDirectionError": RuntimeError, "GatewayError": RuntimeError,
        "contract": SimpleNamespace(letter_detail_media_error_metadata=lambda code: None),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), namespace)
    asyncio.run(namespace["_render_media_job"]("fixture", "private input", "private reply", "music"))
    raw = (tmp_path / "logs/media-provider.jsonl").read_text()
    record = json.loads(raw)
    details = json.loads(record["diagnostic"])
    assert details["stage"] == failure_stage
    assert details["exception_type"] == ("CloudError" if message == 'GPU_TLS_FAILED' else "ValueError")
    assert details.get("candidate_code") == (message if message in {"VOICE_PLAN_NOT_READY", "GPU_TLS_FAILED"} else None)
    assert details["cause_exception_type"] == "TypeError"
    assert details.get("cause_candidate_code") == ("SONG_PLAN_SCHEMA_INVALID" if message == "VOICE_PLAN_NOT_READY" else None)
    assert "private" not in raw
    assert letter["media_error_code"] == "MEDIA_PROVIDER_UNAVAILABLE"


def test_cloud_music_reaches_renderer_without_local_components(tmp_path):
    test_media_failure_logs_only_stage_type_and_safe_code(tmp_path, 'render', 'GPU_TLS_FAILED', remote=True)
