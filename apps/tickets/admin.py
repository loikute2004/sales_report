from django.contrib import admin

from .models import Attachment, Category, Comment, Ticket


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
