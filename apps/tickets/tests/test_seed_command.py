from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.accounts.models import User
from apps.tickets.models import Category, Ticket


class SeedTicketsCommandTests(TestCase):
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

    def test_seed_command_creates_requested_number_in_batches(self):
        output = StringIO()

        call_command("seed_tickets", count=25, seed=3, stdout=output)

        self.assertEqual(Ticket.objects.count(), 25)
        self.assertIn("Đã tạo 25 ticket mẫu", output.getvalue())

    def test_seed_command_default_creates_ten_thousand_tickets(self):
        call_command("seed_tickets", stdout=StringIO())

        self.assertEqual(Ticket.objects.count(), 10_000)

    def test_seed_command_rejects_negative_count(self):
        with self.assertRaises(CommandError):
            call_command("seed_tickets", count=-1)
