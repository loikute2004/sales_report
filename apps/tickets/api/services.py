from django.db import transaction
from rest_framework.exceptions import APIException

from apps.accounts.models import User
from apps.tickets.models import Ticket
from apps.tickets.services import TicketChanges, TicketClosedError, update_ticket


class TicketConflict(APIException):
    status_code = 409
    default_detail = "Ticket đã đóng."
    default_code = "ticket_closed"


def get_visible_tickets(user):
    queryset = Ticket.objects.select_related(
        "category",
        "created_by",
        "assignee",
    )
    if user.role == User.Role.CUSTOMER:
        return queryset.filter(created_by=user)
    if user.role == User.Role.AGENT:
        return queryset.filter(assignee=user)
    if user.role == User.Role.MANAGER:
        return queryset
    return queryset.none()


def assign_ticket(ticket_id, assignee):
    try:
        return update_ticket(ticket_id, {"assignee": assignee})
    except TicketClosedError as error:
        raise TicketConflict from error
    except ValueError as error:
        raise TicketConflict(str(error), code="invalid_assignee") from error


@transaction.atomic
def close_ticket(ticket_id):
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketConflict
    ticket.status = Ticket.Status.CLOSED
    ticket.save(update_fields=["status", "updated_at"])
    from apps.tickets.tasks import notify_status_changed

    transaction.on_commit(lambda: notify_status_changed.delay(ticket.pk))
    return ticket


def update_ticket_from_api(ticket_id: int, changes: TicketChanges) -> Ticket:
    try:
        return update_ticket(ticket_id, changes)
    except TicketClosedError as error:
        raise TicketConflict from error
