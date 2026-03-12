from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models


class ParametrizacaoIET(models.Model):
    """
    Pesos e fatores de regime do IET por empresa.
    A soma dos quatro pesos deve ser exatamente 1.0.
    Criada automaticamente com valores padrão via `para_empresa()`.
    """

    empresa = models.OneToOneField(
        "core.Empresa",
        on_delete=models.CASCADE,
        related_name="parametrizacao_iet",
    )

    # ── Pesos dos componentes (devem somar 1.0) ──────────────────────────────
    peso_credito  = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.3500"))
    peso_custo    = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.4500"))
    peso_seletivo = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.1000"))
    peso_regime   = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.1000"))

    # ── Fatores de regime tributário (0–1) ────────────────────────────────────
    fator_lucro_real      = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1.00"))
    fator_lucro_presumido = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.80"))
    fator_simples         = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.40"))
    fator_mei             = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.30"))

    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Parametrização IET"
        verbose_name_plural = "Parametrizações IET"

    def __str__(self):
        return f"IET – {self.empresa}"

    def clean(self):
        campos = [self.peso_credito, self.peso_custo, self.peso_seletivo, self.peso_regime]
        if any(c is None for c in campos):
            return
        total = sum(campos)
        if total != Decimal("1.0"):
            raise ValidationError(
                f"A soma dos pesos deve ser exatamente 1.0 (atual: {total})."
            )

    @classmethod
    def para_empresa(cls, empresa):
        """Retorna (ou cria com defaults) a parametrização da empresa."""
        obj, _ = cls.objects.get_or_create(empresa=empresa)
        return obj

    def fator_para_regime(self, regime: str) -> Decimal:
        """Retorna o fator de regime pelo nome do regime."""
        mapa = {
            "lucro_real":      self.fator_lucro_real,
            "lucro_presumido": self.fator_lucro_presumido,
            "simples":         self.fator_simples,
            "mei":             self.fator_mei,
        }
        return mapa.get(regime, Decimal("0.30"))
