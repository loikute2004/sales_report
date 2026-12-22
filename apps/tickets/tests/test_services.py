from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.models import User
from apps.tickets.models import Category, Ticket
from apps.tickets.services import TicketClosedError, update_ticket


class TicketServiceTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Phần mềm")
        self.customer = User.objects.create_user(
            username="customer",
            password="test-password",
            role=User.Role.CUSTOMER,
        )
        self.agent = User.objects.create_user(
            username="agent",
            password="test-password",
            role=User.Role.AGENT,
        )
        self.ticket = Ticket.objects.create(
            title="Lỗi đăng nhập",
            description="Không thể đăng nhập",
            category=self.category,
            created_by=self.customer,
        )

    def test_assignment_sets_agent_and_moves_ticket_to_in_progress(self):
        updated = update_ticket(self.ticket.pk, {"assignee": self.agent})

        self.assertEqual(updated.assignee, self.agent)
        self.assertEqual(updated.status, Ticket.Status.IN_PROGRESS)

    def test_explicit_status_is_preserved_when_manager_assigns_ticket(self):
        updated = update_ticket(
            self.ticket.pk,
            {"assignee": self.agent, "status": Ticket.Status.CLOSED},
        )

        self.assertEqual(updated.assignee, self.agent)
        self.assertEqual(updated.status, Ticket.Status.CLOSED)

    def test_closed_ticket_cannot_be_assigned_and_remains_unchanged(self):
        self.ticket.status = Ticket.Status.CLOSED
        self.ticket.save(update_fields=["status"])

        with self.assertRaises(TicketClosedError):
            update_ticket(self.ticket.pk, {"assignee": self.agent})

        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.assignee)
        self.assertEqual(self.ticket.status, Ticket.Status.CLOSED)

    def test_closed_ticket_rejects_repeated_assignment(self):
        self.ticket.assignee = self.agent
        self.ticket.status = Ticket.Status.CLOSED
        self.ticket.save(update_fields=["assignee", "status"])

        with self.assertRaises(TicketClosedError):
            update_ticket(self.ticket.pk, {"assignee": self.agent})

    def test_only_active_agents_can_be_assigned(self):
        with self.assertRaises(ValueError):
            update_ticket(self.ticket.pk, {"assignee": self.customer})

        self.agent.is_active = False
        self.agent.save(update_fields=["is_active"])
        with self.assertRaises(ValueError):
            update_ticket(self.ticket.pk, {"assignee": self.agent})

        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.assignee)

    def test_database_rejects_empty_ticket_title(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Ticket.objects.create(
                    title="",
                    description="Mô tả",
                    category=self.category,
                    created_by=self.customer,
                )
