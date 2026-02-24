"""
Hospital Notices Router — read-only notification endpoints for hospitals.

Exposes aggregated alerts created by the State Admin layer so that hospital
dashboards can display them without coupling to the State Admin service.

Endpoints
---------
GET  /api/hospital-notices
     Return notifications visible to the requesting hospital, filtered
     by scope (STATE / DISTRICT / HOSPITAL) and optional query params.
PATCH /api/hospital-notices/{notification_id}/read
     Mark a specific notification as read.

Constraints
-----------
- Read-oriented: hospitals cannot create or delete notifications.
- No CareFlow imports.
- No patient-level data.
- No ML, predictions, or simulation state.
- Fully synchronous.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import AsyncGenerator, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.storage.notification_store import NotificationStore, Notification, get_broadcaster
from app.services.notification_service import NotificationService


# ======================================================================
# Module-level singletons
#
# Imported by state_admin.py so both routers share the same store.
# Use get_notification_store() / get_notification_service() for access.
# ======================================================================

_notification_store:   NotificationStore   = NotificationStore()
_notification_service: NotificationService = NotificationService(_notification_store)


def get_notification_store() -> NotificationStore:
    """Return the module-level NotificationStore singleton."""
    return _notification_store


def get_notification_service() -> NotificationService:
    """Return the module-level NotificationService singleton."""
    return _notification_service


# ======================================================================
# Router
# ======================================================================

router = APIRouter(
    prefix="/api/hospital-notices",
    tags=["Hospital Notices"],
)


# ======================================================================
# Response schemas
# ======================================================================

class NotificationItem(BaseModel):
    """A single notification as seen by the hospital dashboard."""

    id:              str
    scope_type:      str
    scope_id:        Optional[str]
    title:           str
    message:         str
    severity:        str
    category:        str
    actionRequired:  bool
    createdAt:       str    # ISO-8601 datetime string
    read:            bool


class HospitalNoticesResponse(BaseModel):
    """Paginated list of notifications for a hospital."""

    notifications: list[NotificationItem]
    total:         int
    unread:        int
    timestamp:     str


class MarkReadResponse(BaseModel):
    """Confirmation that a notification was marked as read."""

    id:      str
    read:    bool
    message: str


# ======================================================================
# Helpers
# ======================================================================

def _to_item(n: Notification) -> NotificationItem:
    """Convert a Notification dataclass to a NotificationItem response."""
    return NotificationItem(
        id             = n.id,
        scope_type     = n.scope_type,
        scope_id       = n.scope_id,
        title          = n.title,
        message        = n.message,
        severity       = n.severity,
        category       = n.category,
        actionRequired = n.action_required,
        createdAt      = n.created_at.isoformat(),
        read           = n.read,
    )


def _utc_now_iso() -> str:
    from datetime import timezone
    return datetime.now(tz=timezone.utc).isoformat()


# ======================================================================
# Route handlers
# ======================================================================

@router.get(
    "",
    response_model=HospitalNoticesResponse,
    summary="Fetch notifications visible to this hospital",
)
def get_hospital_notices(
    hospital_id: Optional[str] = Query(
        default=None,
        description="The requesting hospital's ID; used to include HOSPITAL-scoped alerts.",
    ),
    district_id: Optional[str] = Query(
        default=None,
        description="The requesting hospital's district; used to include DISTRICT-scoped alerts.",
    ),
    severity: Optional[str] = Query(
        default=None,
        description="Filter to a specific severity: INFO | WARNING | CRITICAL.",
    ),
    unread_only: bool = Query(
        default=False,
        description="If true, return only unread notifications.",
    ),
) -> HospitalNoticesResponse:
    """
    Return all notifications visible to the requesting hospital.

    Visibility is determined by the three-tier scope model:
    - **STATE** notifications are visible to all hospitals.
    - **DISTRICT** notifications are visible to hospitals within the
      matching district (pass `district_id` to include these).
    - **HOSPITAL** notifications are visible to the specific hospital
      (pass `hospital_id` to include these).

    When neither `hospital_id` nor `district_id` is provided, all
    notifications are returned (useful for development and testing).

    Returns an empty list when no matching notifications exist.
    """
    results = _notification_service.fetch_for_hospital(
        hospital_id = hospital_id,
        district_id = district_id,
        unread_only = unread_only,
        severity    = severity,
    )
    items = [_to_item(n) for n in results]

    return HospitalNoticesResponse(
        notifications = items,
        total         = len(items),
        unread        = sum(1 for item in items if not item.read),
        timestamp     = _utc_now_iso(),
    )


@router.patch(
    "/{notification_id}/read",
    response_model=MarkReadResponse,
    summary="Mark a notification as read",
)
def mark_notification_read(notification_id: str) -> MarkReadResponse:
    """
    Mark the notification with the given id as read.

    This is the only write operation available to hospitals — they can
    acknowledge an alert but cannot create or delete notifications.

    Raises 404 if no notification with this id exists.
    """
    updated = _notification_service.mark_read(notification_id)
    if not updated:
        raise HTTPException(
            status_code=404,
            detail=f"Notification '{notification_id}' not found.",
        )
    return MarkReadResponse(
        id      = notification_id,
        read    = True,
        message = "Notification marked as read.",
    )


# ======================================================================
# SSE stream — real-time push to hospital frontends
# ======================================================================

@router.get(
    "/stream",
    summary="Subscribe to real-time notice events for a district (SSE)",
    response_class=StreamingResponse,
)
async def stream_notices(
    district_id: str = Query(
        ...,
        description="The hospital's district — only events scoped to this district are sent.",
    ),
) -> StreamingResponse:
    """
    Server-Sent Events endpoint.

    The hospital frontend opens a permanent `EventSource` connection here.
    Whenever a DISTRICT-scoped notification is created for `district_id`
    (or a STATE-scoped notification is created), the event is pushed
    immediately — no polling, no delay.

    Each SSE event is a JSON-serialised notification object, identical to
    the shape returned by GET /api/hospital-notices.

    A keep-alive comment (`: ping`) is emitted every 25 seconds so that
    proxies and load-balancers don't close idle connections.
    """
    broadcaster = get_broadcaster()
    # Register the running event loop so push() can use call_soon_threadsafe
    broadcaster.register_loop(asyncio.get_event_loop())
    q: asyncio.Queue[Notification] = broadcaster.subscribe(district_id)

    async def _generate() -> AsyncGenerator[str, None]:
        try:
            while True:
                try:
                    notif: Notification = await asyncio.wait_for(q.get(), timeout=25.0)
                    payload = json.dumps(notif.to_dict())
                    yield f"data: {payload}\n\n"
                except asyncio.TimeoutError:
                    # Keep-alive ping — prevents proxy / browser from closing the connection
                    yield ": ping\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            broadcaster.unsubscribe(district_id, q)

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection":    "keep-alive",
            "X-Accel-Buffering": "no",  # disable nginx buffering if behind a proxy
        },
    )

