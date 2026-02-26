from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class CustomUserManager(UserManager):
    """
    Manager que usa **email** como identificador de autenticação.

    Mantém o campo `username` (herdado de AbstractUser) para compatibilidade
    com o Django admin. Quando não fornecido explicitamente, o username é
    derivado da parte local do e-mail com sufixo numérico para garantir
    unicidade.
    """

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        email = self.normalize_email(email)

        # Username explícito tem prioridade; caso contrário deriva do e-mail.
        username = extra_fields.pop("username", None)
        if not username:
            base = email.split("@")[0]
            username = base
            counter = 1
            while self.model.objects.filter(username=username).exists():
                username = f"{base}{counter}"
                counter += 1

        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superusuário deve ter is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusuário deve ter is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    # Sobrescreve o campo herdado do AbstractUser para adicionar unique=True.
    email = models.EmailField("e-mail", unique=True)

    empresa = models.ForeignKey(
        "core.Empresa",
        on_delete=models.CASCADE,
        related_name="usuarios",
        null=True,
        blank=True,
    )

    USERNAME_FIELD = "email"
    # email já é USERNAME_FIELD; username é auto-gerado pelo manager.
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"

    def __str__(self):
        return self.email
