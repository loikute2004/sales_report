from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = (*UserAdmin.fieldsets, ("TicketDesk", {"fields": ("role",)}))
    add_fieldsets = (*UserAdmin.add_fieldsets, ("TicketDesk", {"fields": ("role",)}))
    list_display = (*UserAdmin.list_display, "role")
    list_filter = (*UserAdmin.list_filter, "role")
