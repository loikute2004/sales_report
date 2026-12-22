import django_filters

from apps.tickets.models import Ticket


class TicketFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Ticket.Status.choices)
    priority = django_filters.ChoiceFilter(choices=Ticket.Priority.choices)
    category = django_filters.NumberFilter(field_name="category_id")

    class Meta:
        model = Ticket
        fields = ["status", "priority", "category"]
