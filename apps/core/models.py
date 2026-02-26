from django.db import models


class Empresa(models.Model):
    REGIME_CHOICES = [
        ("simples", "Simples Nacional"),
        ("lucro_presumido", "Lucro Presumido"),
        ("lucro_real", "Lucro Real"),
    ]

    razao_social = models.CharField(max_length=255)
    cnpj = models.CharField(max_length=18, unique=True)
    regime_tributario = models.CharField(max_length=20, choices=REGIME_CHOICES)
    estado = models.CharField(max_length=2)
    percentual_credito_medio = models.DecimalField(
        max_digits=5, decimal_places=4, default=0
    )
    iva_padrao = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"

    def __str__(self):
        return self.razao_social
