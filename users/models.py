from django.db import models

# Create your models here.

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    username = models.CharField(max_length=150, verbose_name="Имя пользователя")
    email = models.EmailField(unique=True, verbose_name="Email")
    avatar = models.ImageField(
        upload_to="users/avatars/", blank=True, null=True, verbose_name="Аватар"
    )
    description = models.TextField(blank=True, null=True, verbose_name="Описание")
    token = models.CharField(
        max_length=100, blank=True, null=True, verbose_name="Токен подтверждения"
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        permissions = [
            ("can_block_user", "Может блокировать пользователей"),
            ("can_view_users", "Может просматривать список пользователей"),
        ]

    def __str__(self):
        return self.email
