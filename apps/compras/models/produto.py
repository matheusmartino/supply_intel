from django.db import models


class Produto(models.Model):
    empresa = models.ForeignKey(
        "core.Empresa",
        on_delete=models.CASCADE,
        related_name="produtos",
    )
    codigo_erp = models.CharField(max_length=100)
    descricao = models.CharField(max_length=255)
    ncm = models.CharField(max_length=10)
    unidade_medida = models.CharField(max_length=10, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "codigo_erp"],
                name="unique_produto_por_empresa",
            )
        ]

    def __str__(self):
        return f"{self.codigo_erp} – {self.descricao}"
