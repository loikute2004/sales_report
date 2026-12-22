from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.tickets.models import Category, Ticket


class TicketDashboardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name="Phần cứng")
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
        self.manager = User.objects.create_user(
            username="manager",
            password="test-password",
            role=User.Role.MANAGER,
        )

    def test_manager_dashboard_aggregates_status_and_agent_workload(self):
        Ticket.objects.create(
            title="Chưa xử lý",
            description="Mô tả",
            category=self.category,
            created_by=self.customer,
        )
        Ticket.objects.create(
            title="Đang xử lý",
            description="Mô tả",
            status=Ticket.Status.IN_PROGRESS,
            category=self.category,
            created_by=self.customer,
            assignee=self.agent,
        )
        self.client.force_login(self.manager)

        response = self.client.get(reverse("tickets:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["dashboard"]["total"], 2)
        self.assertEqual(response.context["dashboard"]["unassigned"], 1)
        status_totals = {
            row["value"]: row["total"]
            for row in response.context["dashboard"]["statuses"]
        }
        self.assertEqual(status_totals[Ticket.Status.NEW], 1)
        self.assertEqual(status_totals[Ticket.Status.IN_PROGRESS], 1)
        agent_row = response.context["dashboard"]["agents"][0]
        self.assertEqual(agent_row.open_count, 1)
        self.assertEqual(agent_row.total_assigned, 1)

    def test_non_manager_cannot_view_dashboard(self):
        self.client.force_login(self.agent)

        response = self.client.get(reverse("tickets:dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_ticket_list_has_bounded_related_queries(self):
        Ticket.objects.bulk_create(
            [
                Ticket(
                    title=f"Ticket {number}",
                    description="Mô tả",
                    category=self.category,
                    created_by=self.customer,
                    assignee=self.agent if number % 2 else None,
                )
                for number in range(12)
            ]
        )
        self.client.force_login(self.manager)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse("tickets:list"))

        self.assertEqual(response.status_code, 200)
        ticket_queries = [
            query
            for query in captured.captured_queries
            if "tickets_ticket" in query["sql"].lower()
        ]
        self.assertLessEqual(len(ticket_queries), 2)

    def test_admin_ticket_changelist_avoids_related_object_queries(self):
        Ticket.objects.bulk_create(
            [
                Ticket(
                    title=f"Admin ticket {number}",
                    description="Mô tả",
                    category=self.category,
                    created_by=self.customer,
                    assignee=self.agent,
                )
                for number in range(12)
            ]
        )
        self.manager.is_staff = True
        self.manager.is_superuser = True
        self.manager.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.manager)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse("admin:tickets_ticket_changelist"))

        self.assertEqual(response.status_code, 200)
        ticket_queries = [
            query
            for query in captured.captured_queries
            if "tickets_ticket" in query["sql"].lower()
        ]
        self.assertLessEqual(len(ticket_queries), 3)

    def test_dashboard_aggregates_agent_workload_in_one_query(self):
        for number in range(8):
            User.objects.create_user(
                username=f"agent{number}",
                password="test-password",
                role=User.Role.AGENT,
            )
        self.client.force_login(self.manager)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse("tickets:dashboard"))

        self.assertEqual(response.status_code, 200)
        workload_queries = [
            query
            for query in captured.captured_queries
            if (
                "accounts_user" in query["sql"].lower()
                and "tickets_ticket" in query["sql"].lower()
                and "left outer join" in query["sql"].lower()
            )
        ]
        self.assertEqual(len(workload_queries), 1)

    def test_ticket_filters_can_be_combined(self):
        Ticket.objects.create(
            title="Máy tính lỗi",
            description="Không mở được ứng dụng",
            category=self.category,
            created_by=self.customer,
            priority=Ticket.Priority.HIGH,
        )
        Ticket.objects.create(
            title="Máy in lỗi",
            description="Kẹt giấy",
            status=Ticket.Status.IN_PROGRESS,
            category=self.category,
            created_by=self.customer,
            priority=Ticket.Priority.HIGH,
        )
        self.client.force_login(self.manager)

        response = self.client.get(
            reverse("tickets:list"),
            {"q": "ứng dụng", "status": Ticket.Status.NEW, "priority": "3"},
        )

        self.assertContains(response, "Máy tính lỗi")
        self.assertNotContains(response, "Máy in lỗi")

    def test_agent_edit_form_does_not_allow_reassignment(self):
        ticket = Ticket.objects.create(
            title="Máy tính lỗi",
            description="Không mở được ứng dụng",
            category=self.category,
            created_by=self.customer,
            assignee=self.agent,
        )
        self.client.force_login(self.agent)

        response = self.client.get(reverse("tickets:update", args=[ticket.pk]))

        self.assertNotContains(response, 'name="assignee"')
