from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q, QuerySet
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from apps.accounts.models import User

from .forms import AgentTicketForm, ManagerTicketForm, TicketForm
from .models import Ticket
from .services import TicketClosedError, get_ticket_dashboard_stats, update_ticket


class RoleRequiredMixin(LoginRequiredMixin):
    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role not in self.allowed_roles:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class TicketQuerysetMixin:
    def get_queryset(self) -> QuerySet[Ticket]:
        queryset = Ticket.objects.select_related(
            "category",
            "assignee",
            "created_by",
        )
        if self.request.user.role == User.Role.CUSTOMER:
            return queryset.filter(created_by=self.request.user)
        if self.request.user.role == User.Role.AGENT:
            return queryset.filter(assignee=self.request.user)
        if self.request.user.role == User.Role.MANAGER:
            return queryset
        return queryset.none()


class TicketListQuerysetMixin(TicketQuerysetMixin):
    def get_queryset(self) -> QuerySet[Ticket]:
        queryset = super().get_queryset()
        status_value = self.request.GET.get("status", "")
        valid_statuses = {value for value, _label in Ticket.Status.choices}
        if status_value in valid_statuses:
            queryset = queryset.filter(status=status_value)

        priority_value = self.request.GET.get("priority", "")
        valid_priorities = {str(value) for value, _label in Ticket.Priority.choices}
        if priority_value in valid_priorities:
            queryset = queryset.filter(priority=int(priority_value))

        if search_query := self.request.GET.get("q", "").strip():
            queryset = queryset.filter(
                Q(title__icontains=search_query)
                | Q(description__icontains=search_query)
            )
        return queryset


class TicketListView(LoginRequiredMixin, TicketListQuerysetMixin, ListView):
    model = Ticket
    template_name = "tickets/ticket_list.html"
    context_object_name = "tickets"
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = Ticket.Status.choices
        context["priority_choices"] = Ticket.Priority.choices
        return context


class TicketDashboardView(RoleRequiredMixin, TemplateView):
    allowed_roles = (User.Role.MANAGER,)
    template_name = "tickets/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["dashboard"] = get_ticket_dashboard_stats()
        return context


class TicketDetailView(LoginRequiredMixin, TicketQuerysetMixin, DetailView):
    model = Ticket
    template_name = "tickets/ticket_detail.html"
    context_object_name = "ticket"


class TicketCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.CUSTOMER,)
    model = Ticket
    form_class = TicketForm
    template_name = "tickets/ticket_form.html"
    success_url = reverse_lazy("tickets:list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class TicketUpdateView(LoginRequiredMixin, TicketQuerysetMixin, UpdateView):
    model = Ticket
    template_name = "tickets/ticket_form.html"
    context_object_name = "ticket"
    success_url = reverse_lazy("tickets:list")

    def get_form_class(self):
        if self.request.user.role == User.Role.MANAGER:
            return ManagerTicketForm
        if self.request.user.role == User.Role.AGENT:
            return AgentTicketForm
        return TicketForm

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.role == User.Role.CUSTOMER:
            queryset = queryset.filter(status=Ticket.Status.NEW)
        return queryset

    def form_valid(self, form):
        try:
            self.object = update_ticket(
                self.object.pk,
                form.cleaned_data,
            )
        except TicketClosedError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        return HttpResponseRedirect(self.get_success_url())


class TicketDeleteView(
    LoginRequiredMixin, UserPassesTestMixin, TicketQuerysetMixin, DeleteView
):
    model = Ticket
    template_name = "tickets/ticket_confirm_delete.html"
    context_object_name = "ticket"
    success_url = reverse_lazy("tickets:list")

    def test_func(self):
        ticket = self.get_object()
        if self.request.user.role == User.Role.MANAGER:
            return True
        return (
            self.request.user.role == User.Role.CUSTOMER
            and ticket.created_by_id == self.request.user.id
            and ticket.status == Ticket.Status.NEW
        )
