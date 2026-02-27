from django.db import models


class ItemCotacao(models.Model):
    cotacao = models.ForeignKey(
        "compras.Cotacao",
        on_delete=models.CASCADE,
        related_name="itens",
    )
    produto = models.ForeignKey(
        "compras.Produto",
        on_delete=models.PROTECT,
        related_name="itens_cotacao",
    )
    fornecedor = models.ForeignKey(
        "compras.Fornecedor",
        on_delete=models.PROTECT,
        related_name="itens_cotacao",
    )

    # Dados de entrada
    preco_unitario = models.DecimalField(max_digits=12, decimal_places=4)
    quantidade = models.DecimalField(max_digits=12, decimal_places=4)

    # Campos calculados pelo MotorFinanceiroMVP — preenchidos ao processar a cotação
    iva_aplicado = models.DecimalField(
        max_digits=5, decimal_places=4, null=True, blank=True
    )
    credito_estimado = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True
    )
    imposto_nao_recuperavel = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True
    )
    desembolso_unitario = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True
    )
    desembolso_total = models.DecimalField(
        max_digits=16, decimal_places=4, null=True, blank=True
    )
    score = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True
    )
    iet_item = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )

    class Meta:
        verbose_name = "Item de Cotação"
        verbose_name_plural = "Itens de Cotação"

    def __str__(self):
        return f"{self.produto} / {self.fornecedor}"
