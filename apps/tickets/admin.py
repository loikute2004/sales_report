from django.contrib import admin

from .models import Attachment, Category, Comment, Ticket, TicketReportExport


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "status", "priority", "assignee", "created_at"]
    list_filter = ["status", "priority", "category"]
    search_fields = ["title", "description", "created_by__username"]
    autocomplete_fields = ["assignee", "created_by"]
    list_select_related = ["assignee", "created_by", "category"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["id", "ticket", "author", "created_at"]
    search_fields = ["content", "ticket__title", "author__username"]
    readonly_fields = ["created_at"]


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ["id", "original_filename", "ticket", "uploaded_by", "created_at"]
    search_fields = ["original_filename", "ticket__title", "uploaded_by__username"]
    readonly_fields = ["created_at", "size", "content_type"]


@admin.register(TicketReportExport)
class TicketReportExportAdmin(admin.ModelAdmin):
    list_display = ["id", "requested_by", "status", "created_at", "completed_at"]
    list_filter = ["status", "created_at"]
    search_fields = ["requested_by__username"]
    readonly_fields = [
        "requested_by",
        "status",
        "file",
        "error_message",
        "created_at",
        "completed_at",
    ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
