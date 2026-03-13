"""
Contratos de entrada e saída da Tax Intelligence Layer.

Estes dataclasses definem a interface entre o Tax Engine e os serviços
de inteligência de compras.

Separação de responsabilidades:
    Tax Engine       → calcula impacto tributário (ResultadoTributario)
    Tax Intelligence → transforma resultados em insights de compras

O caller (service/selector da camada de compras) é responsável por
mapear ResultadoCompleto + metadados de negócio → ItemParaAnalise.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from apps.tax_engine.domain.resultado_tributario import ResultadoTributario


# ── Entrada da camada de inteligência ────────────────────────────────────────

@dataclass
class ItemParaAnalise:
    """
    Unidade de entrada para os serviços de inteligência tributária.

    Agrega o resultado tributário do tax_engine com os identificadores
    de negócio necessários para agrupamento e ranking.

    Campos:
        item_id       – identificador do item de cotação
        produto_id    – define o grupo de comparação (mesmo produto, vários fornecedores)
        fornecedor_id – identifica o fornecedor para agrupamento no ranking
        resultado     – ResultadoTributario calculado pelo MotorTributario
        score         – score econômico relativo (0–100); pode ser None se não calculado
        iet           – Índice de Eficiência Tributária (0–100); pode ser None
    """
    item_id: int
    produto_id: int
    fornecedor_id: int
    resultado: ResultadoTributario
    score: Optional[Decimal] = None
    iet: Optional[Decimal] = None


# ── Saída: análise de economia ────────────────────────────────────────────────

@dataclass
class EconomiaProduto:
    """
    Economia tributária identificada para um produto específico.

    A economia é calculada comparando o melhor e o pior fornecedor
    para o mesmo produto dentro de uma cotação.

    Campos:
        produto_id        – identificador do produto analisado
        melhor_desembolso – menor CEE total encontrado (fornecedor mais eficiente)
        pior_desembolso   – maior CEE total encontrado (fornecedor menos eficiente)
        economia          – diferença: pior − melhor
        percentual        – economia / pior × 100 (quanto se economiza em relação
                            ao pior cenário)
    """
    produto_id: int
    melhor_desembolso: Decimal
    pior_desembolso: Decimal
    economia: Decimal
    percentual: Decimal


@dataclass
class ResumoEconomia:
    """
    Visão consolidada da economia tributária de uma cotação.

    Campos:
        economia_por_produto – detalhamento por produto (produtos com apenas
                               um fornecedor são excluídos; não há comparação)
        economia_total       – soma das economias identificadas por produto
        percentual_total     – economia_total / soma dos piores × 100
    """
    economia_por_produto: list[EconomiaProduto]
    economia_total: Decimal
    percentual_total: Decimal


# ── Saída: ranking de fornecedores ────────────────────────────────────────────

@dataclass
class FornecedorClassificado:
    """
    Posição de um fornecedor no ranking consolidado da cotação.

    O ranking agrega todos os itens do fornecedor para produzir
    métricas de desempenho global.

    Campos:
        fornecedor_id     – identificador do fornecedor
        posicao           – posição no ranking (1 = melhor)
        desembolso_total  – soma do CEE total de todos os itens do fornecedor
        score_medio       – média dos scores dos itens (None se não calculado)
        iet_medio         – média dos IETs dos itens (None se não calculado)
    """
    fornecedor_id: int
    posicao: int
    desembolso_total: Decimal
    score_medio: Optional[Decimal]
    iet_medio: Optional[Decimal]
