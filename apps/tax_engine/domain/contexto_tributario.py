from dataclasses import dataclass
from decimal import Decimal


@dataclass
class ContextoTributario:
    """
    Representa todos os dados necessários para calcular o impacto tributário
    de um item de cotação.

    Entrada formal do Tax Engine — passado para CalculadoraImpostos.
    """
    ncm: str
    estado_origem: str
    estado_destino: str
    regime_empresa: str       # LUCRO_REAL | LUCRO_PRESUMIDO | SIMPLES
    regime_fornecedor: str    # LUCRO_REAL | LUCRO_PRESUMIDO | SIMPLES
    preco_unitario: Decimal
    quantidade: Decimal
    iva_medio: Decimal
    reducao_percentual: Decimal
    percentual_credito: Decimal
