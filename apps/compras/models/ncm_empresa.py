from django.db import models


class NCMEmpresa(models.Model):
    """
    Parametrização tributária de NCM por empresa.
    Sobrepõe os valores globais de NCMBase para o tenant específico.
    Permite inativar sem excluir (campo `ativo`).
    """

    empresa = models.ForeignKey(
        "core.Empresa",
        on_delete=models.CASCADE,
        related_name="ncms",
    )
    codigo    = models.CharField(max_length=10, verbose_name="Código NCM")
    descricao = models.CharField(max_length=255, verbose_name="Descrição")

    iva_medio   = models.DecimalField(max_digits=5, decimal_places=4, verbose_name="IVA Médio")
    reducao_iva = models.DecimalField(
        max_digits=5, decimal_places=4, default=0,
        verbose_name="Redução IVA",
    )

    incide_seletivo = models.BooleanField(default=False, verbose_name="Incide Seletivo")
    sujeito_st      = models.BooleanField(default=False, verbose_name="Sujeito ST")
    monofasico      = models.BooleanField(default=False, verbose_name="Monofásico")

    ativo = models.BooleanField(default=True, verbose_name="Ativo")

    class Meta:
        verbose_name = "NCM da Empresa"
        verbose_name_plural = "NCMs da Empresa"
        unique_together = ("empresa", "codigo")
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} – {self.descricao}"
