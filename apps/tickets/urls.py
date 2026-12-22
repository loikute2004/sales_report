from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.TicketListView.as_view(), name="list"),
    path("reports/", views.TicketDashboardView.as_view(), name="dashboard"),
    path("tickets/new/", views.TicketCreateView.as_view(), name="create"),
    path("tickets/<int:pk>/", views.TicketDetailView.as_view(), name="detail"),
    path("tickets/<int:pk>/edit/", views.TicketUpdateView.as_view(), name="update"),
    path("tickets/<int:pk>/delete/", views.TicketDeleteView.as_view(), name="delete"),
]
