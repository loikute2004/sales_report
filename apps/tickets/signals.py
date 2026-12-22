from functools import partial

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save

from apps.tickets.models import Ticket

DASHBOARD_STATS_CACHE_KEY = "ticketdesk:dashboard:stats:v1"


def invalidate_dashboard_stats(**kwargs) -> None:
    transaction.on_commit(partial(cache.delete, DASHBOARD_STATS_CACHE_KEY))


post_save.connect(invalidate_dashboard_stats, sender=Ticket)
post_delete.connect(invalidate_dashboard_stats, sender=Ticket)
