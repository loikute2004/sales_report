from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.TicketListView.as_view(), name="list"),
    path(
        "tickets/<int:pk>/status/",
        views.TicketStatusUpdateView.as_view(),
        name="status-update",
    ),
    path("reports/", views.TicketDashboardView.as_view(), name="dashboard"),
    path(
        "reports/exports/",
        views.TicketReportExportCreateView.as_view(),
        name="report-export-create",
    ),
    path(
        "reports/exports/<int:pk>/",
        views.TicketReportExportDetailView.as_view(),
        name="report-export-detail",
    ),
    path(
        "reports/exports/<int:pk>/download/",
        views.TicketReportExportDownloadView.as_view(),
        name="report-export-download",
    ),
    path("tickets/new/", views.TicketCreateView.as_view(), name="create"),
    path("tickets/<int:pk>/", views.TicketDetailView.as_view(), name="detail"),
    path("tickets/<int:pk>/edit/", views.TicketUpdateView.as_view(), name="update"),
    path("tickets/<int:pk>/delete/", views.TicketDeleteView.as_view(), name="delete"),
]
