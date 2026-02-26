from django.db import models


class NCMBase(models.Model):
    ncm = models.CharField(max_length=10, primary_key=True)
    descricao = models.CharField(max_length=255)
    iva_medio = models.DecimalField(max_digits=5, decimal_places=4)
    percentual_credito_medio = models.DecimalField(max_digits=5, decimal_places=4)
    reducao_percentual = models.DecimalField(
        max_digits=5, decimal_places=4, default=0
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "NCM Base"
        verbose_name_plural = "NCMs Base"

    def __str__(self):
        return f"{self.ncm} – {self.descricao}"
