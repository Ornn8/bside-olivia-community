"""Durable, content-free outbox for canonical conversation-memory delivery.

The current letter store is already written atomically before optional stages
run.  This outbox scans only persisted COMPLETED revisions, delegates the exact
user/assistant exchange to :mod:`runtime.memory.conversation_memory_delivery`, and records
only source identity, terminal status, attempts, and stable error codes in its
own SQLite journal.  No message text is copied into the journal.
"""

from __future__ import annotations

import asyncio
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import hashlib
from types import SimpleNamespace
from pathlib import Path
import re
import sqlite3
import time
from typing import Mapping, Protocol, Sequence, runtime_checkable

from runtime import store_rows
from runtime.memory.conversation_memory_delivery import (
    CanonicalMemoryDelivery,
    CanonicalMemoryDeliveryError,
    CanonicalMemoryDeliveryResult,
    CanonicalMemoryDeliveryStatus,
)


OUTBOX_SCHEMA_VERSION = 1
_MAX_COMPLETED_FAILURES = 3
_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,160}$")
_ERROR_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,95}$")
_TERMINAL = frozenset(
    {
        CanonicalMemoryDeliveryStatus.WRITTEN.value,
        CanonicalMemoryDeliveryStatus.DUPLICATE.value,
    }
)


# With the same saved text and nothing left to deliver, the background loop looks again only this often.
QUIET_SECONDS = 60
# What received_user_originals reads of a row; the rest of a chat row is 90% of its size.
_RECEIPT_FIELDS = ('origin', 'read_only', 'letter_id', 'letter_status', 'channel', 'life_received_at', 'created_at',
                   'binding_id', 'source_messages', 'content', 'reply_revision')


@dataclass(frozen=True)
class _Work:
    """What one version of the saved store holds for memory."""
    deliveries: tuple
    ignored: int
    received: tuple
    restored_dates: Mapping[str, object]


class ConversationMemoryOutboxError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class OutboxScanResult:
    status: str
    discovered: int = 0
    delivered: int = 0
    duplicates: int = 0
    pending: int = 0
    ignored: int = 0
    error_code: str | None = None

    def __post_init__(self) -> None:
        if self.status not in {"available", "degraded", "unavailable"}:
            raise ValueError("outbox scan status is invalid")
        for name in ("discovered", "delivered", "duplicates", "pending", "ignored"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.error_code is not None and not _ERROR_RE.fullmatch(self.error_code):
            raise ValueError("outbox error code is invalid")
        if self.status == "unavailable" and self.error_code is None:
            raise ValueError("unavailable outbox result requires an error code")

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "status": self.status,
            "discovered": self.discovered,
            "delivered": self.delivered,
            "duplicates": self.duplicates,
            "pending": self.pending,
            "ignored": self.ignored,
        }
        if self.error_code is not None:
            payload["error_code"] = self.error_code
        return payload


@runtime_checkable
class CanonicalMemoryCommitter(Protocol):
    async def commit(
        self,
        delivery: CanonicalMemoryDelivery,
    ) -> CanonicalMemoryDeliveryResult: ...


class CanonicalMemoryOutbox:
    """Recoverable exactly-once coordinator over persisted letter revisions."""

    def __init__(
        self,
        state_path: Path,
        journal_path: Path,
        committer: CanonicalMemoryCommitter,
        *,
        user_id: str = "local-user",
        archive_memory=None,
    ) -> None:
        state = Path(state_path)
        journal = Path(journal_path)
        if str(state) in {"", "."} or state.exists() and state.is_dir():
            raise ValueError("an explicit letter state file is required")
        if str(journal) in {"", "."} or journal.exists() and journal.is_dir():
            raise ValueError("an explicit outbox journal file is required")
        if not isinstance(committer, CanonicalMemoryCommitter):
            raise TypeError("a canonical memory committer is required")
        if not isinstance(user_id, str) or not _ID_RE.fullmatch(user_id):
            raise ValueError("outbox user_id is invalid")
        journal.parent.mkdir(parents=True, exist_ok=True)
        self.state_path = state
        self.journal_path = journal
        self.committer = committer
        self.user_id = user_id
        self.archive_memory = archive_memory
        self._scan_lock = asyncio.Lock()
        self._rejudge = None
        self._row_work = {}      # row key -> (its saved text, what it holds for memory)
        self._work = None        # (which saved version, its _Work)
        self._quiet = None       # (which saved version, result, when) after a scan that left nothing to do
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.journal_path, timeout=5)
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialize(self) -> None:
        try:
            with self._connect() as connection:
                version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                if version not in {0, OUTBOX_SCHEMA_VERSION}:
                    raise ConversationMemoryOutboxError(
                        "MEMORY_OUTBOX_SCHEMA_UNSUPPORTED"
                    )
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS canonical_memory_deliveries (
                        source_id TEXT PRIMARY KEY,
                        letter_id TEXT NOT NULL,
                        revision INTEGER NOT NULL CHECK (revision >= 1),
                        status TEXT NOT NULL CHECK (
                            status IN ('written', 'duplicate', 'pending', 'unavailable')
                        ),
                        attempts INTEGER NOT NULL CHECK (attempts >= 0),
                        last_error_code TEXT,
                        updated_at TEXT NOT NULL
                    );
                    CREATE UNIQUE INDEX IF NOT EXISTS
                        idx_canonical_memory_letter_revision
                        ON canonical_memory_deliveries(letter_id, revision);
                    CREATE TABLE IF NOT EXISTS canonical_memory_failure_budget (
                        source_id TEXT PRIMARY KEY REFERENCES canonical_memory_deliveries(source_id),
                        failures INTEGER NOT NULL CHECK (failures >= 0)
                    );
                    CREATE TABLE IF NOT EXISTS canonical_memory_retry_limit (
                        source_id TEXT PRIMARY KEY REFERENCES canonical_memory_deliveries(source_id),
                        failure_limit INTEGER NOT NULL CHECK (failure_limit >= 3)
                    );
                    """
                )
                connection.execute(f"PRAGMA user_version={OUTBOX_SCHEMA_VERSION}")
        except ConversationMemoryOutboxError:
            raise
        except (OSError, sqlite3.Error, ValueError) as exc:
            raise ConversationMemoryOutboxError(
                "MEMORY_OUTBOX_INITIALIZATION_FAILED"
            ) from exc

    async def scan_once(self) -> OutboxScanResult:
        async with self._scan_lock:
            self._quiet = None
            try:
                version = store_rows.signature(self.state_path)
                work = self._read_work(version)
                terminal_sources = self._terminal_sources()
            except ConversationMemoryOutboxError as exc:
                return OutboxScanResult("unavailable", error_code=exc.code)

            received, deliveries, ignored = work.received, work.deliveries, work.ignored
            discovered = delivered = duplicates = pending = 0
            try:
                from .received_user_originals import index_received_rows
                await asyncio.to_thread(index_received_rows, getattr(self.committer, 'memory', None), received,
                    user_id=self.user_id, memory_lifecycle=getattr(self.committer, 'memory_lifecycle', None))
            except Exception:
                # Canonical delivery remains independent; retry from durable state.
                pending += 1
            # Prioritize fresh originals when an old, already-completed account
            # first builds its local index. Canonical commits retain store order.
            index_original = getattr(self.committer, "index_original", None)
            indexed = 0
            if callable(index_original):
                for delivery in sorted(deliveries, key=lambda d: d.occurred_at, reverse=True):
                    indexed += bool(await index_original(delivery))
                    if indexed >= 20:
                        break
            for delivery in deliveries:
                discovered += 1
                if delivery.source_id in terminal_sources:
                    duplicates += 1
                    continue
                if self._budget_exhausted(delivery.source_id):
                    pending += 1
                    continue
                result = await self.committer.commit(delivery)
                drain = getattr(self.committer, "drain_completed", None)
                if callable(drain):
                    for completed_delivery, completed_result in drain():
                        self._record(completed_delivery, completed_result)
                        if completed_result.status in {
                            CanonicalMemoryDeliveryStatus.WRITTEN, CanonicalMemoryDeliveryStatus.DUPLICATE,
                            CanonicalMemoryDeliveryStatus.SKIPPED,
                        }:
                            terminal_sources.add(completed_delivery.source_id)
                if result.status is CanonicalMemoryDeliveryStatus.WRITTEN:
                    delivered += 1
                    self._record(delivery, result)
                elif result.status is CanonicalMemoryDeliveryStatus.DUPLICATE:
                    duplicates += 1
                    self._record(delivery, result)
                elif result.status is CanonicalMemoryDeliveryStatus.SKIPPED:
                    ignored += 1
                    self._record(delivery, result)
                else:
                    pending += 1
                    self._record(delivery, result)
                if result.status in {
                    CanonicalMemoryDeliveryStatus.WRITTEN, CanonicalMemoryDeliveryStatus.DUPLICATE,
                    CanonicalMemoryDeliveryStatus.SKIPPED,
                }:
                    terminal_sources.add(delivery.source_id)

            indexed += await self._index_archive_originals(work.restored_dates)
            refresh = getattr(self.committer, 'refresh_relationship_memory', None)
            if callable(refresh):
                await refresh(self.user_id)
            status = "degraded" if pending else "available"
            result = OutboxScanResult(
                status,
                discovered=discovered,
                delivered=delivered,
                duplicates=duplicates,
                pending=pending,
                ignored=ignored,
            )
            if not (pending or delivered or indexed) and not getattr(self.committer, 'delivery_pending', False):
                self._quiet = (version, result, time.monotonic())
            return result

    async def poll(self) -> OutboxScanResult:
        """The background loop's scan. While the saved store is the one the last scan finished with, there is
        nothing new to find: a long history is not gone through again every few seconds."""
        quiet = self._quiet
        if (quiet is not None and time.monotonic() - quiet[2] < QUIET_SECONDS
                and store_rows.signature(self.state_path) == quiet[0]):
            refresh = getattr(self.committer, 'refresh_relationship_memory', None)
            if callable(refresh):
                await refresh(self.user_id)
            return quiet[1]
        return await self.scan_once()

    async def rejudge_step(self) -> str:
        """One paced step of the one-time QQ second look (runtime.memory.qq_memory_rejudge)."""
        if self._rejudge is None:
            from .qq_memory_rejudge import QqMemoryRejudge

            self._rejudge = QqMemoryRejudge(self)
        return await self._rejudge.step()

    async def _index_archive_originals(self, restored_dates=None) -> int:
        """Returns how many it indexed: while there are more, the next scan goes on with them."""
        list_legacy = getattr(self.archive_memory, "list_legacy", None)
        index = getattr(self.committer, "index_original", None)
        if not callable(list_legacy) or not callable(index):
            return 0
        try:
            rows = await asyncio.to_thread(list_legacy)
        except Exception:
            return 1  # Archive failures must not block canonical delivery; retry next scan.
        indexed = 0
        deliveries = []
        # Dates the user restored in the mailbox stamp the derived recall index,
        # so a question naming that day finds those letters. Originals stay unchanged.
        from runtime.imports.letter_maintenance import key as maintenance_key
        if restored_dates is None:
            try:
                restored_dates = self._read_work(store_rows.signature(self.state_path)).restored_dates
            except ConversationMemoryOutboxError:
                restored_dates = {}
        from .archive_dates import estimate_dates
        rows = [row for row in rows if isinstance(row, Mapping)]
        estimates = estimate_dates(rows)
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            metadata = row.get("metadata", {})
            if not isinstance(metadata, Mapping) or metadata.get("import_kind") not in {
                "official_text_reply", "offline_recovered_text_reply", "local_letter_backup_v1",
            }:
                continue
            source = row.get("source_record_id")
            user_text, reply = metadata.get("user_content"), metadata.get("reply_text")
            if not isinstance(source, str) or not source or not all(isinstance(v, str) for v in (user_text, reply)):
                continue
            edit = restored_dates.get(maintenance_key(row)) if restored_dates else None
            restored = _timestamp(edit.get("created_at")) if isinstance(edit, Mapping) else None
            stamp = restored or _timestamp(row.get("occurred_at"))
            occurred = restored.isoformat() if restored else row.get("occurred_at")
            digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
            source_id = ("history:offline:" if source.startswith("offline-letter-pairs:") else "history:") + digest
            delivery = SimpleNamespace(user_id=self.user_id, source_id=source_id,
                user_message=user_text, assistant_message=reply, occurred_at=stamp,
                lifecycle_at=_timestamp(row.get("imported_at")) or stamp or datetime.fromtimestamp(0, timezone.utc),
                content_hash=hashlib.sha256(json.dumps([user_text, reply, occurred], ensure_ascii=False).encode("utf-8")).hexdigest())
            # An undated letter keeps an unknown index time, but is indexed in its place
            # among dated neighbours instead of after the whole dated archive.
            estimate = estimates.get(source) if stamp is None else None
            deliveries.append((stamp or (estimate.stamp if estimate else None), delivery))
        register = getattr(self.committer, "register_archive_sources", None)
        if callable(register):
            try:
                await register(self.user_id, [delivery.source_id for _, delivery in deliveries])
            except Exception:
                pass  # Progress is optional; indexing still proceeds.
        epoch = datetime.fromtimestamp(0, timezone.utc)
        for _, delivery in sorted(deliveries, key=lambda item: item[0] or epoch, reverse=True):
            indexed += bool(await index(delivery))
            if indexed >= 20:
                break
        return indexed

    def health(self) -> dict[str, object]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT status, COUNT(*) FROM canonical_memory_deliveries "
                    "GROUP BY status"
                ).fetchall()
                attempts = int(
                    connection.execute(
                        "SELECT COALESCE(SUM(attempts), 0) "
                        "FROM canonical_memory_deliveries"
                    ).fetchone()[0]
                )
                failures = connection.execute(
                    "SELECT last_error_code, COUNT(*) FROM canonical_memory_deliveries "
                    "WHERE status IN ('pending', 'unavailable') "
                    "GROUP BY last_error_code ORDER BY COUNT(*) DESC, last_error_code LIMIT 16"
                ).fetchall()
                exhausted = connection.execute(
                    "SELECT COUNT(*) FROM canonical_memory_failure_budget b "
                    "JOIN canonical_memory_deliveries d USING(source_id) "
                    "LEFT JOIN canonical_memory_retry_limit r USING(source_id) "
                    "WHERE b.failures >= COALESCE(r.failure_limit, ?) AND d.status IN ('pending', 'unavailable')",
                    (_MAX_COMPLETED_FAILURES,),
                ).fetchone()[0]
        except (OSError, sqlite3.Error, ValueError):
            return {
                "status": "unavailable",
                "provider": "sqlite-outbox",
                "reason_code": "MEMORY_OUTBOX_STORAGE_UNAVAILABLE",
            }
        counts = {str(status): int(count) for status, count in rows}
        pending = counts.get("pending", 0) + counts.get("unavailable", 0)
        result = {
            "status": "degraded" if pending else "available",
            "provider": "sqlite-outbox",
            "schema_version": OUTBOX_SCHEMA_VERSION,
            "terminal_count": counts.get("written", 0) + counts.get("duplicate", 0),
            "pending_count": pending,
            "attempt_count": attempts,
        }
        error_counts = {code: min(int(count), 1_000_000_000) for code, count in failures
                        if isinstance(code, str) and _ERROR_RE.fullmatch(code)}
        if error_counts:
            result["pending_error_counts"] = error_counts
        if exhausted:
            result["exhausted_count"] = int(exhausted)
            result["reason_code"] = "MEMORY_OUTBOX_RETRY_EXHAUSTED"
        return result

    def retry_exhausted_once(self) -> int:
        """Grant one extra completed failure per exhausted delivery on explicit request."""
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                rows = connection.execute(
                    "SELECT b.source_id, b.failures + 1 FROM canonical_memory_failure_budget b "
                    "JOIN canonical_memory_deliveries d USING(source_id) "
                    "LEFT JOIN canonical_memory_retry_limit r USING(source_id) "
                    "WHERE b.failures >= COALESCE(r.failure_limit, ?) "
                    "AND d.status IN ('pending', 'unavailable')",
                    (_MAX_COMPLETED_FAILURES,),
                ).fetchall()
                connection.executemany(
                    "INSERT INTO canonical_memory_retry_limit VALUES (?, ?) "
                    "ON CONFLICT(source_id) DO UPDATE SET failure_limit = excluded.failure_limit",
                    rows,
                )
                return len(rows)
        except (OSError, sqlite3.Error) as exc:
            raise ConversationMemoryOutboxError("MEMORY_OUTBOX_STORAGE_UNAVAILABLE") from exc

    def _budget_exhausted(self, source_id: str) -> bool:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT b.failures >= COALESCE(r.failure_limit, ?) "
                    "FROM canonical_memory_failure_budget b "
                    "LEFT JOIN canonical_memory_retry_limit r USING(source_id) WHERE b.source_id = ?",
                    (_MAX_COMPLETED_FAILURES, source_id),
                ).fetchone()
        except (OSError, sqlite3.Error) as exc:
            raise ConversationMemoryOutboxError("MEMORY_OUTBOX_STORAGE_UNAVAILABLE") from exc
        return row is not None and bool(row[0])

    def _read_work(self, version) -> _Work:
        """What the saved store holds for memory, parsing only the rows whose text changed since the last scan."""
        if version is not None and self._work is not None and self._work[0] == version:
            return self._work[1]
        snapshot = store_rows.saved(self.state_path)
        if snapshot is None:  # not written by this process (its first save is still to come): parse the file once
            payload = self._read_state()
            self._row_work = {}
            work = self._combine([self._rows_work(payload)], payload)
        else:
            rows = {}
            for key, text in snapshot.items():
                known = self._row_work.get(key)
                rows[key] = (known if known is not None and known[0] == text
                             else (text, self._rows_work({key[0]: [json.loads(text)]})))
            others = {name: json.loads(text) for name, text in snapshot.rest.items()
                      if name in {'midi_jobs', 'calls', 'letter_maintenance'}}
            work = self._combine([part for _, part in rows.values()] + [self._rows_work(others)], others)
            self._row_work = rows
        self._work = (version, work)
        return work

    def _rows_work(self, payload):
        """(what these rows deliver, per group of _memory_groups; the fields their receipts need)."""
        groups = []
        for group in self._memory_groups(payload):
            groups.append([_delivery_from_row(row, user_id=self.user_id) for row in group])
        return groups, [{name: row[name] for name in _RECEIPT_FIELDS if name in row}
                        for row in self._read_received_rows(payload)]

    def _combine(self, parts, payload) -> _Work:
        found = [delivery for group in zip(*(groups for groups, _ in parts)) for rows in group for delivery in rows]
        deliveries = tuple(delivery for delivery in found if delivery is not None)
        edits = payload.get('letter_maintenance') if isinstance(payload, Mapping) else None
        return _Work(deliveries, len(found) - len(deliveries), tuple(row for _, rows in parts for row in rows),
                     edits if isinstance(edits, Mapping) else {})

    def _read_state(self):
        """The parsed letter state file; None when there is none yet."""
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConversationMemoryOutboxError(
                "MEMORY_OUTBOX_STATE_UNAVAILABLE"
            ) from exc
        if not isinstance(payload, Mapping):
            raise ConversationMemoryOutboxError("MEMORY_OUTBOX_STATE_INVALID")
        return payload

    def _read_received_rows(self, payload=False):
        """Read durable user intake without changing canonical delivery eligibility."""
        if payload is False:
            payload = self._read_state()
        if payload is None:
            return ()
        if not isinstance(payload, Mapping):
            raise ConversationMemoryOutboxError('MEMORY_OUTBOX_STATE_INVALID')
        rows = []
        for key in ('letters', 'personal_chats'):
            values = payload.get(key, ())
            if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
                raise ConversationMemoryOutboxError('MEMORY_OUTBOX_STATE_INVALID')
            rows.extend(row for row in values if isinstance(row, Mapping))
        return tuple(rows)

    def _read_letters(self, payload=False) -> tuple[Mapping[str, object], ...]:
        if payload is False:
            payload = self._read_state()
        return tuple(row for group in self._memory_groups(payload) for row in group)

    def _memory_groups(self, payload) -> tuple[tuple[Mapping[str, object], ...], ...]:
        """The rows memory is made of, by kind; a store's rows keep their order within a kind."""
        if payload is None:
            return ()
        if not isinstance(payload, Mapping):
            raise ConversationMemoryOutboxError("MEMORY_OUTBOX_STATE_INVALID")
        letters = payload.get("letters", ())
        if not isinstance(letters, Sequence) or isinstance(letters, (str, bytes)):
            raise ConversationMemoryOutboxError("MEMORY_OUTBOX_STATE_INVALID")
        chats = payload.get("personal_chats", ())
        if not isinstance(chats, Sequence) or isinstance(chats, (str, bytes)):
            raise ConversationMemoryOutboxError("MEMORY_OUTBOX_STATE_INVALID")
        # The same outbox/committer owns both channels. Generated or uncertain
        # sends are never canonical memory even if their text is present.
        from runtime.image_understanding import image_memory_rows
        from runtime.incoming_media import media_memory_rows
        from runtime.personal_chat.daily_video_memory import memory_rows as video_memory_rows
        image_rows = tuple(image for row in (*letters, *chats) if isinstance(row, Mapping)
                           for image in image_memory_rows(row))
        media_rows = tuple(media for row in (*letters, *chats) if isinstance(row, Mapping)
                           for media in media_memory_rows(row))
        video_rows = tuple(video for row in chats if isinstance(row, Mapping)
                           for video in video_memory_rows(row))
        from runtime.piano import memory_rows as piano_memory_rows
        jobs = payload.get('midi_jobs', [])
        if not isinstance(jobs, list):
            raise ConversationMemoryOutboxError('MEMORY_OUTBOX_STATE_INVALID')
        from runtime.call.store import memory_rows as call_memory_rows
        calls = payload.get('calls', [])
        if not isinstance(calls, list):
            raise ConversationMemoryOutboxError('MEMORY_OUTBOX_STATE_INVALID')
        call_rows = tuple(item for row in calls if isinstance(row, Mapping) for item in call_memory_rows(row))
        piano_rows = tuple(item for row in (*chats, *jobs) if isinstance(row, Mapping)
                           for item in piano_memory_rows(row))
        from runtime.personal_chat.cover_chat import memory_rows as cover_memory_rows
        cover_rows = tuple(item for row in chats if isinstance(row, Mapping) for item in cover_memory_rows(row))
        return (tuple(row for row in letters if isinstance(row, Mapping)),
                tuple(row for row in chats if isinstance(row, Mapping)
                      and row.get("delivery_status") == "DELIVERED"), image_rows, media_rows, video_rows, piano_rows,
                cover_rows, call_rows)

    def _terminal_sources(self) -> set[str]:
        try:
            with closing(self._connect()) as connection:
                rows = connection.execute(
                    "SELECT source_id FROM canonical_memory_deliveries WHERE status IN ('written','duplicate')"
                ).fetchall()
        except (OSError, sqlite3.Error) as exc:
            raise ConversationMemoryOutboxError(
                "MEMORY_OUTBOX_STORAGE_UNAVAILABLE"
            ) from exc
        return {str(row[0]) for row in rows}

    def _record(
        self,
        delivery: CanonicalMemoryDelivery,
        result: CanonicalMemoryDeliveryResult,
    ) -> None:
        status = result.status.value
        if status == CanonicalMemoryDeliveryStatus.SKIPPED.value:
            # A successful no-op extraction is terminal.  The v1 journal's
            # existing duplicate state is the content-free terminal marker.
            status = CanonicalMemoryDeliveryStatus.DUPLICATE.value
        error_code = result.error_code
        if status == "pending" and error_code is None:
            error_code = "MEMORY_PROVIDER_DISABLED"
        timestamp = datetime.now(timezone.utc).isoformat()
        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO canonical_memory_deliveries (
                        source_id, letter_id, revision, status,
                        attempts, last_error_code, updated_at
                    ) VALUES (?, ?, ?, ?, 1, ?, ?)
                    ON CONFLICT(source_id) DO UPDATE SET
                        status = excluded.status,
                        attempts = canonical_memory_deliveries.attempts + 1,
                        last_error_code = excluded.last_error_code,
                        updated_at = excluded.updated_at
                    """,
                    (
                        delivery.source_id,
                        delivery.letter_id,
                        delivery.revision,
                        status,
                        error_code,
                        timestamp,
                    ),
                )
                if result.completed_failure:
                    connection.execute(
                        "INSERT INTO canonical_memory_failure_budget(source_id, failures) VALUES (?, 1) "
                        "ON CONFLICT(source_id) DO UPDATE SET failures = failures + 1",
                        (delivery.source_id,),
                    )
        except (OSError, sqlite3.Error) as exc:
            raise ConversationMemoryOutboxError(
                "MEMORY_OUTBOX_STORAGE_UNAVAILABLE"
            ) from exc


async def run_outbox_forever(
    outbox: CanonicalMemoryOutbox,
    *,
    interval_seconds: float = 5.0,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Poll atomic state snapshots; cancellation never changes canonical text."""

    if not isinstance(outbox, CanonicalMemoryOutbox):
        raise TypeError("a canonical memory outbox is required")
    if not 0.25 <= interval_seconds <= 3600:
        raise ValueError("outbox interval is invalid")
    stopper = stop_event or asyncio.Event()
    while not stopper.is_set():
        try:
            await outbox.scan_once()
        except (ConversationMemoryOutboxError, OSError, sqlite3.Error):
            pass
        try:
            await asyncio.wait_for(stopper.wait(), timeout=interval_seconds)
        except asyncio.TimeoutError:
            continue


def _delivery_from_row(
    row: Mapping[str, object],
    *,
    user_id: str,
) -> CanonicalMemoryDelivery | None:
    if row.get('_deleted_parts'):
        return None
    if str(row.get("letter_status", "")).upper() != "COMPLETED":
        return None
    origin = row.get("origin", "user")
    if not isinstance(origin, str) or origin not in {"user", "proactive"}:
        return None
    letter_id = row.get("letter_id")
    revision = row.get("reply_revision", 1)
    user_message = row.get("content")
    assistant_message = row.get("reply_text")
    if origin == "proactive" and user_message != "":
        return None
    occurred_at = _row_time(row)
    try:
        return CanonicalMemoryDelivery(
            letter_id=letter_id,  # type: ignore[arg-type]
            revision=revision,  # type: ignore[arg-type]
            user_message=user_message,  # type: ignore[arg-type]
            assistant_message=assistant_message,  # type: ignore[arg-type]
            occurred_at=occurred_at,
            user_id=user_id,
            origin=origin,  # type: ignore[arg-type]
        )
    except (CanonicalMemoryDeliveryError, TypeError, ValueError):
        return None


def _row_time(row: Mapping[str, object]) -> datetime:
    for key in (
        "private_world_occurred_at",
        "replied_at",
        "created_at",
    ):
        parsed = _timestamp(row.get(key))
        if parsed is not None:
            return parsed
    return datetime.fromtimestamp(0, tz=timezone.utc)


def _timestamp(value: object) -> datetime | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed
    return None


__all__ = [
    "CanonicalMemoryCommitter",
    "CanonicalMemoryOutbox",
    "ConversationMemoryOutboxError",
    "OUTBOX_SCHEMA_VERSION",
    "OutboxScanResult",
    "run_outbox_forever",
]
