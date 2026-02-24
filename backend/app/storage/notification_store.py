"""
Notification Store — persistence layer for State Admin → Hospital alerts.

Responsibilities
----------------
- Define the Notification dataclass (mutable so read-state can be toggled).
- Provide NotificationStore, an in-memory upsert store keyed by notification id.

Design constraints
------------------
- No CareFlow imports.
- No ML or simulation imports.
- Fully synchronous and deterministic.
- Thread-safe reads are acceptable because the backend is single-threaded
  in development; this is not a concern for the current architecture.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ======================================================================
# Allowed value sets (validated by the service layer, documented here)
# ======================================================================

SCOPE_TYPES  = frozenset({"STATE", "DISTRICT", "HOSPITAL"})
SEVERITIES   = frozenset({"INFO", "WARNING", "CRITICAL"})


# ======================================================================
# Domain value type
# ======================================================================

@dataclass
class Notification:
    """
    A single alert dispatched from the State Admin layer.

    Mutable (not frozen) so that the read flag can be toggled in-place by
    NotificationStore.mark_read() without replacing the object.

    Fields
    ------
    id
        Unique string identifier (UUID4 by default).
    scope_type
        "STATE"    — visible to all hospitals.
        "DISTRICT" — visible to hospitals in scope_id district.
        "HOSPITAL" — visible to the specific hospital in scope_id.
    scope_id
        district_id or hospital_id depending on scope_type.  None for
        STATE-scoped notifications.
    title
        Short human-readable headline.
    message
        Full alert body text.
    severity
        "INFO" | "WARNING" | "CRITICAL".
    category
        Free-form tag (e.g. "outbreak", "capacity", "general").
    action_required
        Whether the receiving hospital is expected to act on this alert.
    created_at
        Wall-clock UTC datetime when this notification was created.
    read
        False until a hospital marks this notification as read.
    """

    id:              str
    scope_type:      str
    scope_id:        Optional[str]
    title:           str
    message:         str
    severity:        str
    category:        str
    action_required: bool
    created_at:      datetime
    read:            bool = False

    def to_dict(self) -> dict:
        """Return a JSON-serialisable plain dict."""
        return {
            "id":             self.id,
            "scope_type":     self.scope_type,
            "scope_id":       self.scope_id,
            "title":          self.title,
            "message":        self.message,
            "severity":       self.severity,
            "category":       self.category,
            "actionRequired": self.action_required,
            "createdAt":      self.created_at.isoformat(),
            "read":           self.read,
        }


def make_id() -> str:
    """Generate a new unique notification id (UUID4 string)."""
    return str(uuid.uuid4())


# ======================================================================
# In-memory notification store
# ======================================================================

class NotificationStore:
    """
    In-memory store for Notification objects, keyed by notification id.

    write() upserts — inserting a notification with an existing id replaces
    it.  All query methods return new lists; callers cannot mutate internal
    state through returned references (except via mark_read).
    """

    def __init__(self) -> None:
        # Ordered dict preserves insertion order (Python 3.7+)
        self._store: dict[str, Notification] = {}

    # ----------------------------------------------------------------
    # Writes
    # ----------------------------------------------------------------

    def write(self, notification: Notification) -> None:
        """
        Insert or replace a notification by id.

        Upsert semantics: if a notification with the same id already
        exists it is fully replaced.  Callers creating new notifications
        should use make_id() to guarantee uniqueness.

        Also pushes the notification to any connected SSE subscribers.
        """
        self._store[notification.id] = notification
        _broadcaster.push(notification)

    def mark_read(self, notification_id: str) -> bool:
        """
        Set the read flag to True for the given notification id.

        Returns True if the notification was found and updated, False if
        the id does not exist in the store (no-op in that case).
        """
        notif = self._store.get(notification_id)
        if notif is None:
            return False
        notif.read = True
        return True

    def clear(self) -> None:
        """Remove all notifications. Useful for test tear-down."""
        self._store.clear()

    # ----------------------------------------------------------------
    # Reads
    # ----------------------------------------------------------------

    def get(self, notification_id: str) -> Optional[Notification]:
        """Return the notification with this id, or None."""
        return self._store.get(notification_id)

    def get_all(self) -> list[Notification]:
        """Return all notifications in insertion order."""
        return list(self._store.values())

    def unread_count(self) -> int:
        """Return the number of notifications that have not been read."""
        return sum(1 for n in self._store.values() if not n.read)

    def query(
        self,
        *,
        scope_type:   Optional[str] = None,
        scope_id:     Optional[str] = None,
        severity:     Optional[str] = None,
        unread_only:  bool = False,
    ) -> list[Notification]:
        """
        Multi-field filter returning a new list.

        All supplied arguments are ANDed together.  Omit a parameter (or
        pass None) to skip that criterion.

        unread_only=True excludes notifications that have been read.
        """
        results: list[Notification] = list(self._store.values())
        if scope_type is not None:
            results = [n for n in results if n.scope_type == scope_type]
        if scope_id is not None:
            results = [n for n in results if n.scope_id == scope_id]
        if severity is not None:
            results = [n for n in results if n.severity == severity]
        if unread_only:
            results = [n for n in results if not n.read]
        return results

    # ----------------------------------------------------------------
    # Introspection
    # ----------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._store)

    def __repr__(self) -> str:
        return f"NotificationStore(count={len(self._store)})"


# ======================================================================
# Real-time broadcaster
# Allows SSE endpoints to receive notifications the instant they are
# written to the store — no polling needed.
# ======================================================================

class NotificationBroadcaster:
    """
    Thread-safe SSE push broadcaster.

    Maintains a dict of subscriber asyncio.Queue objects keyed by
    district_id (lower-case).  A special key "*" matches all districts.

    push() is safe to call from both sync code (FastAPI sync route
    handlers / background threads) and async coroutines.
    """

    def __init__(self) -> None:
        self._lock: threading.Lock = threading.Lock()
        # district_id (lower) → list of subscriber queues
        self._subs: dict[str, list[asyncio.Queue]] = {}
        # event loop — captured when the first SSE client subscribes
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    # ----------------------------------------------------------------
    # Loop registration — called from the async SSE endpoint
    # ----------------------------------------------------------------

    def register_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Store the running event loop so push() can use call_soon_threadsafe."""
        if self._loop is None:
            self._loop = loop

    # ----------------------------------------------------------------
    # Subscription management
    # ----------------------------------------------------------------

    def subscribe(self, district_id: str) -> "asyncio.Queue[Notification]":
        """
        Register a new subscriber for district_id.

        Pass "*" to receive all notifications regardless of scope.
        Returns the asyncio.Queue that will receive Notification objects.
        """
        q: asyncio.Queue = asyncio.Queue()
        key = district_id.lower()
        with self._lock:
            self._subs.setdefault(key, []).append(q)
        return q

    def unsubscribe(self, district_id: str, q: "asyncio.Queue[Notification]") -> None:
        """Remove a subscriber queue (called when SSE client disconnects)."""
        key = district_id.lower()
        with self._lock:
            lst = self._subs.get(key, [])
            if q in lst:
                lst.remove(q)

    # ----------------------------------------------------------------
    # Push
    # ----------------------------------------------------------------

    def push(self, notification: "Notification") -> None:
        """
        Deliver a notification to all matching subscriber queues.

        - DISTRICT-scoped → push to queues for that district_id + wildcard "*".
        - STATE-scoped     → push to all queues.
        - HOSPITAL-scoped  → push to wildcard "*" only (hospitals listen via "*").

        Safe to call from sync or async context.
        """
        if not self._loop:
            return  # no SSE clients connected yet

        with self._lock:
            targets: list[asyncio.Queue] = []
            scope = notification.scope_type
            sid   = (notification.scope_id or "").lower()

            if scope == "STATE":
                for lst in self._subs.values():
                    targets.extend(lst)
            elif scope == "DISTRICT" and sid:
                targets.extend(self._subs.get(sid, []))
                targets.extend(self._subs.get("*", []))
            else:
                targets.extend(self._subs.get("*", []))

        for q in targets:
            try:
                self._loop.call_soon_threadsafe(q.put_nowait, notification)
            except Exception:  # noqa: BLE001
                pass


# Module-level singleton — imported by hospital_notices.py and state_admin.py.
_broadcaster: NotificationBroadcaster = NotificationBroadcaster()


def get_broadcaster() -> NotificationBroadcaster:
    """Return the module-level NotificationBroadcaster singleton."""
    return _broadcaster
