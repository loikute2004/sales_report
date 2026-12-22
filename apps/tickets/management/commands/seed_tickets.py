import random

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.tickets.models import Category, Ticket
from apps.tickets.signals import invalidate_dashboard_stats


class Command(BaseCommand):
    help = "Tạo ticket mẫu theo lô để kiểm thử truy vấn và phân trang."

    def add_arguments(self, parser):
        parser.add_argument(
            "--count",
            type=int,
            default=10_000,
            help="Số ticket mới cần tạo (mặc định: 10000).",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=42,
            help="Seed cho dữ liệu ngẫu nhiên (mặc định: 42).",
        )

    def handle(self, *args, count: int, seed: int, **options):
        if count < 0:
            raise CommandError("--count phải lớn hơn hoặc bằng 0.")
        if count == 0:
            self.stdout.write("Không có ticket nào được tạo (--count=0).")
            return

        customers = list(
            User.objects.filter(
                role=User.Role.CUSTOMER,
                is_active=True,
            ).order_by("pk")
        )
        agents = list(
            User.objects.filter(
                role=User.Role.AGENT,
                is_active=True,
            ).order_by("pk")
        )
        if not customers:
            raise CommandError(
                "Cần ít nhất một tài khoản customer đang hoạt động. "
                "Hãy tạo trong Django admin trước khi seed."
            )
        if not agents:
            raise CommandError(
                "Cần ít nhất một tài khoản agent đang hoạt động. "
                "Hãy tạo trong Django admin trước khi seed."
            )

        category_names = [
            "Phần mềm",
            "Phần cứng",
            "Tài khoản và quyền truy cập",
            "Mạng và kết nối",
            "Khác",
        ]
        categories = [
            Category.objects.get_or_create(name=name)[0] for name in category_names
        ]
        rng = random.Random(seed)
        statuses = [value for value, _label in Ticket.Status.choices]
        priorities = [value for value, _label in Ticket.Priority.choices]
        assignees = [*agents, None]
        batch_size = 1_000
        batch = []

        with transaction.atomic():
            for number in range(1, count + 1):
                batch.append(
                    Ticket(
                        title=f"Yêu cầu hỗ trợ mẫu {number:05d}",
                        description=(
                            "Dữ liệu tạo tự động để kiểm thử phân trang, "
                            "thống kê và hiệu năng truy vấn."
                        ),
                        status=rng.choice(statuses),
                        priority=rng.choice(priorities),
                        category=rng.choice(categories),
                        created_by=rng.choice(customers),
                        assignee=rng.choice(assignees),
                    )
                )
                if len(batch) == batch_size:
                    Ticket.objects.bulk_create(batch, batch_size=batch_size)
                    batch.clear()

            if batch:
                Ticket.objects.bulk_create(batch, batch_size=batch_size)
            transaction.on_commit(invalidate_dashboard_stats)

        batch_count = ((count - 1) // batch_size) + 1
        self.stdout.write(
            self.style.SUCCESS(f"Đã tạo {count:,} ticket mẫu theo {batch_count} lô.")
        )
