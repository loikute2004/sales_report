from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, F, Q

from apps.accounts.models import User

from .models import Category, Ticket
from .signals import DASHBOARD_STATS_CACHE_KEY

TicketChanges = dict[str, str | int | Category | User | None]


class TicketClosedError(Exception):
    pass


@transaction.atomic
def update_ticket(ticket_id: int, changes: TicketChanges) -> Ticket:
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    original_status = ticket.status
    allowed_fields = {"title", "description", "category", "priority", "status"}
    update_fields = []

    for field in allowed_fields:
        if field in changes:
            setattr(ticket, field, changes[field])
            update_fields.append(field)

    if "assignee" in changes:
        new_assignee = changes["assignee"]
        if original_status == Ticket.Status.CLOSED:
            raise TicketClosedError("Ticket đã đóng")
        if new_assignee != ticket.assignee:
            if new_assignee is not None and (
                not isinstance(new_assignee, User)
                or new_assignee.role != User.Role.AGENT
                or not new_assignee.is_active
            ):
                raise ValueError("Người xử lý phải là nhân viên hỗ trợ đang hoạt động.")
            ticket.assignee = new_assignee
            if new_assignee is not None and "status" not in changes:
                ticket.status = Ticket.Status.IN_PROGRESS
                update_fields.append("status")
            update_fields.append("assignee")

    if not update_fields:
        return ticket

    ticket.save(update_fields=[*update_fields, "updated_at"])
    if ticket.status != original_status:
        from .tasks import notify_status_changed

        transaction.on_commit(lambda: notify_status_changed.delay(ticket.pk))
    return ticket


def _compute_ticket_dashboard_stats() -> dict[str, Any]:
    totals = Ticket.objects.aggregate(
        total=Count("pk"),
        unassigned=Count("pk", filter=Q(assignee__isnull=True)),
    )
    grouped_statuses = {
        row["status"]: row["total"]
        for row in Ticket.objects.values("status").annotate(total=Count("pk"))
    }
    statuses = []
    for value, label in Ticket.Status.choices:
        total = grouped_statuses.get(value, 0)
        statuses.append(
            {
                "value": value,
                "label": label,
                "total": total,
                "percent": round(total * 100 / totals["total"])
                if totals["total"]
                else 0,
            }
        )
    agents = list(
        User.objects.filter(role=User.Role.AGENT, is_active=True)
        .annotate(
            total_assigned=Count("assigned_tickets"),
            open_count=Count(
                "assigned_tickets",
                filter=Q(
                    assigned_tickets__status__in=[
                        Ticket.Status.NEW,
                        Ticket.Status.IN_PROGRESS,
                    ]
                ),
            ),
        )
        .order_by(F("open_count").desc(), "username")
    )
    return {
        **totals,
        "statuses": statuses,
        "agents": agents,
    }


def get_ticket_dashboard_stats() -> dict[str, Any]:
    cached_stats: dict[str, Any] | None = cache.get(DASHBOARD_STATS_CACHE_KEY)
    if cached_stats is not None:
        return cached_stats

    dashboard_stats = _compute_ticket_dashboard_stats()
    cache.set(DASHBOARD_STATS_CACHE_KEY, dashboard_stats, timeout=300)
    return dashboard_stats
