from django.db import models


class Fornecedor(models.Model):
    REGIME_CHOICES = [
        ("simples", "Simples Nacional"),
        ("lucro_presumido", "Lucro Presumido"),
        ("lucro_real", "Lucro Real"),
    ]

    empresa = models.ForeignKey(
        "core.Empresa",
        on_delete=models.CASCADE,
        related_name="fornecedores",
    )
    razao_social = models.CharField(max_length=255)
    cnpj = models.CharField(max_length=18)
    estado_origem = models.CharField(max_length=2)
    regime_tributario = models.CharField(max_length=20, choices=REGIME_CHOICES)
    percentual_credito_estimado = models.DecimalField(
        max_digits=5, decimal_places=4, null=True, blank=True
    )
    incidencia_seletivo = models.BooleanField(default=False)
    iet_historico = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Fornecedor"
        verbose_name_plural = "Fornecedores"

    def __str__(self):
        return self.razao_social
