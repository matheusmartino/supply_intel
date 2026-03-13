"""
Cenário de otimização — entrada para o módulo de procurement_optimizer.

Define o contexto de uma cotação que será otimizada: todos os itens já
processados pelo MotorTributario e enriquecidos pela tax_intelligence.
"""
from dataclasses import dataclass

from apps.tax_intelligence.contratos import ItemParaAnalise


@dataclass
class CenarioOtimizacao:
    """
    Cenário de otimização de uma cotação.

    Entrada formal para o OtimizadorCotacao: agrupa todos os itens
    de uma cotação, já com seus custos tributários calculados e métricas
    de eficiência (score, IET) disponíveis.

    Campos:
        itens – lista de ItemParaAnalise contendo resultado tributário,
                identificadores de produto e fornecedor, e métricas
                de inteligência
    """
    itens: list[ItemParaAnalise]
