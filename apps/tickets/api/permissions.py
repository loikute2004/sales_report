from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class TicketRolePermission(BasePermission):
    message = "Bạn không có quyền thực hiện thao tác này."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        role = request.user.role
        action = getattr(view, "action", None)
        if action in {"list", "retrieve"}:
            return role in {User.Role.CUSTOMER, User.Role.AGENT, User.Role.MANAGER}
        if action == "create":
            return role == User.Role.CUSTOMER
        if action in {"assign", "close"}:
            return role == User.Role.MANAGER
        if action in {"update", "partial_update", "destroy"}:
            return role in {User.Role.CUSTOMER, User.Role.AGENT, User.Role.MANAGER}
        return False
