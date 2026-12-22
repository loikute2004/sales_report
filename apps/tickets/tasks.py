import logging
from datetime import datetime, timedelta
from io import BytesIO
from smtplib import SMTPException

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.mail import send_mail
from django.db.models import Q
from django.utils import timezone
from openpyxl import Workbook

from apps.tickets.models import Ticket, TicketReportExport

logger = logging.getLogger(__name__)
OVERDUE_AFTER = timedelta(days=3)


@shared_task(
    autoretry_for=(OSError, SMTPException),
    retry_backoff=True,
    max_retries=5,
)
def notify_status_changed(ticket_id: int) -> bool:
    ticket = Ticket.objects.select_related("created_by").get(pk=ticket_id)
    recipient = ticket.created_by.email
    if not recipient:
        logger.info(
            "Status notification skipped: creator has no email",
            extra={"ticket_id": ticket.pk, "status": ticket.status},
        )
        return False

    send_mail(
        subject=f"[TicketDesk] Ticket #{ticket.pk} đã cập nhật",
        message=(
            f'Ticket "{ticket.title}" hiện ở trạng thái '
            f'"{ticket.get_status_display()}".'
        ),
        from_email=None,
        recipient_list=[recipient],
        fail_silently=False,
    )
    logger.info(
        "Ticket status notification sent",
        extra={"ticket_id": ticket.pk, "status": ticket.status},
    )
    return True


@shared_task
def remind_overdue_tickets() -> int:
    cutoff = timezone.now() - OVERDUE_AFTER
    reminder_date = timezone.localdate()
    tickets = (
        Ticket.objects.select_related("assignee")
        .filter(
            status__in=[Ticket.Status.NEW, Ticket.Status.IN_PROGRESS],
            created_at__lte=cutoff,
            assignee__isnull=False,
            assignee__is_active=True,
        )
        .exclude(assignee__email="")
        .filter(
            Q(last_reminded_at__isnull=True)
            | Q(last_reminded_at__date__lt=reminder_date)
        )
        .order_by("created_at")
    )
    sent = 0
    for ticket in tickets.iterator(chunk_size=200):
        assignee = ticket.assignee
        if assignee is None or not assignee.email:
            continue
        send_mail(
            subject=f"[TicketDesk] Nhắc xử lý ticket #{ticket.pk}",
            message=(
                f'Ticket "{ticket.title}" đã chờ xử lý hơn 3 ngày. '
                "Vui lòng cập nhật trạng thái khi hoàn tất."
            ),
            from_email=None,
            recipient_list=[assignee.email],
            fail_silently=False,
        )
        Ticket.objects.filter(pk=ticket.pk).update(last_reminded_at=timezone.now())
        sent += 1

    logger.info("Overdue ticket reminders sent", extra={"count": sent})
    return sent


def _spreadsheet_safe(value):
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value).replace(tzinfo=None)
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return f"'{value}"
    return value


@shared_task
def generate_ticket_report(export_id: int) -> None:
    try:
        export = TicketReportExport.objects.get(pk=export_id)
    except TicketReportExport.DoesNotExist:
        logger.warning("Ticket report export not found", extra={"export_id": export_id})
        return

    if export.status == TicketReportExport.Status.READY and export.file:
        return

    TicketReportExport.objects.filter(pk=export_id).update(
        status=TicketReportExport.Status.PROCESSING,
        error_message="",
    )
    try:
        workbook = Workbook(write_only=True)
        worksheet = workbook.create_sheet("Tickets")
        worksheet.append(
            [
                "Mã ticket",
                "Tiêu đề",
                "Trạng thái",
                "Ưu tiên",
                "Danh mục",
                "Người tạo",
                "Người xử lý",
                "Ngày tạo",
                "Cập nhật lần cuối",
            ]
        )
        ticket_rows = Ticket.objects.values_list(
            "pk",
            "title",
            "status",
            "priority",
            "category__name",
            "created_by__username",
            "assignee__username",
            "created_at",
            "updated_at",
        )
        for row in ticket_rows.iterator(chunk_size=1_000):
            worksheet.append([_spreadsheet_safe(value) for value in row])

        output = BytesIO()
        workbook.save(output)
        workbook.close()

        export.refresh_from_db()
        if export.file:
            export.file.delete(save=False)
        export.file.save(
            f"ticketdesk-tickets-{export.pk}.xlsx",
            ContentFile(output.getvalue()),
            save=False,
        )
        export.status = TicketReportExport.Status.READY
        export.completed_at = timezone.now()
        export.save(update_fields=["file", "status", "completed_at"])
    except Exception:
        logger.exception(
            "Ticket report export failed",
            extra={"export_id": export.pk, "status": TicketReportExport.Status.FAILED},
        )
        TicketReportExport.objects.filter(pk=export.pk).update(
            status=TicketReportExport.Status.FAILED,
            error_message="Không thể tạo báo cáo. Vui lòng thử lại.",
            completed_at=timezone.now(),
        )
        raise

    logger.info(
        "Ticket report export completed",
        extra={"export_id": export.pk, "status": export.status},
    )
