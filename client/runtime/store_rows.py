"""The saved store (state.json) as one piece of JSON text per letter or chat row.

An account with a long record (3,000+ chats, 45 MB) spent most of its time turning the same finished
rows into text and back: on every save, and again in the memory outbox every few seconds. A row's text
is kept here and used again while the row is the same, and readers of the saved file get the row texts
of the last save, so they only parse the rows that changed. The file itself is byte for byte what
``json.dumps(payload, ensure_ascii=False, sort_keys=True)`` gives.
"""
from __future__ import annotations

import inspect
import json
import logging
import os
import time

log = logging.getLogger(__name__)
ROWS = ('letters', 'personal_chats')
RECENT = 300                   # the newest rows of a collection are written out afresh on every save
SETTLED_SECONDS = 2 * 86400    # and so is every row younger than this
CHECK_EVERY = 16               # of the older rows, a quick save still writes out one in this many, in turn
FULL_PASS_SECONDS = 1800       # a follower of the saved rows looks at all of them again this often
_ACTIVE = frozenset({'PENDING', 'PROCESSING', 'QUEUED', 'RUNNING', 'PLANNING', 'RECEIVED', 'GENERATING', 'GENERATED',
                     'MEDIA_PENDING', 'SENDING'})
_encode = json.JSONEncoder(ensure_ascii=False, sort_keys=True).encode


class Snapshot:
    """One save: the text of every row, in store order, and of the other collections."""
    __slots__ = ('rows', 'rest', 'full')

    def __init__(self, rows, rest, full):
        self.rows, self.rest, self.full = rows, rest, full

    def data(self) -> bytes:
        parts = []
        for name in sorted((*self.rows, *self.rest)):
            text = (b'[' + b', '.join([text for _, text in self.rows[name]]) + b']' if name in self.rows
                    else self.rest[name])
            parts.append(_encode(name).encode() + b': ' + text)
        return b'{' + b', '.join(parts) + b'}'

    def same(self, other) -> bool:
        return other is not None and self.rows == other.rows and self.rest == other.rest

    def items(self):
        for name in ROWS:
            yield from self.rows.get(name, ())

    def letter_ids(self):
        return [key[1] for key, _ in self.items() if isinstance(key[1], str)]


class RowTexts:
    """Turns the live store into the text to save. The caller holds a lock: saves come from more than one thread."""

    def __init__(self):
        self._kept = {}        # key -> (shallow copy of the row, its text, may a quick save use it again)
        self._turn = 0
        self.unchecked = False  # the last save used kept texts; a full save checks every row

    def snapshot(self, payload, *, full=True, now=None) -> Snapshot:
        """``full`` writes out every row. A quick save uses the kept text of an old, finished row whose fields are
        all the same objects or equal; a change made inside a nested value of such a row is picked up by the next
        full save, or by a quick one when the row's turn comes."""
        now = time.time() if now is None else now
        rows, rest, kept, reused = {}, {}, {}, False
        self._turn = (self._turn + 1) % CHECK_EVERY
        for name, value in payload.items():
            if name not in ROWS:
                rest[name] = _encode(value).encode()
                continue
            texts, recent = [], len(value) - RECENT
            for index, row in enumerate(value):
                identity = row.get('letter_id')
                key = (name, identity) if isinstance(identity, str) else (name, index)
                if key in kept:
                    key = (name, index)
                old = self._kept.get(key)
                if (not full and old is not None and old[2] and index < recent and index % CHECK_EVERY != self._turn
                        and old[0] == row):
                    kept[key], reused = old, True
                else:
                    text = _encode(row).encode()
                    if old is not None and old[1] == text:
                        text = old[1]     # one copy in memory, and an unchanged row is recognised at a glance
                    kept[key] = (row.copy(), text, _settled(row, now))
                texts.append((key, kept[key][1]))
            rows[name] = texts
        self._kept, self.unchecked = kept, reused
        return Snapshot(rows, rest, not reused)


def _settled(row, now):
    created = row.get('created_at')
    return (type(created) in (int, float) and created < now - SETTLED_SECONDS and not row.get('consumer_error_code')
            and not any(isinstance(value, str) and value in _ACTIVE for value in row.values()))


async def save(server):
    """Save without holding up the event loop; returns once a file with this change is in place."""
    result = getattr(server, '_persist_store_state_async', server._persist_store_state)()
    if inspect.isawaitable(result):
        await result


async def or_later(save, *args):
    """``await or_later(save, server)``: a save for something that has already happened outside this program - an order
    was placed, a finished result was fetched, a file went out. A disk that refuses right now must not turn it into a
    failure: the change stays in memory and the upkeep loop saves it as soon as there is room. Before an order is placed
    call the save itself, which raises. Returns whether it is saved already."""
    try:
        result = save(*args)
        if inspect.isawaitable(result):
            await result
        return True
    except (OSError, RuntimeError) as exc:
        log.warning('STORE_SAVED_LATER %s', type(exc).__name__)
        return False


class Follower:
    """The saved rows a consumer has not handled yet: every row the first time (or after ``token`` changed, or
    every FULL_PASS_SECONDS), afterwards those whose text changed since the consumer last succeeded."""

    def __init__(self, clock=time.monotonic):
        self._seen, self._token, self._full_at, self._clock = {}, None, 0.0, clock

    def changed(self, snapshot, token):
        now = self._clock()
        if token != self._token or now >= self._full_at:
            self._seen, self._token, self._full_at = {}, token, now + FULL_PASS_SECONDS
        seen = self._seen
        return [json.loads(text) for key, text in snapshot.items() if seen.get(key) != text]

    def done(self, snapshot):
        self._seen = dict(snapshot.items())


def signature(path):
    """Which version of the file this is; None when there is none."""
    try:
        found = os.stat(path)
    except OSError:
        return None
    return found.st_mtime_ns, found.st_size, found.st_ino


_saved = {}     # path -> (signature, saved state) of the files as this process last wrote them


def _name(path):
    return os.path.normcase(os.path.abspath(path))


def publish(path, snapshot):
    _saved[_name(path)] = signature(path), snapshot


def saved(path):
    """The saved state this file holds, or None when this process did not write the file as it is now."""
    version, snapshot = _saved.get(_name(path), (None, None))
    return snapshot if version is not None and signature(path) == version else None
