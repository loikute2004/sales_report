import codecs

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

MAX_ATTACHMENT_SIZE = 5 * 1024 * 1024
ALLOWED_ATTACHMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}


def validate_attachment_file(uploaded_file):
    filename = uploaded_file.name.replace("\\", "/").rsplit("/", 1)[-1]
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    extension = f".{extension}" if extension else ""

    if extension not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError("Chỉ chấp nhận PDF, PNG, JPG, JPEG hoặc TXT.")
    if uploaded_file.size > MAX_ATTACHMENT_SIZE:
        raise ValidationError("Tệp đính kèm không được vượt quá 5 MB.")

    uploaded_file.seek(0)
    header = uploaded_file.read(8)
    uploaded_file.seek(0)
    signatures = {
        ".pdf": header.startswith(b"%PDF-"),
        ".png": header.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": header.startswith(b"\xff\xd8\xff"),
        ".jpeg": header.startswith(b"\xff\xd8\xff"),
    }
    if extension in signatures and not signatures[extension]:
        raise ValidationError("Nội dung tệp không khớp với phần mở rộng.")
    if extension == ".txt":
        try:
            decoder = codecs.getincrementaldecoder("utf-8")()
            for chunk in uploaded_file.chunks():
                if b"\x00" in chunk:
                    raise ValidationError("Tệp TXT không được chứa dữ liệu nhị phân.")
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
        except UnicodeDecodeError as error:
            raise ValidationError("Tệp TXT phải được mã hóa UTF-8.") from error
        finally:
            uploaded_file.seek(0)


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class Ticket(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Mới"
        IN_PROGRESS = "in_progress", "Đang xử lý"
        RESOLVED = "resolved", "Đã xử lý"
        CLOSED = "closed", "Đã đóng"

    class Priority(models.IntegerChoices):
        LOW = 1, "Thấp"
        MEDIUM = 2, "Trung bình"
        HIGH = 3, "Cao"

    title = models.CharField("Tiêu đề", max_length=200)
    description = models.TextField("Mô tả")
    status = models.CharField(
        "Trạng thái",
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    priority = models.IntegerField(
        "Mức độ ưu tiên",
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="tickets",
        verbose_name="Danh mục",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_tickets",
        verbose_name="Người tạo",
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
        verbose_name="Người xử lý",
    )
    created_at = models.DateTimeField("Ngày tạo", auto_now_add=True)
    updated_at = models.DateTimeField("Cập nhật lần cuối", auto_now=True)
    last_reminded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "ticket"
        verbose_name_plural = "tickets"
        indexes = [
            models.Index(
                fields=["status", "-created_at"],
                name="ticket_status_created_idx",
            ),
            models.Index(
                fields=["assignee", "status"],
                name="ticket_assignee_status_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(title=""),
                name="ticket_title_not_empty",
            ),
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.title}"


class TicketReportExport(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Đang chờ"
        PROCESSING = "processing", "Đang xử lý"
        READY = "ready", "Sẵn sàng"
        FAILED = "failed", "Thất bại"

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ticket_report_exports",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.QUEUED,
    )
    file = models.FileField(
        upload_to="ticket-reports/%Y/%m/",
        blank=True,
    )
    error_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Ticket report #{self.pk} ({self.get_status_display()})"


class Comment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="Ticket",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ticket_comments",
        verbose_name="Người viết",
    )
    content = models.TextField("Nội dung")
    created_at = models.DateTimeField("Ngày tạo", auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "bình luận"
        verbose_name_plural = "bình luận"

    def __str__(self) -> str:
        return f"Comment #{self.pk} on ticket #{self.ticket_id}"


class Attachment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="attachments",
        verbose_name="Ticket",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="uploaded_attachments",
        verbose_name="Người tải lên",
    )
    file = models.FileField(
        "Tệp",
        upload_to="tickets/attachments/%Y/%m/",
        validators=[validate_attachment_file],
    )
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField("Ngày tải lên", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "tệp đính kèm"
        verbose_name_plural = "tệp đính kèm"

    def __str__(self) -> str:
        return f"{self.original_filename} (ticket #{self.ticket_id})"
