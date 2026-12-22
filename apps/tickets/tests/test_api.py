from tempfile import TemporaryDirectory

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.tickets.models import Attachment, Category, Comment, Ticket


class TicketApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user(
            username="customer",
            password="Customer-Strong-123!",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            username="other-customer",
            password="Customer-Strong-123!",
            role=User.Role.CUSTOMER,
        )
        self.agent = User.objects.create_user(
            username="agent",
            password="Agent-Strong-123!",
            role=User.Role.AGENT,
        )
        self.manager = User.objects.create_user(
            username="manager",
            password="Manager-Strong-123!",
            role=User.Role.MANAGER,
        )
        self.category = Category.objects.create(name="Hỗ trợ kỹ thuật")
        self.ticket = Ticket.objects.create(
            title="Không đăng nhập được",
            description="Màn hình báo lỗi khi đăng nhập.",
            category=self.category,
            created_by=self.customer,
        )
        self.other_ticket = Ticket.objects.create(
            title="Lỗi báo cáo",
            description="Không tải được báo cáo.",
            category=self.category,
            created_by=self.other_customer,
        )
        self.assigned_ticket = Ticket.objects.create(
            title="Yêu cầu hỗ trợ agent",
            description="Cần kiểm tra.",
            category=self.category,
            created_by=self.other_customer,
            assignee=self.agent,
            status=Ticket.Status.IN_PROGRESS,
        )

    def authenticate(self, user):
        token = RefreshToken.for_user(user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_api_requires_authentication_and_scopes_ticket_ids(self):
        response = self.client.get(reverse("api:ticket-list"))
        self.assertEqual(response.status_code, 401)

        self.authenticate(self.customer)
        response = self.client.get(reverse("api:ticket-list"))
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.ticket.pk)

        response = self.client.get(
            reverse("api:ticket-detail", kwargs={"pk": self.other_ticket.pk})
        )
        self.assertEqual(response.status_code, 404)

    def test_agent_and_manager_receive_only_their_role_scope(self):
        self.authenticate(self.agent)
        response = self.client.get(reverse("api:ticket-list"))
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.assigned_ticket.pk)

        self.authenticate(self.manager)
        response = self.client.get(reverse("api:ticket-list"))
        self.assertEqual(response.data["count"], 3)

    def test_customer_can_create_but_agent_cannot_create_ticket(self):
        payload = {
            "title": "Cần hỗ trợ",
            "description": "Mô tả yêu cầu.",
            "category": self.category.pk,
            "priority": Ticket.Priority.HIGH,
        }
        self.authenticate(self.customer)
        response = self.client.post(reverse("api:ticket-list"), payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["created_by"], self.customer.pk)
        self.assertEqual(response.data["status"], Ticket.Status.NEW)

        self.authenticate(self.agent)
        response = self.client.post(reverse("api:ticket-list"), payload)
        self.assertEqual(response.status_code, 403)

    def test_ticket_filters_search_ordering_and_pagination(self):
        for index in range(21):
            Ticket.objects.create(
                title=f"Ticket bổ sung {index:02}",
                description="Nội dung kiểm tra phân trang",
                category=self.category,
                created_by=self.customer,
            )
        self.authenticate(self.manager)
        response = self.client.get(
            reverse("api:ticket-list"),
            {"status": Ticket.Status.NEW, "search": "bổ sung", "ordering": "title"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 21)
        self.assertEqual(len(response.data["results"]), 20)
        self.assertIn("next", response.data)

    def test_only_manager_can_assign_and_close_and_closed_ticket_conflicts(self):
        self.authenticate(self.manager)
        assign_url = reverse(
            "api:ticket-assign",
            kwargs={"pk": self.ticket.pk},
        )
        response = self.client.post(assign_url, {"assignee": self.agent.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["assignee"], self.agent.pk)
        self.assertEqual(response.data["status"], Ticket.Status.IN_PROGRESS)

        close_url = reverse("api:ticket-close", kwargs={"pk": self.ticket.pk})
        response = self.client.post(close_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Ticket.Status.CLOSED)
        response = self.client.post(close_url)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "ticket_closed")
        response = self.client.post(assign_url, {"assignee": self.agent.pk})
        self.assertEqual(response.status_code, 409)

        self.authenticate(self.agent)
        response = self.client.post(
            reverse(
                "api:ticket-close",
                kwargs={"pk": self.assigned_ticket.pk},
            )
        )
        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_write_status_or_read_other_customers_comments(self):
        self.authenticate(self.customer)
        response = self.client.patch(
            reverse("api:ticket-detail", kwargs={"pk": self.ticket.pk}),
            {"status": Ticket.Status.CLOSED},
        )
        self.assertEqual(response.status_code, 400)

        url = reverse(
            "api:ticket-comments",
            kwargs={"ticket_pk": self.other_ticket.pk},
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)
        response = self.client.post(url, {"content": "Vượt quyền"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Comment.objects.exists())

    def test_jwt_login_logout_blacklists_the_refresh_token(self):
        response = self.client.post(
            reverse("api:token-obtain"),
            {
                "username": "customer",
                "password": "Customer-Strong-123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        refresh_token = response.data["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        response = self.client.post(
            reverse("api:token-blacklist"),
            {"refresh": refresh_token},
        )
        self.assertEqual(response.status_code, 204)
        response = self.client.post(
            reverse("api:token-refresh"),
            {"refresh": refresh_token},
        )
        self.assertEqual(response.status_code, 401)

    def test_attachment_upload_download_and_invalid_file_rejection(self):
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.authenticate(self.customer)
                upload_url = reverse(
                    "api:ticket-attachments",
                    kwargs={"ticket_pk": self.ticket.pk},
                )
                response = self.client.post(
                    upload_url,
                    {"file": self._uploaded_text_file()},
                    format="multipart",
                )
                self.assertEqual(response.status_code, 201)
                attachment_id = response.data["id"]
                download_url = reverse(
                    "api:attachment-download",
                    kwargs={"ticket_pk": self.ticket.pk, "pk": attachment_id},
                )
                response = self.client.get(download_url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["X-Content-Type-Options"], "nosniff")

                response = self.client.post(
                    upload_url,
                    {"file": self._uploaded_text_file("payload.exe", b"nope")},
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                response = self.client.post(
                    upload_url,
                    {"file": self._uploaded_text_file("forged.pdf", b"not a PDF")},
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                response = self.client.post(
                    upload_url,
                    {
                        "file": self._uploaded_text_file(
                            "oversized.txt",
                            b"a" * (5 * 1024 * 1024 + 1),
                        )
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(Attachment.objects.count(), 1)

    @staticmethod
    def _uploaded_text_file(name="evidence.txt", content="Bằng chứng UTF-8".encode()):
        from django.core.files.uploadedfile import SimpleUploadedFile

        return SimpleUploadedFile(name, content, content_type="text/plain")
