from dataclasses import dataclass
from decimal import Decimal


@dataclass
class ResultadoTributario:
    """
    Saída formal do Tax Engine após o cálculo dos componentes econômicos.

    Nomenclatura formal:
        TBE – Tributo Bruto Estimado        (imposto_estimado)
        CAE – Crédito Aproveitável Estimado (credito_estimado)
        INR – Imposto Não Recuperável       (imposto_nao_recuperavel)
        CEE – Custo Econômico Efetivo       (desembolso_unitario)
    """
    iva_efetivo: Decimal
    imposto_estimado: Decimal         # TBE
    credito_estimado: Decimal         # CAE
    imposto_nao_recuperavel: Decimal  # INR
    desembolso_unitario: Decimal      # CEE
    desembolso_total: Decimal         # CEE × quantidade
