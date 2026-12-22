import pytest

from apps.accounts.models import User
from apps.tickets.api.services import (
    TicketConflict,
    assign_ticket,
    close_ticket,
    get_visible_tickets,
    update_ticket_from_api,
)
from apps.tickets.models import Ticket
from apps.tickets.services import update_ticket

from .factories import AgentFactory, ManagerFactory, TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_visible_ticket_queryset_scopes_each_user_role():
    customer = UserFactory()
    another_customer = UserFactory()
    agent = AgentFactory()
    manager = ManagerFactory()
    own_ticket = TicketFactory(created_by=customer)
    TicketFactory(created_by=another_customer, assignee=agent)

    assert list(get_visible_tickets(customer)) == [own_ticket]
    assert list(get_visible_tickets(agent).values_list("assignee_id", flat=True)) == [
        agent.pk
    ]
    assert get_visible_tickets(manager).count() == 2
    unsupported_role = UserFactory(role="unrecognized")
    assert get_visible_tickets(unsupported_role).count() == 0


def test_assign_ticket_rejects_closed_ticket_and_invalid_agent():
    ticket = TicketFactory(status=Ticket.Status.CLOSED)
    agent = AgentFactory()

    with pytest.raises(TicketConflict) as closed_error:
        assign_ticket(ticket.pk, agent)
    assert closed_error.value.status_code == 409

    open_ticket = TicketFactory()
    customer = UserFactory(role=User.Role.CUSTOMER)
    with pytest.raises(TicketConflict) as role_error:
        assign_ticket(open_ticket.pk, customer)
    assert role_error.value.get_codes() == "invalid_assignee"


def test_close_ticket_closes_once_and_reports_repeated_close_as_conflict():
    ticket = TicketFactory()

    closed_ticket = close_ticket(ticket.pk)
    assert closed_ticket.status == Ticket.Status.CLOSED

    with pytest.raises(TicketConflict):
        close_ticket(ticket.pk)


def test_assign_ticket_service_sets_agent_and_moves_ticket_to_in_progress():
    ticket = TicketFactory()
    agent = AgentFactory()

    updated_ticket = update_ticket(ticket.pk, {"assignee": agent})

    assert updated_ticket.assignee == agent
    assert updated_ticket.status == Ticket.Status.IN_PROGRESS


def test_update_ticket_api_translates_closed_ticket_error():
    ticket = TicketFactory(status=Ticket.Status.CLOSED)

    with pytest.raises(TicketConflict) as error:
        update_ticket_from_api(ticket.pk, {"assignee": AgentFactory()})

    assert error.value.status_code == 409
    assert error.value.default_code == "ticket_closed"
