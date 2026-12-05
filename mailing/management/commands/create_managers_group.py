from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Создает группу Managers и назначает ей необходимые права"

    def handle(self, *args, **options):
        group, created = Group.objects.get_or_create(name="Managers")
        permissions_codenames = [
            "can_view_users",
            "can_block_user",
            "can_view_all_recipients",
            "can_view_all_messages",
            "can_view_all_mailings",
            "can_disable_mailing",
        ]
        permissions = Permission.objects.filter(codename__in=permissions_codenames)
        group.permissions.set(permissions)
        self.stdout.write(
            self.style.SUCCESS(f"Группа 'Managers' настроена (прав: {permissions.count()})")
        )
