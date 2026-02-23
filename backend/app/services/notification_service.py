"""
Notification Service — business logic for creating and fetching State Admin
alerts destined for hospital consumption.

Responsibilities
----------------
- Validate and create new Notification objects from raw input.
- Fetch notifications for a given hospital, applying the three-tier
  scope model (STATE → DISTRICT → HOSPITAL).
- Delegate all persistence to the injected NotificationStore.

Scope model
-----------
A hospital with (hospital_id, district_id) can see:
  1. All STATE-scoped notifications  (scope_type == "STATE").
  2. DISTRICT-scoped notifications where scope_id == district_id.
  3. HOSPITAL-scoped notifications where scope_id == hospital_id.

Design constraints
------------------
- No CareFlow imports.
- No ML or simulation imports.
- Fully synchronous and deterministic.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.storage.notification_store import (
    Notification,
    NotificationStore,
    SCOPE_TYPES,
    SEVERITIES,
    make_id,
)


class NotificationService:
    """
    Creates, fetches, and marks notifications on behalf of the State Admin
    and hospital-notice layers.

    Parameters
    ----------
    store : NotificationStore
        The in-memory store this service reads from and writes to.
        Injected so the service can be tested with any store instance.
    """

    def __init__(self, store: NotificationStore) -> None:
        self._store = store

    # ------------------------------------------------------------------ #
    # Create                                                               #
    # ------------------------------------------------------------------ #

    def create(
        self,
        *,
        scope_type:      str,
        scope_id:        Optional[str],
        title:           str,
        message:         str,
        severity:        str,
        category:        str  = "general",
        action_required: bool = False,
    ) -> Notification:
        """
        Validate inputs, create a Notification, persist it, and return it.

        Parameters
        ----------
        scope_type
            Must be one of "STATE", "DISTRICT", "HOSPITAL".
        scope_id
            Required when scope_type is "DISTRICT" or "HOSPITAL"; should
            be None for STATE-scoped notifications.
        title
            Short headline; must be non-empty.
        message
            Full body text; must be non-empty.
        severity
            Must be one of "INFO", "WARNING", "CRITICAL".
        category
            Free-form tag ("outbreak", "capacity", "general", etc.).
        action_required
            Whether the receiving hospital is expected to act.

        Returns
        -------
        Notification
            The newly created, persisted notification.

        Raises
        ------
        ValueError
            If scope_type or severity is not a recognised value, or if
            required fields are empty.
        """
        if scope_type not in SCOPE_TYPES:
            raise ValueError(
                f"Invalid scope_type '{scope_type}'. "
                f"Must be one of: {sorted(SCOPE_TYPES)}."
            )
        if severity not in SEVERITIES:
            raise ValueError(
                f"Invalid severity '{severity}'. "
                f"Must be one of: {sorted(SEVERITIES)}."
            )
        if not title.strip():
            raise ValueError("'title' must not be empty.")
        if not message.strip():
            raise ValueError("'message' must not be empty.")

        notification = Notification(
            id              = make_id(),
            scope_type      = scope_type,
            scope_id        = scope_id,
            title           = title.strip(),
            message         = message.strip(),
            severity        = severity,
            category        = category,
            action_required = action_required,
            created_at      = datetime.now(tz=timezone.utc),
            read            = False,
        )
        self._store.write(notification)
        return notification

    # ------------------------------------------------------------------ #
    # Fetch — State Admin view                                             #
    # ------------------------------------------------------------------ #

    def fetch_all(
        self,
        *,
        severity:    Optional[str] = None,
        district_id: Optional[str] = None,
        unread_only: bool          = False,
    ) -> list[Notification]:
        """
        Return all notifications, optionally filtered for the State Admin
        dashboard.

        Parameters
        ----------
        severity
            If supplied, only notifications matching this severity are
            returned.
        district_id
            If supplied, only STATE-scoped and DISTRICT-scoped
            notifications matching this district_id are returned.
        unread_only
            If True, exclude already-read notifications.

        Returns
        -------
        list[Notification]
            Filtered notifications in insertion order.
        """
        results = self._store.get_all()

        if severity is not None:
            results = [n for n in results if n.severity == severity]

        if district_id is not None:
            results = [
                n for n in results
                if n.scope_type == "STATE"
                or (n.scope_type == "DISTRICT" and n.scope_id == district_id)
            ]

        if unread_only:
            results = [n for n in results if not n.read]

        return results

    # ------------------------------------------------------------------ #
    # Fetch — Hospital view                                                #
    # ------------------------------------------------------------------ #

    def fetch_for_hospital(
        self,
        *,
        hospital_id: Optional[str] = None,
        district_id: Optional[str] = None,
        unread_only: bool          = False,
        severity:    Optional[str] = None,
    ) -> list[Notification]:
        """
        Return notifications visible to a specific hospital.

        Applies the three-tier scope model:
        - STATE notifications are visible to everyone.
        - DISTRICT notifications are visible to hospitals in the district.
        - HOSPITAL notifications are visible to the specific hospital.

        When neither hospital_id nor district_id is supplied all
        notifications are returned (fallback for unauthenticated calls).

        Parameters
        ----------
        hospital_id
            The requesting hospital's identifier.
        district_id
            The requesting hospital's district identifier.
        unread_only
            If True, exclude already-read notifications.
        severity
            If supplied, filter to this severity level.

        Returns
        -------
        list[Notification]
            Notifications visible to this hospital, in insertion order.
        """
        all_notifs = self._store.get_all()
        results: list[Notification] = []

        for n in all_notifs:
            visible = False
            if n.scope_type == "STATE":
                visible = True
            elif n.scope_type == "DISTRICT" and district_id is not None:
                visible = n.scope_id == district_id
            elif n.scope_type == "HOSPITAL" and hospital_id is not None:
                visible = n.scope_id == hospital_id
            elif hospital_id is None and district_id is None:
                # No filter context supplied — include everything
                visible = True

            if visible:
                results.append(n)

        if severity is not None:
            results = [n for n in results if n.severity == severity]

        if unread_only:
            results = [n for n in results if not n.read]

        return results

    # ------------------------------------------------------------------ #
    # Mark read                                                            #
    # ------------------------------------------------------------------ #

    def mark_read(self, notification_id: str) -> bool:
        """
        Mark a notification as read.

        Returns True if found and updated, False if the id is unknown.
        """
        return self._store.mark_read(notification_id)

