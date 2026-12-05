import smtplib
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone

from mailing.models import Mailing, MailingAttempt, Recipient


def send_mailing(mailing: Mailing) -> tuple[int, int]:
    """
    Отправляет сообщения всем получателям рассылки, если текущее время
    находится в диапазоне [start_time, end_time] и рассылка активна.
    Сохраняет попытки рассылки пакетно (bulk_create).
    Возвращает кортеж (успешных_отправок, неудачных_отправок).
    """
    now = timezone.now()
    if not mailing.is_active:
        return 0, 0

    if not (mailing.start_time <= now <= mailing.end_time):
        return 0, 0

    if mailing.status != Mailing.STATUS_STARTED:
        mailing.status = Mailing.STATUS_STARTED
        mailing.save(update_fields=["status"])

    recipients = mailing.recipients.all()
    attempts = []
    success_count = 0
    failed_count = 0

    for recipient in recipients:
        try:
            send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=False,
            )
            attempts.append(
                MailingAttempt(
                    status=MailingAttempt.STATUS_SUCCESS,
                    server_response="250 OK: Сообщение успешно отправлено",
                    mailing=mailing,
                )
            )
            success_count += 1
        except (smtplib.SMTPException, Exception) as error:
            attempts.append(
                MailingAttempt(
                    status=MailingAttempt.STATUS_FAILED,
                    server_response=str(error),
                    mailing=mailing,
                )
            )
            failed_count += 1

    if attempts:
        MailingAttempt.objects.bulk_create(attempts)

    return success_count, failed_count


def get_cached_home_statistics() -> dict:
    """
    Возвращает статистику для главной страницы с использованием кеширования.
    """
    cache_key = "home_page_statistics"
    stats = cache.get(cache_key)

    if stats is None:
        now = timezone.now()
        total_mailings = Mailing.objects.count()
        active_mailings = Mailing.objects.filter(
            is_active=True,
            start_time__lte=now,
            end_time__gte=now,
        ).count()
        unique_recipients = Recipient.objects.values("email").distinct().count()

        stats = {
            "total_mailings": total_mailings,
            "active_mailings": active_mailings,
            "unique_recipients": unique_recipients,
        }
        cache.set(cache_key, stats, 60 * 5)  # Кешируем на 5 минут

    return stats
