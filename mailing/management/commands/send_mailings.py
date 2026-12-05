from django.core.management.base import BaseCommand
from django.utils import timezone

from mailing.models import Mailing
from mailing.services import send_mailing


class Command(BaseCommand):
    help = "Запуск всех активных рассылок, попадающих в текущее временное окно"

    def add_arguments(self, parser):
        parser.add_argument(
            "--id",
            type=int,
            help="ID конкретной рассылки для запуска (необязательно)",
        )

    def handle(self, *args, **options):
        mailing_id = options.get("id")
        now = timezone.now()

        if mailing_id:
            mailings = Mailing.objects.filter(pk=mailing_id)
        else:
            mailings = Mailing.objects.filter(
                is_active=True,
                start_time__lte=now,
                end_time__gte=now,
            )

        if not mailings.exists():
            self.stdout.write(self.style.WARNING("Нет доступных рассылок для отправки."))
            return

        for mailing in mailings:
            success, failed = send_mailing(mailing)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Рассылка #{mailing.pk}: успешно — {success}, с ошибкой — {failed}"
                )
            )
