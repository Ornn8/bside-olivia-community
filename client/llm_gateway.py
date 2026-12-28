"""Small, replaceable text-generation gateway for the local compatibility layer.

The module deliberately owns provider I/O, configuration, input validation and
safe error categories.  It does not know about letter storage or the legacy
read-only material store.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import uuid
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Mapping, Sequence
from urllib.parse import urlsplit

import aiohttp
from jsonschema import Draft202012Validator, ValidationError

from runtime.diagnostics.usage_metrics import record_usage, purpose_for
from runtime.contact_context import current as current_contact, headers as contact_headers
from runtime.tls import client_tls_context
from runtime import relay_session
from runtime.reply.model_capabilities import model_capabilities
from runtime.reply.model_request_policy import plain_request_parameters, reasoning_request_parameters
from runtime.official_endpoints import API_ORIGIN, canonical_api_base
from runtime import output_language, ui_language


PROVIDER_USER_AGENT = "Olivia-Community/0.1"
# The Olivia relay is the only supported provider; it always requires an account key.
_RELAY_HOST = urlsplit(API_ORIGIN).hostname
# The relay gives a slow model 240 s and its front door 300 s. At 180 s the client left before a finished answer
# came back (gemini-4-argon, 12-28: 229 s in the middle), and asked for another one.
RELAY_TIMEOUT_SECONDS = 290.0


def request_timeout(base_url: str, seconds: float) -> float:
    """``seconds``, or on the relay at least as long as it may take to answer."""
    return max(seconds, RELAY_TIMEOUT_SECONDS) if urlsplit(base_url).hostname == _RELAY_HOST else seconds


def gateway_timeout(gateway: object, seconds: float) -> float:
    """``request_timeout`` for the service this gateway calls."""
    return request_timeout(getattr(getattr(gateway, "config", None), "base_url", None) or "", seconds)


def provider_request_headers(base_url: str, *, session_id: str | None = None) -> dict[str, str]:
    """Identify Olivia honestly to the relay."""
    return {"User-Agent": PROVIDER_USER_AGENT, "X-Olivia-Chat-Price": "account-20261017", **ui_language.headers()}


ALLOWED_ROLES = frozenset({"system", "user", "assistant"})
SUPPORTED_API_STYLES = frozenset({"chat_completions", "responses"})
MANAGED_LLM_SCHEMA_VERSION = 3
_MANAGED_LLM_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


_PURPOSE_WORD = re.compile(r'[a-z][a-z-]*')


def _wire_request_id(request_id: str, label: str | None) -> str:
    """X-Request-ID with a purpose prefix so the relay statement can label it.

    Ids that already start with a purpose word ("day:", "letter-reply:") are
    sent unchanged; random ids get the call's scope in front. Only the header
    changes; the request id used internally and returned stays the same.
    """
    if current_contact():
        return f"contact-{request_id}"  # A cloud contact is labelled as one whatever the call was.
    word = _PURPOSE_WORD.match(request_id)
    if word and re.search('[g-z]', word.group(0)):
        return request_id
    return f"{label or 'llm'}-{request_id}"


def _scope_label(scope: "GatewayRequestScope | None") -> str:
    return scope.value.replace('_', '-') if scope is not None else 'llm'


class GatewayRequestScope(str, Enum):
    """Trusted in-process call scope; never serialized into provider request ids."""

    TEXT_LETTER_MAX_REASONING = "text_letter_max_reasoning"
    MEDIA_REPLY_LOW_REASONING = "media_reply_low_reasoning"
    RECALL_CHECK = "recall_check"
    JSON_MAX_REASONING = "json_max_reasoning"
    PERSONAL_CHAT_JSON = "personal_chat_json"
    BACKGROUND_REASONING = "background_reasoning"
    SONG_CONTENT = "song_content"
    PROACTIVE_PLANNING = "proactive_planning"


class GatewayError(RuntimeError):
    """A sanitized provider failure safe for application-level handling."""

    def __init__(
        self,
        code: str,
        *,
        retryable: bool,
        status: int | None = None,
    ) -> None:
        self.code = code
        self.retryable = retryable
        self.status = status
        super().__init__(code)


class ProviderUnavailable(GatewayError):
    def __init__(self) -> None:
        super().__init__("PROVIDER_UNAVAILABLE", retryable=True)


async def _check_provider_quota(response) -> None:
    """Classify known terminal failures before the generic HTTP retry policy."""
    if response.status < 400:
        return
    error = {}
    try:
        body = await response.text()
        error = json.loads(body).get('error', {}) if len(body) <= 16384 else {}
        if not isinstance(error, dict):
            error = {}
        identifiers = {str(error.get(key, '')).lower() for key in ('code', 'type')}
    except (ValueError, TypeError, AttributeError):
        identifiers = set()
    code = None
    if response.status == 402 or identifiers & {'insufficient_quota', 'insufficient_balance', 'quota_exceeded', 'credit_balance_too_low'}:
        code = 'PROVIDER_QUOTA_EXHAUSTED'
    elif identifiers & {'upstream_unavailable_usage_pending', 'usage_unavailable', 'usage_reconciliation_required'}:
        code = 'PROVIDER_USAGE_PENDING'
    elif identifiers & {'pending_requests_limit'}:
        code = 'PROVIDER_BUSY'
    elif identifiers & {'request_already_submitted'}:
        code = 'PROVIDER_REQUEST_DUPLICATE'
    elif identifiers & {'invalid_api_key'}:
        code = 'PROVIDER_AUTH_FAILED'
    elif identifiers & {'upstream_rejected', 'upstream_not_configured'}:
        code = 'PROVIDER_REJECTED'
    if code:
        exc = GatewayError(code, retryable=False, status=response.status)
        exc.diagnostic_stage = 'http_response'
        _record_provider_failure(exc, response)
        raise exc


def _record_provider_failure(exc, response=None):
    from runtime.diagnostics.failure_context import record_failure
    if getattr(exc, '_failure_recorded', False):
        return
    try:
        raw = response.headers.get('X-Request-ID', '')
        exc.provider_request_id = str(uuid.UUID(raw))
    except (AttributeError, ValueError, TypeError):
        pass
    record_failure(exc)
    exc._failure_recorded = True


class ProviderTimeout(GatewayError):
    def __init__(self) -> None:
        super().__init__("PROVIDER_TIMEOUT", retryable=True)


class ProviderRetryableError(GatewayError):
    def __init__(self, status: int | None = None) -> None:
        super().__init__("PROVIDER_RETRYABLE", retryable=True, status=status)


class ProviderRejected(GatewayError):
    def __init__(self, status: int) -> None:
        super().__init__("PROVIDER_REJECTED", retryable=False, status=status)


class ProviderProtocolError(GatewayError):
    def __init__(self, detail: str | None = None) -> None:
        super().__init__("PROVIDER_PROTOCOL", retryable=False)
        self.diagnostic_detail = detail


class ProviderEmptyResponse(ProviderProtocolError):
    """A scoped non-stream response stopped cleanly without final text."""

    def __init__(self) -> None:
        GatewayError.__init__(self, "PROVIDER_PROTOCOL", retryable=True)


class InvalidGatewayInput(GatewayError):
    def __init__(self, code: str = "INVALID_INPUT") -> None:
        super().__init__(code, retryable=False)


@dataclass(frozen=True)
class GatewayConfig:
    """Runtime-safe provider settings.

    A key is addressed by environment-variable name only.  The value itself
    is never part of this object or its public status representation.
    """

    provider: str = "none"
    base_url: str = ""
    model: str = ""
    api_key_env: str = ""
    api_style: str = "chat_completions"
    timeout_seconds: float = 30.0
    reasoning_timeout_seconds: float = 600.0
    max_retries: int = 2
    retry_backoff_seconds: float = 0.25
    stream: bool = False
    max_input_chars: int = 100000
    max_output_chars: int = 10000
    fallback_provider: str = "none"
    persona_file: str = ""
    persona_config: str = "linli_character/persona_config.json"
    persona_evidence_file: str = "linli_character/provenance.json"
    persona_v2_file: str = "linli_character/persona_release_v2.json"
    persona_v2_enabled: bool = True
    feature_enabled: bool = True
    requires_api_key: bool = False
    provider_options: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any] | None) -> "GatewayConfig":
        data = dict(raw or {})
        legacy_backend = str(data.get("backend", "")).strip().lower()
        provider = str(data.get("provider", legacy_backend or "none")).strip().lower()
        provider = {
            "openai": "openai_compatible",
            "openai-compatible": "openai_compatible",
            "openai_compatible_api": "openai_compatible",
            "offline": "mock",
            "deterministic": "mock",
            "disabled": "none",
            "unconfigured": "none",
        }.get(provider, provider)

        base_url = data.get("base_url")
        model = data.get("model")
        api_key_env = data.get("api_key_env")
        api_style = data.get("api_style", "chat_completions")
        if legacy_backend == "openai":
            base_url = base_url or data.get("openai_base", "")
            model = model or data.get("openai_model", "")
            api_key_env = api_key_env or "OLIVIA_LLM_API_KEY"
        elif legacy_backend == "ollama":
            base_url = base_url or data.get("ollama_url", "")
            model = model or data.get("ollama_model", "")
            provider = "openai_compatible"
            api_style = "chat_completions"

        options = data.get("provider_options", {})
        if not isinstance(options, Mapping):
            options = {}

        base_url = canonical_api_base(str(base_url or "").strip())
        return cls(
            provider=provider,
            base_url=base_url,
            model=str(model or "").strip(),
            api_key_env=str(api_key_env or "").strip(),
            api_style=_normalize_api_style(api_style),
            timeout_seconds=request_timeout(
                base_url, _bounded_float(data.get("timeout_seconds", 30.0), 30.0, 0.05, 600.0)),
            reasoning_timeout_seconds=_bounded_float(
                data.get("reasoning_timeout_seconds", 600.0),
                600.0,
                0.05,
                1800.0,
            ),
            max_retries=_bounded_int(data.get("max_retries", 2), 2, 0, 8),
            retry_backoff_seconds=_bounded_float(
                data.get("retry_backoff_seconds", 0.25), 0.25, 0.0, 30.0
            ),
            stream=_as_bool(data.get("stream", False)),
            max_input_chars=_bounded_int(data.get("max_input_chars", 100000), 100000, 1, 100000),
            max_output_chars=_bounded_int(data.get("max_output_chars", 10000), 10000, 1, 100000),
            fallback_provider=str(data.get("fallback_provider", "none") or "none").strip().lower(),
            persona_file=str(data.get("persona_file", "") or ""),
            persona_config=str(data.get("persona_config", "linli_character/persona_config.json") or ""),
            persona_evidence_file=str(
                data.get("persona_evidence_file", "linli_character/provenance.json") or ""
            ),
            persona_v2_file=str(
                data.get("persona_v2_file", "linli_character/persona_release_v2.json") or ""
            ),
            persona_v2_enabled=_as_bool(data.get("persona_v2_enabled", True), True),
            feature_enabled=_as_bool(data.get("feature_enabled", True), True),
            requires_api_key=_as_bool(data.get("requires_api_key", options.get("requires_api_key", False))),
            provider_options=dict(options),
        )

    def public_dict(self, *, api_key_configured: bool | None = None) -> dict[str, Any]:
        """Return health/config metadata without secrets or request data."""

        result: dict[str, Any] = {
            "provider": self.provider,
            "base_url_configured": bool(self.base_url),
            "model_configured": bool(self.model),
            "api_key_env_configured": bool(self.api_key_env),
            "api_style": self.api_style,
            "timeout_seconds": self.timeout_seconds,
            "reasoning_timeout_seconds": self.reasoning_timeout_seconds,
            "max_retries": self.max_retries,
            "stream": self.stream,
            "max_input_chars": self.max_input_chars,
            "fallback_provider": self.fallback_provider,
            "feature_enabled": self.feature_enabled,
            "persona_configured": bool(self.persona_config),
            "persona_evidence_configured": bool(self.persona_evidence_file),
            "persona_v2_enabled": self.persona_v2_enabled,
        }
        if api_key_configured is not None:
            result["api_key_configured"] = api_key_configured
        if self.model:
            result["model"] = self.model
        return result


def supports_scoped_reasoning(config: GatewayConfig) -> bool:
    return (
        config.provider == "openai_compatible"
        and config.api_style == "chat_completions"
        and model_capabilities(config.base_url, config.model, config.provider_options).scoped_reasoning
    )


@dataclass(frozen=True)
class ManagedLLMConfig:
    """Public saved settings shared by setup, hot reload, and restart."""

    provider: str
    base_url: str
    model: str
    max_retries: int
    requires_api_key: bool = True

    @property
    def is_preset(self) -> bool:
        return urlsplit(self.base_url).hostname == _RELAY_HOST

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ManagedLLMConfig":
        if not isinstance(raw, Mapping):
            raise ValueError("managed LLM config must be an object")
        schema_version = raw.get("schema_version")
        if (
            type(schema_version) is not int
            or schema_version not in {1, 2, MANAGED_LLM_SCHEMA_VERSION}
        ):
            raise ValueError("unsupported managed LLM config schema")
        if schema_version == MANAGED_LLM_SCHEMA_VERSION:
            missing = {"provider", "max_retries"}.difference(raw)
            if missing:
                raise ValueError("managed LLM config is missing required fields")
        provider = raw.get("provider", "openai_compatible")
        if provider != "openai_compatible":
            raise ValueError("unsupported managed LLM provider")
        base_url = raw.get("base_url")
        if not isinstance(base_url, str) or len(base_url) > 512:
            raise ValueError("invalid managed LLM base URL")
        normalized_url = canonical_api_base(base_url.strip().rstrip("/"))
        try:
            parsed = urlsplit(normalized_url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("invalid managed LLM base URL") from exc
        loopback = parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        if (
            not parsed.hostname
            or parsed.scheme not in ({"http", "https"} if loopback else {"https"})
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError("invalid managed LLM base URL")
        model = raw.get("model")
        if not isinstance(model, str) or not _MANAGED_LLM_MODEL_RE.fullmatch(model.strip()):
            raise ValueError("invalid managed LLM model")
        max_retries = raw.get("max_retries", 2)
        requires_api_key = raw.get("requires_api_key", True)
        if type(requires_api_key) is not bool or (
            not requires_api_key and parsed.hostname == _RELAY_HOST
        ):
            raise ValueError("invalid managed LLM authentication")
        if type(max_retries) is not int or not 0 <= max_retries <= 8:
            raise ValueError("invalid managed LLM retry count")
        return cls(
            provider=provider,
            base_url=normalized_url,
            model=model.strip(),
            max_retries=max_retries,
            requires_api_key=requires_api_key,
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema_version": MANAGED_LLM_SCHEMA_VERSION,
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "max_retries": self.max_retries,
            **({"requires_api_key": False} if not self.requires_api_key else {}),
        }


@dataclass(frozen=True)
class GatewayResponse:
    text: str
    request_id: str
    provider: str
    model: str
    streamed: bool = False


@dataclass(frozen=True)
class GatewayToolCall:
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class GatewayDelta:
    text: str
    request_id: str
    index: int = 0
    finish_reason: str | None = None


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _bounded_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(low, min(high, parsed))


def _bounded_float(value: Any, default: float, low: float, high: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return max(low, min(high, parsed))


def _normalize_api_style(value: Any) -> str:
    style = str(value or "chat_completions").strip().lower().replace("-", "_")
    if style in {"chat", "chatcompletion", "chat_completions"}:
        return "chat_completions"
    if style in {"response", "responses"}:
        return "responses"
    return "chat_completions"


def _env_overlay(environ: Mapping[str, str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    direct = {
        "OLIVIA_LLM_PROVIDER": "provider",
        "OLIVIA_LLM_BASE_URL": "base_url",
        "OLIVIA_LLM_MODEL": "model",
        "OLIVIA_LLM_API_KEY_ENV": "api_key_env",
        "OLIVIA_LLM_API_STYLE": "api_style",
        "OLIVIA_LLM_TIMEOUT_SECONDS": "timeout_seconds",
        "OLIVIA_LLM_REASONING_TIMEOUT_SECONDS": "reasoning_timeout_seconds",
        "OLIVIA_LLM_MAX_RETRIES": "max_retries",
        "OLIVIA_LLM_RETRY_BACKOFF_SECONDS": "retry_backoff_seconds",
        "OLIVIA_LLM_STREAM": "stream",
        "OLIVIA_LLM_MAX_INPUT_CHARS": "max_input_chars",
        "OLIVIA_LLM_MAX_OUTPUT_CHARS": "max_output_chars",
        "OLIVIA_LLM_FALLBACK_PROVIDER": "fallback_provider",
        "OLIVIA_PERSONA_FILE": "persona_file",
        "OLIVIA_PERSONA_CONFIG": "persona_config",
        "OLIVIA_PERSONA_EVIDENCE_FILE": "persona_evidence_file",
        "OLIVIA_PERSONA_V2_FILE": "persona_v2_file",
        "OLIVIA_PERSONA_V2_ENABLED": "persona_v2_enabled",
        "OLIVIA_LLM_FEATURE_ENABLED": "feature_enabled",
        "OLIVIA_LLM_REQUIRES_API_KEY": "requires_api_key",
    }
    for env_name, field_name in direct.items():
        if environ.get(env_name):
            values[field_name] = environ[env_name]

    # Keep the prior environment names readable, but never read a key value
    # from a JSON config or store it in the normalized settings.
    legacy = {
        "OLIVIA_LLM_BACKEND": "backend",
        "OLIVIA_OLLAMA_URL": "ollama_url",
        "OLIVIA_OLLAMA_MODEL": "ollama_model",
        "OLIVIA_OPENAI_BASE": "openai_base",
        "OLIVIA_OPENAI_MODEL": "openai_model",
    }
    for env_name, field_name in legacy.items():
        if environ.get(env_name) and field_name not in values:
            values[field_name] = environ[env_name]
    if environ.get("OLIVIA_OPENAI_KEY") and "api_key_env" not in values:
        values["api_key_env"] = "OLIVIA_LLM_API_KEY"
    return values


def load_gateway_config(
    path: str | os.PathLike[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> GatewayConfig:
    """Load ignored local settings and runtime environment overrides."""

    root = Path(__file__).resolve().parent
    config_path = Path(path) if path is not None else root / "llm_config.json"
    data: dict[str, Any] = {}
    if config_path.exists():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(loaded, Mapping):
                data.update(loaded)
        except (OSError, UnicodeError, json.JSONDecodeError):
            # A malformed local file must disable network I/O rather than
            # turning startup into an opaque exception.
            data = {"provider": "none"}
    # Upgrade the previously shipped cost-saving default. Explicit environment
    # limits still win, including a deliberate 30000-character model limit.
    if data.get('max_input_chars') in (30000, '30000'):
        data['max_input_chars'] = 100000
    data.update(_env_overlay(environ if environ is not None else os.environ))
    return GatewayConfig.from_mapping(data)


def validate_messages(
    messages: Sequence[Mapping[str, Any]],
    *,
    max_input_chars: int,
) -> tuple[dict[str, str], ...]:
    """Validate the narrow chat message shape before any provider call."""

    if not isinstance(messages, Sequence) or isinstance(messages, (str, bytes)) or not messages:
        raise InvalidGatewayInput("INVALID_MESSAGES")
    normalized: list[dict[str, str]] = []
    total = 0
    for message in messages:
        if not isinstance(message, Mapping):
            raise InvalidGatewayInput("INVALID_MESSAGE")
        role = message.get("role")
        content = message.get("content")
        if role not in ALLOWED_ROLES:
            raise InvalidGatewayInput("INVALID_ROLE")
        if not isinstance(content, str) or not content.strip():
            raise InvalidGatewayInput("INVALID_MESSAGE_CONTENT")
        total += len(content)
        if total > max_input_chars:
            raise InvalidGatewayInput("INPUT_TOO_LONG")
        normalized.append({"role": role, "content": content})
    return tuple(normalized)


class Gateway:
    """Protocol-like base class implemented by all text providers."""

    stream_enabled = False
    network_call_count = 0

    def mark_network_call(self) -> None:
        """Record an actual provider-bound network attempt for public evidence."""

        self.network_call_count = int(getattr(self, "network_call_count", 0)) + 1

    def timeout_seconds_for_scope(
        self,
        scope: GatewayRequestScope,
        *,
        default: float,
    ) -> float:
        return default

    async def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
    ) -> GatewayResponse:
        raise NotImplementedError

    async def complete_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
        scope: GatewayRequestScope,
    ) -> GatewayResponse:
        return await self.complete(messages, request_id=request_id)

    async def complete_with_tools(
        self,
        *,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, object]],
        tool_choice: str,
        request_id: str | None = None,
    ) -> Sequence[GatewayToolCall]:
        raise ProviderUnavailable()

    async def complete_structured_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        response_format: Mapping[str, Any],
        scope: GatewayRequestScope,
        request_id: str | None = None,
    ) -> GatewayResponse:
        """Optional provider format hint; callers must still validate the result."""
        return await self.complete_scoped(messages, scope=scope, request_id=request_id)

    async def stream(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
    ) -> AsyncIterator[GatewayDelta]:
        response = await self.complete(messages, request_id=request_id)
        yield GatewayDelta(response.text, response.request_id, finish_reason="stop")

    async def stream_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
        scope: GatewayRequestScope,
    ) -> AsyncIterator[GatewayDelta]:
        async for delta in self.stream(messages, request_id=request_id):
            yield delta


class UnconfiguredAdapter(Gateway):
    async def complete(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> GatewayResponse:
        raise ProviderUnavailable()


class FallbackAdapter(Gateway):
    """Use an offline/custom fallback only for retryable primary failures."""

    def __init__(self, primary: Gateway, fallback: Gateway) -> None:
        self.primary = primary
        self.fallback = fallback
        self.stream_enabled = bool(getattr(primary, "stream_enabled", False))

    @property
    def network_call_count(self) -> int:
        return int(getattr(self.primary, "network_call_count", 0)) + int(
            getattr(self.fallback, "network_call_count", 0)
        )

    def timeout_seconds_for_scope(
        self,
        scope: GatewayRequestScope,
        *,
        default: float,
    ) -> float:
        return self.primary.timeout_seconds_for_scope(scope, default=default)

    async def complete(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> GatewayResponse:
        try:
            return await self.primary.complete(messages, request_id=request_id)
        except GatewayError as exc:
            if not exc.retryable:
                raise
            return await self.fallback.complete(messages, request_id=request_id)

    async def complete_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
        scope: GatewayRequestScope,
    ) -> GatewayResponse:
        try:
            return await self.primary.complete_scoped(
                messages,
                request_id=request_id,
                scope=scope,
            )
        except GatewayError as exc:
            if not exc.retryable:
                raise
            return await self.fallback.complete_scoped(
                messages,
                request_id=request_id,
                scope=scope,
            )

    async def complete_with_tools(
        self,
        *,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, object]],
        tool_choice: str,
        request_id: str | None = None,
    ) -> Sequence[GatewayToolCall]:
        try:
            return await self.primary.complete_with_tools(
                messages=messages,
                tools=tools,
                tool_choice=tool_choice,
                request_id=request_id,
            )
        except GatewayError as exc:
            if not exc.retryable:
                raise
            return await self.fallback.complete_with_tools(
                messages=messages,
                tools=tools,
                tool_choice=tool_choice,
                request_id=request_id,
            )

    async def stream(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> AsyncIterator[GatewayDelta]:
        emitted = False
        try:
            async for delta in self.primary.stream(messages, request_id=request_id):
                if delta.text:
                    emitted = True
                yield delta
            return
        except GatewayError as exc:
            if emitted or not exc.retryable:
                raise
        async for delta in self.fallback.stream(messages, request_id=request_id):
            yield delta

    async def stream_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
        scope: GatewayRequestScope,
    ) -> AsyncIterator[GatewayDelta]:
        emitted = False
        try:
            async for delta in self.primary.stream_scoped(
                messages,
                request_id=request_id,
                scope=scope,
            ):
                if delta.text:
                    emitted = True
                yield delta
            return
        except GatewayError as exc:
            if emitted or not exc.retryable:
                raise
        async for delta in self.fallback.stream_scoped(
            messages,
            request_id=request_id,
            scope=scope,
        ):
            yield delta


class OfflineDeterministicAdapter(Gateway):
    """A no-network deterministic response useful for local smoke tests."""

    stream_enabled = True

    def __init__(self, config: GatewayConfig) -> None:
        self.config = config

    @staticmethod
    def _user_text(messages: Sequence[Mapping[str, Any]]) -> str:
        for message in reversed(messages):
            if message.get("role") == "user":
                return str(message.get("content", ""))
        return ""

    def _text(self, messages: Sequence[Mapping[str, Any]]) -> str:
        user_text = self._user_text(messages)
        digest = hashlib.sha256(user_text.encode("utf-8")).hexdigest()[:8]
        configured = self.config.provider_options.get("response_text")
        if isinstance(configured, str) and configured.strip():
            text = configured.strip()
        else:
            text = f"（离线回信 {digest}）我收到你的来信了。谢谢你愿意把这些话告诉我，我会认真读完。"
        return text[: self.config.max_output_chars]

    async def complete(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> GatewayResponse:
        normalized = validate_messages(messages, max_input_chars=self.config.max_input_chars)
        delay = self.config.provider_options.get("delay_seconds", 0)
        try:
            delay_value = max(0.0, float(delay))
        except (TypeError, ValueError):
            delay_value = 0.0
        if delay_value:
            await asyncio.sleep(delay_value)
        request = request_id or uuid.uuid4().hex
        text = self._text(normalized)
        if not text:
            raise ProviderProtocolError()
        return GatewayResponse(text, request, self.config.provider, self.config.model or "offline")

    async def complete_with_tools(
        self,
        *,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, object]],
        tool_choice: str,
        request_id: str | None = None,
    ) -> Sequence[GatewayToolCall]:
        validate_messages(messages, max_input_chars=self.config.max_input_chars)
        if tool_choice != "required":
            raise InvalidGatewayInput("REQUIRED_TOOL_CHOICE")
        configured = self.config.provider_options.get("tool_call")
        if not isinstance(configured, Mapping):
            raise ProviderProtocolError()
        name = configured.get("name")
        arguments = configured.get("arguments")
        if not isinstance(name, str) or not name or not isinstance(arguments, Mapping):
            raise ProviderProtocolError()
        return (GatewayToolCall(name=name, arguments=dict(arguments)),)

    async def stream(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> AsyncIterator[GatewayDelta]:
        response = await self.complete(messages, request_id=request_id)
        width = _bounded_int(self.config.provider_options.get("chunk_size", 12), 12, 1, 256)
        for index in range(0, len(response.text), width):
            yield GatewayDelta(
                response.text[index : index + width],
                response.request_id,
                index=index // width,
            )
        yield GatewayDelta("", response.request_id, index=(len(response.text) + width - 1) // width, finish_reason="stop")


class OpenAICompatibleAdapter(Gateway):
    """Chat Completions and Responses shaped HTTP adapter."""

    def __init__(
        self,
        config: GatewayConfig,
        *,
        key_resolver: Callable[[], str | None] | None = None,
    ) -> None:
        self._config = replace(config, base_url=canonical_api_base(config.base_url))
        self.stream_enabled = bool(config.stream)
        self._key_resolver = key_resolver
        # One runtime connection serves this owner's conversation across turns.
        # Independent adapters and setup probes must not share routing identity.
        self._provider_session_id = str(uuid.uuid4())

    @property
    def config(self) -> GatewayConfig:
        """The saved settings, with the model the user chose for this call's use (QQ, letters, diary)."""
        from runtime.model_routes import routed_model
        model = routed_model(self._config.base_url, self._config.model)
        return self._config if model == self._config.model else replace(self._config, model=model)

    @config.setter
    def config(self, value: GatewayConfig) -> None:
        self._config = value

    def _key(self) -> str | None:
        if self._key_resolver is not None:
            value = self._key_resolver()
            return value if value else None
        if not self.config.api_key_env:
            return None
        value = os.environ.get(self.config.api_key_env)
        return value if value else None

    def _ensure_configured(self) -> str | None:
        key = self._key()
        if not self.config.feature_enabled or not self.config.base_url or not self.config.model:
            raise ProviderUnavailable()
        if self.config.requires_api_key and not key:
            raise ProviderUnavailable()
        return key

    def _url(self) -> str:
        suffix = "responses" if self.config.api_style == "responses" else "chat/completions"
        return self.config.base_url.rstrip("/") + "/" + suffix

    def _headers(self, key: str | None, request_id: str, label: str | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            **provider_request_headers(self.config.base_url, session_id=self._provider_session_id),
        }
        if key:
            headers["Authorization"] = "Bearer " + key
        if request_id.startswith(("letter-reply:", "private-world-candidate:")):
            # Durable candidate analysis is also a paid operation. Keep its key
            # across consumers and restarts, including unusually long source IDs.
            headers["Idempotency-Key"] = (request_id if re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}', request_id)
                                          else 'consumer:' + hashlib.sha256(request_id.encode()).hexdigest())
        headers["X-Request-ID"] = _wire_request_id(request_id, label)
        headers.update(contact_headers())
        return headers

    def _output_limit(self, request: str, scope: GatewayRequestScope | None) -> int:
        """The longest answer accepted. English runs longer than Chinese, so the calls that write for the user get more room."""
        limit = self.config.max_output_chars
        return output_language.scaled(limit) if output_language.writes_for_user(request, scope) else limit

    def _uses_max_reasoning(self, scope: GatewayRequestScope | None) -> bool:
        return (
            supports_scoped_reasoning(self.config)
            and scope in {
                GatewayRequestScope.TEXT_LETTER_MAX_REASONING,
                GatewayRequestScope.MEDIA_REPLY_LOW_REASONING,
                GatewayRequestScope.RECALL_CHECK,
                GatewayRequestScope.JSON_MAX_REASONING,
                GatewayRequestScope.PERSONAL_CHAT_JSON,
                GatewayRequestScope.BACKGROUND_REASONING,
            }
        )

    def _request_timeout_seconds(self, *, max_reasoning: bool) -> float:
        if max_reasoning:
            return self.config.reasoning_timeout_seconds
        return self.config.timeout_seconds

    def timeout_seconds_for_scope(
        self,
        scope: GatewayRequestScope,
        *,
        default: float,
    ) -> float:
        if self._uses_max_reasoning(scope) or scope is GatewayRequestScope.BACKGROUND_REASONING:
            return self.config.reasoning_timeout_seconds
        return default

    def _body(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        stream: bool,
        max_reasoning: bool = False,
        scope: GatewayRequestScope | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        normalized = validate_messages(messages, max_input_chars=self.config.max_input_chars)
        # In English the calls whose text the user reads get the language directive; it is added after the
        # input check, so it never uses up room the caller measured for the prompt.
        normalized = output_language.with_directive(normalized, request_id, scope)
        capabilities = model_capabilities(self.config.base_url, self.config.model, self.config.provider_options)
        if self.config.api_style == "responses":
            request_input = [
                {"role": message["role"], "content": message["content"]}
                for message in normalized
            ]
            body = {"model": self.config.model, "input": request_input, "stream": stream}
            if scope in {GatewayRequestScope.SONG_CONTENT, GatewayRequestScope.PERSONAL_CHAT_JSON, GatewayRequestScope.PROACTIVE_PLANNING, GatewayRequestScope.RECALL_CHECK} and capabilities.json_mode:
                body["text"] = {"format": {"type": "json_object"}}
            return body
        body: dict[str, Any] = {
            "model": self.config.model,
            "messages": list(normalized),
            "stream": stream,
        }
        if scope in {GatewayRequestScope.SONG_CONTENT, GatewayRequestScope.PERSONAL_CHAT_JSON, GatewayRequestScope.PROACTIVE_PLANNING, GatewayRequestScope.RECALL_CHECK} and capabilities.json_mode:
            body["response_format"] = {"type": "json_object"}
        if max_reasoning:
            body.update(reasoning_request_parameters(
                self.config.base_url, self.config.model, self.config.provider_options,
                purpose=scope.value if scope is not None else None, enabled=True,
            ))
        elif scope in {GatewayRequestScope.SONG_CONTENT, GatewayRequestScope.PROACTIVE_PLANNING}:
            body.update(capabilities.reasoning_parameters(False))
        body.update(plain_request_parameters(self.config.base_url, self.config.model, request_id))
        from runtime.reply.web_search import apply_search
        body = apply_search(body, self.config.base_url, scope.value if scope is not None else None)
        return body

    async def _retry_wait(self, attempt: int, response=None) -> None:
        delay = self.config.retry_backoff_seconds * (attempt + 1)
        if response is not None:
            try:
                delay = max(delay, min(60, max(0, float(response.headers.get('Retry-After', 0)))))
            except (ValueError, TypeError, AttributeError):
                pass
        if delay:
            await asyncio.sleep(delay)

    async def _post_json(
        self,
        body: dict[str, Any],
        request_id: str,
        *,
        max_reasoning: bool = False,
        background_reasoning: bool = False,
        endpoint: str | None = None,
        allow_redirects: bool = True,
        label: str | None = None,
    ) -> dict[str, Any]:
        from runtime.diagnostics.reply_telemetry import timing
        with timing('writer_http' if label == 'personal-chat-json' else ''):
            return await self._post_json_impl(body, request_id, max_reasoning=max_reasoning,
                background_reasoning=background_reasoning, endpoint=endpoint,
                allow_redirects=allow_redirects, label=label)

    async def _post_json_impl(
        self,
        body: dict[str, Any],
        request_id: str,
        *,
        max_reasoning: bool = False,
        background_reasoning: bool = False,
        endpoint: str | None = None,
        allow_redirects: bool = True,
        label: str | None = None,
    ) -> dict[str, Any]:
        try:
            key = self._ensure_configured()
        except GatewayError as exc:
            exc.diagnostic_stage = "configuration"
            raise
        timeout = aiohttp.ClientTimeout(
            total=self._request_timeout_seconds(max_reasoning=max_reasoning or background_reasoning)
        )
        from runtime.model_policy import encode_chat
        body = encode_chat(body, endpoint or self._url())
        if request_id.startswith('personal-chat:'):
            encoded_size = len(json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
            from runtime.reply.context_budget import PERSONAL_CHAT_MAX_INPUT_BYTES
            if encoded_size > PERSONAL_CHAT_MAX_INPUT_BYTES:
                error = InvalidGatewayInput('INPUT_TOO_LONG')
                error.failure_context = dict(failure_stage='writer_context', failure_detail='final_rules_budget',
                    input_bytes=encoded_size, max_input_bytes=PERSONAL_CHAT_MAX_INPUT_BYTES,
                    input_chars=sum(len(m.get('content', '')) for m in body.get('messages', []) if isinstance(m.get('content'), str)),
                    max_input_chars=self.config.max_input_chars)
                raise error
        for attempt in range(self.config.max_retries + 1):
            diagnostic_stage = "request"
            response = None
            response_status = None
            usage = None
            outcome = "error"
            try:
                async with relay_session.session(timeout) as session:
                    self.mark_network_call()
                    async with session.post(
                        endpoint or self._url(),
                        ssl=client_tls_context(),
                        json=body,
                        headers=self._headers(key, request_id, label),
                        allow_redirects=allow_redirects,
                    ) as response:
                        status = response.status
                        response_status = status
                        diagnostic_stage = "http_response"
                        await _check_provider_quota(response)
                        if status == 429 or status >= 500:
                            if attempt < self.config.max_retries:
                                await self._retry_wait(attempt, response)
                                continue
                            raise ProviderRetryableError(status)
                        if status >= 400:
                            rejected = ProviderRejected(status)
                            if status in {400, 422}:
                                # Classify only explicit capability rejection. Never
                                # retain provider messages (they may echo credentials).
                                try:
                                    error_body = await response.json(content_type=None)
                                    error = error_body.get('error', {}) if isinstance(error_body, Mapping) else {}
                                    message = str(error.get('message', '')).casefold() if isinstance(error, Mapping) else ''
                                    if any(term in message for term in ('not support', 'unsupported', 'not allowed')):
                                        for parameter in ('response_format', 'tool_choice', 'tools'):
                                            if parameter in body and parameter in message:
                                                rejected.diagnostic_detail = 'unsupported_' + parameter
                                                break
                                except (ValueError, TypeError):
                                    pass
                            raise rejected
                        diagnostic_stage = "response_json"
                        try:
                            raw = await response.text()
                            data = json.loads(raw)
                        except (UnicodeError, json.JSONDecodeError, TypeError):
                            raise ProviderProtocolError("invalid_json") from None
                        if not isinstance(data, Mapping) or not data:
                            raise ProviderProtocolError("invalid_response_shape")
                        usage = data.get("usage")
                        outcome = "response"
                        return dict(data)
            except GatewayError as exc:
                exc.diagnostic_stage = diagnostic_stage
                if exc.status is None:
                    exc.status = response_status
                _record_provider_failure(exc, response)
                raise
            except asyncio.TimeoutError:
                outcome = "timeout"
                if attempt < self.config.max_retries:
                    await self._retry_wait(attempt)
                    continue
                error = ProviderTimeout()
                error.diagnostic_stage = diagnostic_stage
                error.status = response_status
                raise error from None
            except aiohttp.ClientError as exc:
                outcome = "transport_error"
                if attempt < self.config.max_retries:
                    await self._retry_wait(attempt)
                    continue
                error = ProviderUnavailable()
                error.diagnostic_stage = diagnostic_stage
                error.diagnostic_exception_type = type(exc).__name__
                error.status = response_status
                raise error from None
            finally:
                record_usage(usage, purpose=purpose_for(request_id), outcome=outcome)
        raise ProviderUnavailable()

    async def complete(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> GatewayResponse:
        return await self._complete(
            messages,
            request_id=request_id,
            scope=None,
        )

    async def complete_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
        scope: GatewayRequestScope,
    ) -> GatewayResponse:
        return await self._complete(
            messages,
            request_id=request_id,
            scope=scope,
        )

    async def complete_structured_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        response_format: Mapping[str, Any],
        scope: GatewayRequestScope,
        request_id: str | None = None,
    ) -> GatewayResponse:
        return await self._complete(
            messages, request_id=request_id, scope=scope, response_format=response_format,
        )

    async def _complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None,
        scope: GatewayRequestScope | None,
        response_format: Mapping[str, Any] | None = None,
    ) -> GatewayResponse:
        request = request_id or uuid.uuid4().hex
        from runtime.reply.web_search import prepare_search
        from runtime.diagnostics.reply_telemetry import timing
        with timing('writer_search' if scope is GatewayRequestScope.PERSONAL_CHAT_JSON else ''):
            messages = await prepare_search(self, messages, scope.value if scope is not None else None, request)
        max_reasoning = self._uses_max_reasoning(scope)
        # Persona review scopes already own their format and empty-result retry
        # contract. Keep that existing wire protocol and caller validation.
        if response_format is not None and scope is GatewayRequestScope.PERSONAL_CHAT_JSON:
            return await self._structured_completion(messages, response_format, request, scope=scope)
        if response_format is not None and scope is GatewayRequestScope.BACKGROUND_REASONING:
            # The life runtime owns its one semantic correction attempt.
            return await self._structured_completion(messages, response_format, request, scope=scope, attempts=1)
        body = self._body(
            messages,
            stream=False,
            max_reasoning=max_reasoning,
            scope=scope,
            request_id=request,
        )
        if response_format is not None:
            # Interpretation callers (including recall) own partial-result
            # validation. Send their contract without adding a repair call or
            # discarding all valid evidence when a single item is invalid.
            caps = model_capabilities(self.config.base_url, self.config.model, self.config.provider_options)
            spec = response_format.get('json_schema', response_format)
            schema = {'type': 'object'} if response_format.get('type') == 'json_object' else spec.get('schema')
            if not isinstance(schema, Mapping):
                raise InvalidGatewayInput('INVALID_RESPONSE_SCHEMA')
            wire = None
            if caps.json_schema and response_format.get('type') != 'json_object':
                normalized = {'name': spec.get('name', 'structured_reply'),
                              'strict': spec.get('strict', False), 'schema': dict(schema)}
                wire = ({'type': 'json_schema', **normalized} if self.config.api_style == 'responses'
                        else {'type': 'json_schema', 'json_schema': normalized})
            else:
                if response_format.get('type') != 'json_object':
                    instruction = {'role': 'system', 'content': 'Return only JSON matching this schema: '
                        + json.dumps(schema, ensure_ascii=False, separators=(',', ':'))}
                    current = [dict(message) for message in messages]
                    index = next((i for i in range(len(current) - 1, -1, -1)
                                  if current[i].get('role') == 'user'), len(current))
                    current.insert(index, instruction)
                    body = self._body(current, stream=False, max_reasoning=max_reasoning, scope=scope, request_id=request)
                if caps.json_mode:
                    wire = {'type': 'json_object'}
            if wire is not None:
                if self.config.api_style == 'responses':
                    body['text'] = {'format': wire}
                else:
                    body['response_format'] = wire
        if scope is GatewayRequestScope.BACKGROUND_REASONING:
            data = await self._post_json(body, request, background_reasoning=True, label=_scope_label(scope))
        else:
            data = await self._post_json(body, request, max_reasoning=max_reasoning, label=_scope_label(scope))
        if _extract_finish_reason(data) == "length" or data.get('status') in {'incomplete', 'failed'}:
            raise ProviderProtocolError('output_truncated')
        text = _extract_response_text(data)
        if not text:
            if scope in {GatewayRequestScope.TEXT_LETTER_MAX_REASONING, GatewayRequestScope.JSON_MAX_REASONING, GatewayRequestScope.PERSONAL_CHAT_JSON} and _extract_finish_reason(data) == "stop":
                raise ProviderEmptyResponse()
            raise ProviderProtocolError('empty_output')
        if len(text) > self._output_limit(request, scope):
            raise InvalidGatewayInput("OUTPUT_TOO_LONG")
        return GatewayResponse(text, request, self.config.provider, self.config.model)

    async def _structured_completion(self, messages, response_format, request, *, scope=None, attempts=2):
        spec = response_format.get('json_schema', response_format)
        schema = {'type':'object'} if response_format.get('type') == 'json_object' else spec.get('schema')
        if not isinstance(schema, Mapping):
            raise InvalidGatewayInput('INVALID_RESPONSE_SCHEMA')
        validator = Draft202012Validator(schema)
        caps = model_capabilities(self.config.base_url, self.config.model, self.config.provider_options)
        instruction = {'role': 'system', 'content': 'Return only JSON matching this schema. Preserve the supplied facts and frozen text. '
                       + json.dumps(schema, ensure_ascii=False)}
        current = [instruction, *messages]
        if scope is GatewayRequestScope.BACKGROUND_REASONING and messages and messages[0]['role'] == 'system':
            # Keep the long, stable system prefix first for upstream caching.
            current = [{**messages[0], 'content': messages[0]['content'] + '\n' + instruction['content']}, *messages[1:]]
        responses = self.config.api_style == 'responses'
        for attempt in range(attempts):
            body = self._body(current, stream=False, max_reasoning=self._uses_max_reasoning(scope), scope=scope,
                              request_id=request)
            if scope is None and self.config.api_style == 'chat_completions':
                body.update(caps.reasoning_parameters(False))
            body.pop('response_format', None)
            body.pop('text', None)
            if caps.json_schema:
                normalized = {'type':'json_schema', 'name':spec.get('name', 'structured_reply'),
                              'strict':spec.get('strict', False), 'schema':dict(schema)}
                if responses:
                    body['text'] = {'format': normalized}
                else:
                    body['response_format'] = {'type':'json_schema', 'json_schema':{k:v for k,v in normalized.items() if k != 'type'}}
            elif caps.json_mode:
                if responses:
                    body['text'] = {'format':{'type':'json_object'}}
                else:
                    body['response_format'] = {'type':'json_object'}
            try:
                data = await self._post_json(body, request, max_reasoning=self._uses_max_reasoning(scope),
                                             background_reasoning=scope is GatewayRequestScope.BACKGROUND_REASONING,
                                             label=_scope_label(scope))
            except ProviderRejected as error:
                if getattr(error, 'diagnostic_detail', None) != 'unsupported_response_format' or attempt + 1 == attempts:
                    raise
                # Retry without wire-format extensions but keep the same schema
                # in the prompt and the same mandatory local validation.
                caps = replace(caps, json_mode=False, json_schema=False)
                continue
            if _extract_finish_reason(data) == 'length' or data.get('status') in {'incomplete', 'failed'}:
                error = ProviderProtocolError('structured_truncated')
                error.diagnostic_stage = 'structured_completion'
                raise error
            text = _extract_response_text(data)
            if len(text) > self._output_limit(request, scope):
                raise InvalidGatewayInput('OUTPUT_TOO_LONG')
            if response_format.get('caller_validates') is True:
                # The caller fits and checks the result itself, so a reply that is slightly off the contract
                # (a long label, a missing optional key, text around the JSON) is handed over, not thrown away.
                if not text:
                    raise ProviderProtocolError('empty_output')
                return GatewayResponse(text, request, self.config.provider, self.config.model)
            # Remove a complete Markdown wrapper only; never guess missing JSON.
            fenced = re.fullmatch(r'\s*```(?:json)?\s*\n(.*?)\n```\s*', text, re.DOTALL | re.IGNORECASE)
            if fenced:
                text = fenced.group(1)
            try:
                value = json.loads(text)
                validator.validate(value)
                return GatewayResponse(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False), request, self.config.provider, self.config.model)
            except (ValueError, ValidationError):
                if attempt + 1 == attempts:
                    error = ProviderProtocolError('structured_validation_failed')
                    error.diagnostic_stage = 'structured_validation'
                    raise error from None
                current = [*current, {'role':'system', 'content':'The previous structured result was invalid. Produce the required JSON once more from the original input; do not add facts or change frozen text.'}]

    async def complete_with_tools(
        self,
        *,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, object]],
        tool_choice: str,
        request_id: str | None = None,
    ) -> Sequence[GatewayToolCall]:
        if tool_choice != "required":
            raise InvalidGatewayInput("REQUIRED_TOOL_CHOICE")
        request = request_id or uuid.uuid4().hex
        capabilities = model_capabilities(self.config.base_url, self.config.model, self.config.provider_options)
        single = tools[0].get('function') if len(tools) == 1 and isinstance(tools[0], Mapping) else None
        async def structured_tool(*, attempts):
            if not isinstance(single, Mapping) or not isinstance(single.get('parameters'), Mapping):
                raise ProviderProtocolError('unsupported_tool_fallback')
            result = await self._structured_completion(messages, {'type':'json_schema',
                'name':single['name'], 'schema':single['parameters']}, request, attempts=attempts)
            return (GatewayToolCall(name=single['name'], arguments=json.loads(result.text)),)
        if not capabilities.tools or (capabilities.json_schema and single is not None):
            return await structured_tool(attempts=2)
        body = self._body(messages, stream=False, request_id=request)
        if self.config.api_style == 'chat_completions' and capabilities.thinking == 'qwen':
            body.update(capabilities.reasoning_parameters(False))
        if self.config.api_style == "responses":
            converted: list[dict[str, object]] = []
            for tool in tools:
                function = tool.get("function") if isinstance(tool, Mapping) else None
                if not isinstance(function, Mapping):
                    raise InvalidGatewayInput("INVALID_TOOL")
                converted.append(
                    {
                        "type": "function",
                        "name": function.get("name"),
                        "description": function.get("description", ""),
                        "parameters": function.get("parameters", {}),
                    }
                )
            body["tools"] = converted
        else:
            body["tools"] = list(tools)
        if self.config.api_style != "chat_completions" or capabilities.tool_choice:
            body["tool_choice"] = tool_choice
        try:
            data = await self._post_json(body, request, label='tool-call')
        except ProviderRejected as error:
            if single is not None and getattr(error, 'diagnostic_detail', None) in {'unsupported_tools', 'unsupported_tool_choice'}:
                return await structured_tool(attempts=1)
            raise
        if _extract_finish_reason(data) == 'length' or data.get('status') in {'incomplete', 'failed'}:
            error = ProviderProtocolError('tool_truncated')
            error.diagnostic_stage = 'tool_completion'
            raise error
        try:
            calls = _extract_tool_calls(data)
            if not calls:
                raise ProviderProtocolError("missing_tools")
            if single is not None and len(calls) != 1:
                raise ProviderProtocolError('invalid_tool_count')
            for call in calls:
                function = next((t.get('function') for t in tools if isinstance(t, Mapping)
                                 and isinstance(t.get('function'), Mapping) and t['function'].get('name') == call.name), None)
                if function is None:
                    raise ProviderProtocolError('unexpected_tool')
                try:
                    json.dumps(call.arguments, allow_nan=False)
                    # Native tools retain caller-owned semantic validation and
                    # optional-field defaults; strict schema validation belongs
                    # to the synthetic JSON fallback above.
                except ValueError:
                    raise ProviderProtocolError('invalid_tool_schema') from None
        except GatewayError as exc:
            exc.diagnostic_stage = "tool_parse"
            if isinstance(single, Mapping):
                try:
                    return await structured_tool(attempts=1)
                except ProviderProtocolError:
                    raise exc from None
            raise
        return calls

    async def stream(self, messages: Sequence[Mapping[str, Any]], *, request_id: str | None = None) -> AsyncIterator[GatewayDelta]:
        async for delta in self._stream(
            messages,
            request_id=request_id,
            scope=None,
        ):
            yield delta

    async def stream_scoped(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None = None,
        scope: GatewayRequestScope,
    ) -> AsyncIterator[GatewayDelta]:
        async for delta in self._stream(
            messages,
            request_id=request_id,
            scope=scope,
        ):
            yield delta

    async def _stream(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request_id: str | None,
        scope: GatewayRequestScope | None,
    ) -> AsyncIterator[GatewayDelta]:
        request = request_id or uuid.uuid4().hex
        from runtime.reply.web_search import prepare_search
        messages = await prepare_search(self, messages, scope.value if scope is not None else None, request)
        try:
            async for delta in self._stream_prepared(messages, request=request, scope=scope):
                yield delta
        except GatewayError as exc:
            if exc.code != 'PROVIDER_USAGE_PENDING' or not request.startswith('personal-chat:'):
                raise
            # The supplier stopped half way through its answer (or never answered and the
            # second supplier could not either). That call is not charged and nothing has
            # been yielded yet (a reply is buffered until it is complete), so a QQ reply is
            # asked for once more instead of telling the user to wait; the relay gives the
            # new call its own id.
            async for delta in self._stream_prepared(messages, request=request, scope=scope):
                yield delta

    async def _stream_prepared(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        request: str,
        scope: GatewayRequestScope | None,
    ) -> AsyncIterator[GatewayDelta]:
        max_reasoning = self._uses_max_reasoning(scope)
        body = self._body(
            messages,
            stream=True,
            max_reasoning=max_reasoning,
            scope=scope,
            request_id=request,
        )
        if self.config.api_style == "chat_completions" and model_capabilities(
            self.config.base_url, self.config.model, self.config.provider_options
        ).stream_usage:
            body["stream_options"] = {"include_usage": True}
        key = self._ensure_configured()
        timeout = aiohttp.ClientTimeout(
            total=self._request_timeout_seconds(max_reasoning=max_reasoning)
        )
        from runtime.model_policy import encode_chat
        body = encode_chat(body, self._url())
        if request.startswith('personal-chat:'):
            encoded_size = len(json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
            from runtime.reply.context_budget import PERSONAL_CHAT_MAX_INPUT_BYTES
            if encoded_size > PERSONAL_CHAT_MAX_INPUT_BYTES:
                error = InvalidGatewayInput('INPUT_TOO_LONG')
                error.failure_context = dict(failure_stage='writer_context', failure_detail='final_rules_budget',
                    input_bytes=encoded_size, max_input_bytes=PERSONAL_CHAT_MAX_INPUT_BYTES,
                    input_chars=sum(len(m.get('content', '')) for m in body.get('messages', []) if isinstance(m.get('content'), str)),
                    max_input_chars=self.config.max_input_chars)
                raise error
        for attempt in range(self.config.max_retries + 1):
            usage = None
            response = None
            terminal_finish_reason = None
            buffered = []
            outcome = "error"
            try:
                async with relay_session.session(timeout) as session:
                    self.mark_network_call()
                    async with session.post(
                        self._url(),
                        ssl=client_tls_context(),
                        json=body,
                        headers=self._headers(key, request, _scope_label(scope)),
                    ) as response:
                        status = response.status
                        await _check_provider_quota(response)
                        if status == 429 or status >= 500:
                            if attempt < self.config.max_retries:
                                await self._retry_wait(attempt, response)
                                continue
                            raise ProviderRetryableError(status)
                        if status >= 400:
                            raise ProviderRejected(status)
                        saw_delta = False
                        index = 0
                        buffered: list[str] = []
                        buffered_chars = 0
                        terminal_finish_reason: str | None = None
                        async for raw_line in response.content:
                            line = raw_line.decode("utf-8", errors="replace").strip()
                            if not line or not line.startswith("data:"):
                                continue
                            payload = line[5:].strip()
                            if payload == "[DONE]":
                                break
                            try:
                                data = json.loads(payload)
                            except (UnicodeError, json.JSONDecodeError):
                                if terminal_finish_reason == "stop":
                                    break
                                raise ProviderProtocolError('invalid_stream_chunk') from None
                            if isinstance(data, Mapping):
                                if data.get('error'):
                                    error = data['error']
                                    if isinstance(error, Mapping) and error.get('code') in {'usage_unavailable', 'upstream_unavailable_usage_pending'}:
                                        exc = GatewayError('PROVIDER_USAGE_PENDING', retryable=False, status=status)
                                        _record_provider_failure(exc, response)
                                        raise exc
                                    raise ProviderProtocolError('stream_error')
                                usage = data.get("usage") or (data.get("response", {}).get("usage") if isinstance(data.get("response"), Mapping) else None) or usage
                            if terminal_finish_reason is not None:
                                continue
                            text = _extract_stream_text(data)
                            finish_reason = _extract_finish_reason(data)
                            if text:
                                saw_delta = True
                                buffered_chars += len(text)
                                if buffered_chars > self._output_limit(request, scope):
                                    raise InvalidGatewayInput("OUTPUT_TOO_LONG")
                                buffered.append(text)
                            if finish_reason:
                                terminal_finish_reason = finish_reason
                                # Usage may arrive in a final choices=[] event after finish_reason.
                                if not body.get("stream_options", {}).get("include_usage") and not response.headers.get("X-Request-ID"):
                                    break
                        outcome = "response"
                        if terminal_finish_reason == "length":
                            # Retrying an exhausted output budget repeats billed work.
                            raise ProviderProtocolError('output_truncated')
                        if not saw_delta or not any(part.strip() for part in buffered):
                            raise ProviderProtocolError('empty_output')
                        for text in buffered:
                            yield GatewayDelta(text, request, index=index)
                            index += 1
                        if terminal_finish_reason:
                            yield GatewayDelta(
                                "",
                                request,
                                index=index,
                                finish_reason=terminal_finish_reason,
                            )
                        return
            except ProviderProtocolError as exc:
                _record_provider_failure(exc, response)
                if not exc.retryable:
                    raise
                if attempt < self.config.max_retries:
                    await self._retry_wait(attempt)
                    continue
                raise
            except asyncio.TimeoutError:
                if terminal_finish_reason == "stop" and buffered:
                    outcome = "response"
                    for index, text in enumerate(buffered):
                        yield GatewayDelta(text, request, index=index)
                    yield GatewayDelta("", request, index=len(buffered), finish_reason="stop")
                    return
                outcome = "timeout"
                if attempt < self.config.max_retries:
                    await self._retry_wait(attempt)
                    continue
                raise ProviderTimeout() from None
            except aiohttp.ClientError:
                if terminal_finish_reason == "stop" and buffered:
                    outcome = "response"
                    for index, text in enumerate(buffered):
                        yield GatewayDelta(text, request, index=index)
                    yield GatewayDelta("", request, index=len(buffered), finish_reason="stop")
                    return
                outcome = "transport_error"
                if attempt < self.config.max_retries:
                    await self._retry_wait(attempt)
                    continue
                raise ProviderUnavailable() from None
            finally:
                record_usage(usage, purpose=purpose_for(request), outcome=outcome)
        raise ProviderUnavailable()


def _extract_response_text(data: Mapping[str, Any]) -> str:
    output_text = data.get("output_text")
    if isinstance(output_text, str):
        return output_text.strip()
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        choice = choices[0]
        if isinstance(choice, Mapping):
            message = choice.get("message", choice)
            if isinstance(message, Mapping):
                return _content_to_text(message.get("content", "")).strip()
    output = data.get("output")
    if isinstance(output, list):
        parts: list[str] = []
        for item in output:
            if not isinstance(item, Mapping):
                continue
            content = item.get("content")
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, Mapping) and isinstance(block.get("text"), str):
                        parts.append(block["text"])
            elif isinstance(content, str):
                parts.append(content)
        return "".join(parts).strip()
    return ""


def _extract_tool_calls(data: Mapping[str, Any]) -> tuple[GatewayToolCall, ...]:
    raw_calls: list[Mapping[str, Any]] = []
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        choice = choices[0]
        if isinstance(choice, Mapping):
            message = choice.get("message", choice)
            if isinstance(message, Mapping) and isinstance(message.get("tool_calls"), list):
                tool_calls = message["tool_calls"]
                if any(not isinstance(item, Mapping) for item in tool_calls):
                    raise ProviderProtocolError("invalid_tool_entry")
                if any(not isinstance(item.get("function"), Mapping) for item in tool_calls):
                    raise ProviderProtocolError("invalid_tool_entry")
                raw_calls.extend(tool_calls)
    output = data.get("output")
    if isinstance(output, list):
        raw_calls.extend(
            item
            for item in output
            if isinstance(item, Mapping) and item.get("type") == "function_call"
        )

    calls: list[GatewayToolCall] = []
    for raw in raw_calls:
        function = raw.get("function")
        source = function if isinstance(function, Mapping) else raw
        name = source.get("name")
        arguments = source.get("arguments")
        if not isinstance(name, str) or not name:
            raise ProviderProtocolError("invalid_tool_name")
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                raise ProviderProtocolError("invalid_tool_arguments") from None
        if not isinstance(arguments, Mapping):
            raise ProviderProtocolError("invalid_tool_arguments")
        calls.append(GatewayToolCall(name=name, arguments=dict(arguments)))
    return tuple(calls)


def _content_to_text(value: Any) -> str:
    # Streaming chunks may consist entirely of meaningful spaces or newlines.
    # Normalize only a completed response, never individual deltas.
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, Mapping) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def _extract_stream_text(data: Mapping[str, Any]) -> str:
    delta = data.get("delta")
    if isinstance(delta, str):
        return delta
    if isinstance(delta, Mapping):
        return _content_to_text(delta.get("content", delta.get("text", "")))
    choices = data.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        choice_delta = choices[0].get("delta", {})
        if isinstance(choice_delta, Mapping):
            return _content_to_text(choice_delta.get("content", ""))
    if data.get("type") in {"response.output_text.delta", "response.content_part.added"}:
        return _content_to_text(data.get("delta", data.get("text", "")))
    return ""


def _extract_finish_reason(data: Mapping[str, Any]) -> str | None:
    if isinstance(data.get("finish_reason"), str):
        return data["finish_reason"]
    choices = data.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        reason = choices[0].get("finish_reason")
        if isinstance(reason, str):
            return reason
    event_type = data.get("type")
    if event_type in {"response.completed", "response.done"}:
        return "stop"
    return None


ProviderFactory = Callable[[GatewayConfig], Gateway]
_PROVIDERS: dict[str, ProviderFactory] = {}


def register_provider(name: str, factory: ProviderFactory) -> None:
    normalized = str(name).strip().lower()
    if not normalized or not callable(factory):
        raise ValueError("provider registration requires a name and callable")
    _PROVIDERS[normalized] = factory


def create_gateway(
    config: GatewayConfig,
    *,
    key_resolver: Callable[[], str | None] | None = None,
) -> Gateway:
    def build_base(
        current: GatewayConfig,
        resolver: Callable[[], str | None] | None = None,
    ) -> Gateway:
        if not current.feature_enabled or current.provider in {"", "none"}:
            return UnconfiguredAdapter()
        if current.provider == "mock":
            return OfflineDeterministicAdapter(current)
        if current.provider == "openai_compatible":
            return OpenAICompatibleAdapter(current, key_resolver=resolver)
        factory = _PROVIDERS.get(current.provider)
        if factory is None:
            raise ProviderUnavailable()
        return factory(current)

    primary = build_base(config, key_resolver)
    fallback_name = config.fallback_provider.strip().lower()
    if fallback_name in {"", "none", config.provider}:
        return primary
    fallback = build_base(
        replace(
            config,
            provider=fallback_name,
            base_url="",
            api_key_env="",
            requires_api_key=False,
            fallback_provider="none",
        )
    )
    return FallbackAdapter(primary, fallback)


def api_key_configured(config: GatewayConfig, *, environ: Mapping[str, str] | None = None) -> bool:
    if not config.api_key_env:
        return False
    return bool((environ or os.environ).get(config.api_key_env))


# Friendly names for integrations that describe the same adapters as gateways.
OpenAICompatibleGateway = OpenAICompatibleAdapter
MockAdapter = OfflineDeterministicAdapter
LLMConfig = GatewayConfig


__all__ = [
    "ALLOWED_ROLES",
    "Gateway",
    "GatewayConfig",
    "GatewayDelta",
    "GatewayError",
    "GatewayToolCall",
    "FallbackAdapter",
    "GatewayResponse",
    "GatewayRequestScope",
    "InvalidGatewayInput",
    "LLMConfig",
    "MockAdapter",
    "OfflineDeterministicAdapter",
    "OpenAICompatibleAdapter",
    "OpenAICompatibleGateway",
    "ProviderFactory",
    "ProviderProtocolError",
    "ProviderEmptyResponse",
    "ProviderRejected",
    "ProviderRetryableError",
    "ProviderTimeout",
    "ProviderUnavailable",
    "UnconfiguredAdapter",
    "api_key_configured",
    "create_gateway",
    "load_gateway_config",
    "register_provider",
    "validate_messages",
]
