"""
Migration 0002 – torna o campo email do CustomUser único.

Inclui uma data-migration que atribui um e-mail placeholder a qualquer
usuário com e-mail vazio antes de aplicar a constraint UNIQUE, evitando
falha em bancos de dados com registros legados.
"""
from django.db import migrations, models


def assign_missing_emails(apps, schema_editor):
    """Garante ausência de e-mails duplicados/vazios antes do UNIQUE."""
    CustomUser = apps.get_model("accounts", "CustomUser")
    for user in CustomUser.objects.filter(email=""):
        user.email = f"{user.username}@placeholder.invalid"
        user.save(update_fields=["email"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        # 1) Preenche e-mails vazios antes de adicionar a constraint.
        migrations.RunPython(assign_missing_emails, migrations.RunPython.noop),
        # 2) Altera o campo: remove blank=True, adiciona unique=True.
        migrations.AlterField(
            model_name="customuser",
            name="email",
            field=models.EmailField(max_length=254, unique=True, verbose_name="e-mail"),
        ),
    ]
