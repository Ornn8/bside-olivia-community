"""Task budgets layered on top of provider wire capabilities."""
from typing import Mapping

from runtime.reply.model_capabilities import model_capabilities


# Gemini cannot stop thinking altogether; 'low' keeps it short.
_PLAIN_EFFORT = {'deepseek-flash': 'none', 'gemini-4-argon': 'low', 'gemini-3.8-flash': 'low'}


def plain_request_parameters(base_url: str, model: str, request_id: str | None) -> dict[str, object]:
    """A day plan is a long list, not a problem to think over. The thinking came out of the same 8,192 tokens:
    131 of 163 DeepSeek plans (12-14..12-28) were cut off, thrown away and written again an hour later, and of a
    Gemini plan little more than a first line was left."""
    from original_client_relay_api import RELAY_BASE
    if (isinstance(base_url, str) and base_url.rstrip('/') == RELAY_BASE.rstrip('/')
            and str(request_id or '').startswith('day-plan:') and model in _PLAIN_EFFORT):
        return {'reasoning_effort': _PLAIN_EFFORT[model]}
    return {}


def reasoning_request_parameters(
    base_url: str, model: str, options: Mapping, *, purpose: str | None, enabled: bool,
) -> dict[str, object]:
    capabilities = model_capabilities(base_url, model, options)
    parameters = capabilities.reasoning_parameters(enabled)
    if not enabled or capabilities.thinking == "none":
        return parameters
    if capabilities.thinking == "qwen" and capabilities.reasoning_effort:
        parameters["max_completion_tokens"] = 10000
    if purpose in {"media_reply_low_reasoning", "recall_check"} and capabilities.reasoning_effort:
        parameters["reasoning_effort"] = "low"
    if purpose == "recall_check" and capabilities.reasoning_effort:
        # Reasoning and JSON share this cap. A full source window exhausted
        # 8k before the provider produced any JSON, even at low effort.
        parameters["max_completion_tokens" if capabilities.thinking == "qwen" else "max_tokens"] = 24000
    return parameters
