import factory
from factory.django import DjangoModelFactory

from apps.accounts.models import User
from apps.tickets.models import Category, Ticket


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda sequence: f"user{sequence}")
    email = factory.LazyAttribute(lambda user: f"{user.username}@example.com")
    role = User.Role.CUSTOMER
    is_active = True


class AgentFactory(UserFactory):
    role = User.Role.AGENT


class ManagerFactory(UserFactory):
    role = User.Role.MANAGER


class CategoryFactory(DjangoModelFactory):
    class Meta:
        model = Category
        django_get_or_create = ["name"]

    name = factory.Sequence(lambda sequence: f"Category {sequence}")


class TicketFactory(DjangoModelFactory):
    class Meta:
        model = Ticket

    title = factory.Faker("sentence", nb_words=5, locale="vi_VN")
    description = factory.Faker("paragraph", locale="vi_VN")
    category = factory.SubFactory(CategoryFactory)
    created_by = factory.SubFactory(UserFactory)
    priority = Ticket.Priority.MEDIUM
    status = Ticket.Status.NEW
