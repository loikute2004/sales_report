from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.http import FileResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.tickets.api.services import close_ticket
from apps.tickets.models import Ticket, TicketReportExport
from apps.tickets.services import (
    get_ticket_dashboard_stats,
    update_ticket,
)
from apps.tickets.signals import DASHBOARD_STATS_CACHE_KEY
from apps.tickets.tasks import (
    generate_ticket_report,
    notify_status_changed,
    remind_overdue_tickets,
)
from apps.tickets.views import TicketReportExportDownloadView

from .factories import AgentFactory, ManagerFactory, TicketFactory, UserFactory


class TicketBackgroundWorkflowTests(TestCase):
    def setUp(self):
        mail.outbox.clear()
        cache.clear()
        self.manager = ManagerFactory()
        self.customer = UserFactory(email="customer@example.com")

    def test_status_notification_is_queued_after_service_transaction_commits(self):
        ticket = TicketFactory(
            created_by=self.customer,
            status=Ticket.Status.NEW,
        )

        with self.captureOnCommitCallbacks(execute=True):
            update_ticket(ticket.pk, {"status": Ticket.Status.RESOLVED})

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["customer@example.com"])
        self.assertIn("Đã xử lý", mail.outbox[0].body)

    def test_api_close_sends_notification_only_after_commit(self):
        ticket = TicketFactory(created_by=self.customer)

        with self.captureOnCommitCallbacks(execute=True):
            close_ticket(ticket.pk)

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Đã đóng", mail.outbox[0].body)

    def test_notification_skips_missing_email_explicitly(self):
        ticket = TicketFactory(created_by=UserFactory(email=""))

        result = notify_status_changed.run(ticket.pk)

        self.assertFalse(result)
        self.assertEqual(mail.outbox, [])

    def test_dashboard_stats_are_cached_and_invalidated_after_ticket_write(self):
        cache.set(DASHBOARD_STATS_CACHE_KEY, {"total": 0}, timeout=300)
        self.assertEqual(get_ticket_dashboard_stats(), {"total": 0})

        with self.captureOnCommitCallbacks(execute=True):
            TicketFactory()

        self.assertEqual(get_ticket_dashboard_stats()["total"], 1)

    def test_overdue_reminders_are_sent_once_per_ticket_per_local_day(self):
        agent = AgentFactory(email="agent@example.com")
        ticket = TicketFactory(
            assignee=agent,
            status=Ticket.Status.IN_PROGRESS,
        )
        Ticket.objects.filter(pk=ticket.pk).update(
            created_at=timezone.now() - timedelta(days=4)
        )

        sent = remind_overdue_tickets.run()
        duplicate_run_sent = remind_overdue_tickets.run()

        ticket.refresh_from_db()
        self.assertEqual(sent, 1)
        self.assertEqual(duplicate_run_sent, 0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["agent@example.com"])
        self.assertIsNotNone(ticket.last_reminded_at)

    def test_report_task_creates_xlsx_and_safes_spreadsheet_formulas(self):
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                ticket = TicketFactory(title='=HYPERLINK("https://example.test")')
                report_export = TicketReportExport.objects.create(
                    requested_by=self.manager
                )

                generate_ticket_report.run(report_export.pk)

                report_export.refresh_from_db()
                self.assertEqual(report_export.status, TicketReportExport.Status.READY)
                self.assertIsNotNone(report_export.completed_at)
                with report_export.file.open("rb") as stream:
                    workbook = load_workbook(stream, read_only=True, data_only=False)
                    rows = list(workbook["Tickets"].values)
                    workbook.close()

                self.assertEqual(rows[1][0], ticket.pk)
                self.assertEqual(rows[1][1], '\'=HYPERLINK("https://example.test")')
                request = RequestFactory().get(
                    reverse("tickets:report-export-download", args=[report_export.pk])
                )
                request.user = self.manager
                response = TicketReportExportDownloadView.as_view()(
                    request,
                    pk=report_export.pk,
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn("attachment;", response["Content-Disposition"])
                self.assertIsInstance(response, FileResponse)
                self.assertIsNotNone(response.file_to_stream)
                # Avoid request_finished closing the DB connection inside TestCase.
                response.file_to_stream.close()
                report_export.file.delete(save=False)

    def test_manager_can_request_and_download_only_own_report(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("tickets:report-export-create"))

        report_export = TicketReportExport.objects.get(requested_by=self.manager)
        self.assertRedirects(
            response,
            reverse("tickets:report-export-detail", args=[report_export.pk]),
        )

        other_manager = ManagerFactory()
        self.client.force_login(other_manager)
        response = self.client.get(
            reverse("tickets:report-export-detail", args=[report_export.pk])
        )
        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.manager)
        response = self.client.get(
            reverse("tickets:report-export-download", args=[report_export.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_non_manager_cannot_request_report_export(self):
        self.client.force_login(UserFactory())

        response = self.client.post(reverse("tickets:report-export-create"))

        self.assertEqual(response.status_code, 403)
        self.assertFalse(TicketReportExport.objects.exists())

    def test_report_queue_failure_is_logged_and_persisted(self):
        self.client.force_login(self.manager)
        with patch(
            "apps.tickets.tasks.generate_ticket_report.delay",
            side_effect=RuntimeError("broker unavailable"),
        ):
            with self.assertRaisesMessage(RuntimeError, "broker unavailable"):
                with self.captureOnCommitCallbacks(execute=True):
                    self.client.post(reverse("tickets:report-export-create"))

        report_export = TicketReportExport.objects.get(requested_by=self.manager)
        self.assertEqual(report_export.status, TicketReportExport.Status.FAILED)
        self.assertIn("hàng đợi", report_export.error_message)
