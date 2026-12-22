from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AttachmentDownloadView,
    CategoryViewSet,
    LoginTokenView,
    LogoutView,
    RefreshTokenView,
    TicketAttachmentsView,
    TicketCommentsView,
    TicketViewSet,
)

router = DefaultRouter()
router.register("tickets", TicketViewSet, basename="ticket")
router.register("categories", CategoryViewSet, basename="category")

urlpatterns = [
    path("auth/login/", LoginTokenView.as_view(), name="token-obtain"),
    path("auth/refresh/", RefreshTokenView.as_view(), name="token-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="token-blacklist"),
    path(
        "tickets/<int:ticket_pk>/comments/",
        TicketCommentsView.as_view(),
        name="ticket-comments",
    ),
    path(
        "tickets/<int:ticket_pk>/attachments/",
        TicketAttachmentsView.as_view(),
        name="ticket-attachments",
    ),
    path(
        "tickets/<int:ticket_pk>/attachments/<int:pk>/download/",
        AttachmentDownloadView.as_view(),
        name="attachment-download",
    ),
    path("", include(router.urls)),
]
