from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    # Fieldsets reorganizados: email é o primeiro campo (USERNAME_FIELD).
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Informações pessoais", {"fields": ("username", "first_name", "last_name")}),
        ("Empresa", {"fields": ("empresa",)}),
        (
            "Permissões",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Datas importantes", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "username", "password1", "password2"),
            },
        ),
    )
    list_display = ("email", "username", "empresa", "is_staff", "is_active")
    list_filter = UserAdmin.list_filter + ("empresa",)
    search_fields = ("email", "username", "first_name", "last_name")
    ordering = ("email",)
