from django.db import models


class Cotacao(models.Model):
    empresa = models.ForeignKey(
        "core.Empresa",
        on_delete=models.CASCADE,
        related_name="cotacoes",
    )
    descricao = models.CharField(max_length=255)
    data_cotacao = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cotação"
        verbose_name_plural = "Cotações"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.descricao} ({self.data_cotacao})"
