from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.tickets.models import Category, Ticket


class TicketViewTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Phần mềm")
        self.customer = User.objects.create_user(
            username="customer",
            password="test-password",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            username="other",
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
        self.own_ticket = Ticket.objects.create(
            title="Máy in lỗi",
            description="Không in được tài liệu",
            category=self.category,
            created_by=self.customer,
        )
        self.other_ticket = Ticket.objects.create(
            title="Ứng dụng bị treo",
            description="Ứng dụng không phản hồi",
            category=self.category,
            created_by=self.other_customer,
            assignee=self.agent,
        )

    def test_ticket_pages_require_login(self):
        response = self.client.get(reverse("tickets:list"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('tickets:list')}",
        )

    def test_customer_only_sees_own_ticket(self):
        self.client.force_login(self.customer)

        response = self.client.get(reverse("tickets:list"))

        self.assertContains(response, self.own_ticket.title)
        self.assertNotContains(response, self.other_ticket.title)

    def test_customer_cannot_open_another_customers_ticket(self):
        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("tickets:detail", args=[self.other_ticket.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_agent_only_sees_tickets_assigned_to_them(self):
        self.client.force_login(self.agent)

        response = self.client.get(reverse("tickets:list"))

        self.assertContains(response, self.other_ticket.title)
        self.assertNotContains(response, self.own_ticket.title)

    def test_manager_can_see_all_tickets(self):
        self.client.force_login(self.manager)

        response = self.client.get(reverse("tickets:list"))

        self.assertContains(response, self.own_ticket.title)
        self.assertContains(response, self.other_ticket.title)

    def test_htmx_search_returns_only_the_ticket_results_fragment(self):
        self.client.force_login(self.manager)

        response = self.client.get(
            reverse("tickets:list"),
            {"q": "Máy in"},
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/_ticket_results.html")
        self.assertContains(response, self.own_ticket.title)
        self.assertNotContains(response, self.other_ticket.title)
        self.assertContains(response, 'hx-swap-oob="outerHTML"')
        self.assertNotContains(response, "<html")

    def test_manager_can_change_status_inline_with_htmx(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("tickets:status-update", args=[self.own_ticket.pk]),
            {
                "new_status": Ticket.Status.RESOLVED,
                "q": "Máy in",
                "status": "",
                "priority": "",
            },
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/_ticket_results.html")
        self.assertContains(response, "Máy in lỗi")
        self.assertNotContains(response, "Ứng dụng bị treo")
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, Ticket.Status.RESOLVED)

    def test_manager_can_change_status_without_htmx(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("tickets:status-update", args=[self.own_ticket.pk]),
            {"new_status": Ticket.Status.RESOLVED},
        )

        self.assertRedirects(response, reverse("tickets:list"))
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, Ticket.Status.RESOLVED)

    def test_inline_status_change_rejects_invalid_status(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("tickets:status-update", args=[self.own_ticket.pk]),
            {"new_status": "not-a-status"},
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 400)
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, Ticket.Status.NEW)

    def test_only_manager_can_change_status_inline(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("tickets:status-update", args=[self.own_ticket.pk]),
            {"new_status": Ticket.Status.RESOLVED},
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 403)
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, Ticket.Status.NEW)

    def test_ticket_list_has_progressive_htmx_and_csrf_configuration(self):
        self.client.force_login(self.customer)

        response = self.client.get(reverse("tickets:list"))

        self.assertContains(response, "htmx.org@2.0.3")
        self.assertContains(response, "hx-headers=")
        self.assertContains(response, 'hx-trigger="input changed delay:300ms"')
        self.assertContains(response, 'hx-trigger="change"')
        self.assertContains(response, 'id="ticket-results"')

    def test_customer_can_create_ticket_owned_by_themselves(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("tickets:create"),
            {
                "title": "Không truy cập được email",
                "description": "Lỗi đăng nhập",
                "category": self.category.pk,
                "priority": Ticket.Priority.HIGH,
            },
        )

        self.assertRedirects(response, reverse("tickets:list"))
        ticket = Ticket.objects.get(title="Không truy cập được email")
        self.assertEqual(ticket.created_by, self.customer)
        self.assertEqual(ticket.status, Ticket.Status.NEW)

    def test_password_is_stored_as_a_hash(self):
        self.assertNotEqual(self.customer.password, "test-password")
        self.assertTrue(self.customer.check_password("test-password"))

    def test_ticket_list_is_limited_to_twenty_items_per_page(self):
        Ticket.objects.bulk_create(
            [
                Ticket(
                    title=f"Ticket {number}",
                    description="Mô tả",
                    category=self.category,
                    created_by=self.customer,
                )
                for number in range(21)
            ]
        )
        self.client.force_login(self.customer)

        response = self.client.get(reverse("tickets:list"))

        self.assertEqual(response.context["paginator"].per_page, 20)
        self.assertEqual(len(response.context["tickets"]), 20)

    def test_manager_can_update_status_and_assign_agent(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("tickets:update", args=[self.own_ticket.pk]),
            {
                "title": self.own_ticket.title,
                "description": self.own_ticket.description,
                "category": self.category.pk,
                "priority": self.own_ticket.priority,
                "status": Ticket.Status.IN_PROGRESS,
                "assignee": self.agent.pk,
            },
        )

        self.assertRedirects(response, reverse("tickets:list"))
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, Ticket.Status.IN_PROGRESS)
        self.assertEqual(self.own_ticket.assignee, self.agent)

    def test_manager_cannot_assign_a_ticket_that_was_closed(self):
        self.own_ticket.status = Ticket.Status.CLOSED
        self.own_ticket.save(update_fields=["status"])
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("tickets:update", args=[self.own_ticket.pk]),
            {
                "title": self.own_ticket.title,
                "description": self.own_ticket.description,
                "category": self.category.pk,
                "priority": self.own_ticket.priority,
                "status": Ticket.Status.IN_PROGRESS,
                "assignee": self.agent.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, Ticket.Status.CLOSED)
        self.assertIsNone(self.own_ticket.assignee)

    def test_non_customer_cannot_create_ticket(self):
        self.client.force_login(self.agent)

        response = self.client.get(reverse("tickets:create"))

        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_delete_another_customers_ticket(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("tickets:delete", args=[self.other_ticket.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Ticket.objects.filter(pk=self.other_ticket.pk).exists())

    def test_customer_can_delete_own_new_ticket(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("tickets:delete", args=[self.own_ticket.pk])
        )

        self.assertRedirects(response, reverse("tickets:list"))
        self.assertFalse(Ticket.objects.filter(pk=self.own_ticket.pk).exists())

    def test_customer_cannot_delete_ticket_after_work_starts(self):
        self.own_ticket.status = Ticket.Status.IN_PROGRESS
        self.own_ticket.save()
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("tickets:delete", args=[self.own_ticket.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Ticket.objects.filter(pk=self.own_ticket.pk).exists())

    def test_customer_cannot_edit_ticket_after_work_starts(self):
        self.own_ticket.status = Ticket.Status.IN_PROGRESS
        self.own_ticket.save()
        self.client.force_login(self.customer)

        response = self.client.get(reverse("tickets:update", args=[self.own_ticket.pk]))

        self.assertEqual(response.status_code, 404)
