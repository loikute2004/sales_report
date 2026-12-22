import pytest

from apps.accounts.models import User
from apps.tickets.models import Ticket

from .factories import AgentFactory, CategoryFactory, ManagerFactory, TicketFactory

pytestmark = pytest.mark.django_db


def test_ticket_factory_builds_related_customer_and_category():
    ticket = TicketFactory()

    assert ticket.pk is not None
    assert ticket.created_by.role == User.Role.CUSTOMER
    assert ticket.category.pk is not None
    assert ticket.status == Ticket.Status.NEW


def test_role_factories_assign_expected_roles():
    agent = AgentFactory()
    manager = ManagerFactory()
    category = CategoryFactory()

    assert agent.role == User.Role.AGENT
    assert manager.role == User.Role.MANAGER
    assert category.name.startswith("Category ")
