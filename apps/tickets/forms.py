from django import forms

from apps.accounts.models import User

from .models import Ticket


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["title", "description", "category", "priority"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
        }


class AgentTicketForm(TicketForm):
    class Meta(TicketForm.Meta):
        fields = [*TicketForm.Meta.fields, "status"]


class ManagerTicketForm(TicketForm):
    class Meta(TicketForm.Meta):
        fields = [*TicketForm.Meta.fields, "status", "assignee"]
        widgets = {
            **TicketForm.Meta.widgets,
            "status": forms.Select(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignee"].queryset = User.objects.filter(
            role=User.Role.AGENT,
            is_active=True,
        ).order_by("username")
