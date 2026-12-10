"""The audit trail: who looked at or changed student records.

Each event is kept in the database (Admin, Audit events) and written to the
"attendance.audit" logger, so a campus log system can collect it too.
Student network addresses are never recorded.
"""

from __future__ import annotations

import logging

from .models import AuditEvent

log = logging.getLogger("attendance.audit")


def record(action: str, user=None, section=None, **detail) -> AuditEvent:
    actor_name = getattr(user, "username", "") if user is not None and user.is_authenticated else ""
    event = AuditEvent.objects.create(
        actor=user if actor_name else None,
        actor_name=actor_name,
        action=action,
        section=section,
        section_label=str(section) if section is not None else "",
        detail={k: str(v) for k, v in detail.items()},
    )
    log.info(
        "%s by %s%s",
        action,
        actor_name or "-",
        f" in {section}" if section is not None else "",
        extra={"audit": {"action": action, "actor": actor_name, "section": str(section or ""), **detail}},
    )
    return event
