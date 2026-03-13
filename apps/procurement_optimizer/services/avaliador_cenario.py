"""
AvaliadorCenario — avalia o impacto da otimização em cima de fornecedores,
economia total e percentual.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from apps.procurement_optimizer.domain.cenario_otimizacao import CenarioOtimizacao
from apps.procurement_optimizer.domain.resultado_otimizacao import ResultadoOtimizacao


@dataclass
class ImpactoFornecedor:
    """
    Impacto da otimização em um fornecedor específico.

    Permite avaliar quais fornecedores ganham itens na otimização
    e quais perdem para concorrentes.

    Campos:
        fornecedor_id         – identificador do fornecedor
        itens_ganhos          – quantidade de itens selecionados na cesta otimizada
        itens_perdidos        – quantidade de itens perdidos para concorrentes
        desembolso_ganho      – soma do custo dos itens ganhos
        desembolso_perdido    – soma do custo dos itens perdidos
    """
    fornecedor_id: int
    itens_ganhos: int
    itens_perdidos: int
    desembolso_ganho: Decimal
    desembolso_perdido: Decimal


@dataclass
class AvaliacaoCenario:
    """
    Avaliação completa do cenário otimizado.

    Agrega o resultado da otimização com a análise de impacto
    econômico e distribuição entre fornecedores.

    Campos:
        resultado_otimizacao      – cesta otimizada e economias por produto
        economia_total            – soma das economias de todos os produtos
        percentual_economia       – economia_total / desembolso_pior * 100
        impactos_por_fornecedor   – análise do impacto em cada fornecedor
    """
    resultado_otimizacao: ResultadoOtimizacao
    economia_total: Decimal
    percentual_economia: Decimal
    impactos_por_fornecedor: list[ImpactoFornecedor]


class AvaliadorCenario:
    """
    Avaliador de cenário de otimização.

    Calcula a economia total realizada, percentual de economia e o impacto
    em cada fornecedor — quantos itens ganhou, quantos perdeu e em valores.

    Não acessa banco de dados. Trabalha exclusivamente com dados recebidos
    via CenarioOtimizacao e ResultadoOtimizacao.
    """

    @staticmethod
    def avaliar(
        cenario: CenarioOtimizacao,
        resultado: ResultadoOtimizacao,
    ) -> AvaliacaoCenario:
        """
        Avalia o impacto da otimização no contexto da cotação.

        Calcula:
            1. Economia total (soma de economias_por_produto)
            2. Percentual de economia (economia_total / desembolso_pior)
            3. Impacto por fornecedor (itens ganhos/perdidos)

        Parâmetros:
            cenario  – CenarioOtimizacao com todos os itens originais
            resultado – ResultadoOtimizacao da otimização

        Retorna AvaliacaoCenario com análise consolidada.
        """
        # Economia total: soma de todas as economias por produto
        economia_total = sum(resultado.economias_por_produto.values())

        # Desembolso do pior cenário: para cada produto, seleciona o pior item
        grupos_por_produto = defaultdict(list)
        for item in cenario.itens:
            grupos_por_produto[item.produto_id].append(item)

        desembolso_pior = Decimal("0")
        for items_do_produto in grupos_por_produto.values():
            pior_item = max(
                items_do_produto,
                key=lambda item: item.resultado.desembolso_total,
            )
            desembolso_pior += pior_item.resultado.desembolso_total

        # Percentual de economia
        percentual_economia = (
            (economia_total / desembolso_pior * Decimal("100")).quantize(
                Decimal("0.01")
            )
            if desembolso_pior
            else Decimal("0")
        )

        # Impacto por fornecedor
        impactos = _calcular_impactos(cenario, resultado)

        return AvaliacaoCenario(
            resultado_otimizacao=resultado,
            economia_total=economia_total,
            percentual_economia=percentual_economia,
            impactos_por_fornecedor=impactos,
        )


def _calcular_impactos(
    cenario: CenarioOtimizacao,
    resultado: ResultadoOtimizacao,
) -> list[ImpactoFornecedor]:
    """
    Calcula o impacto da otimização para cada fornecedor envolvido.

    Itens ganhos: aparecem em resultado.itens_selecionados
    Itens perdidos: estão em cenario.itens mas NÃO em resultado.itens_selecionados
    """
    # Conjunto de fornecedores que aparecem em cenario
    fornecedores_envolvidos = {item.fornecedor_id for item in cenario.itens}

    # Conjunto de item_ids selecionados (para quick lookup)
    item_ids_selecionados = {item.item_id for item in resultado.itens_selecionados}

    # Mapa {fornecedor_id -> items originais}
    items_por_fornecedor = defaultdict(list)
    for item in cenario.itens:
        items_por_fornecedor[item.fornecedor_id].append(item)

    # Mapa {fornecedor_id -> items selecionados}
    items_selecionados_por_fornecedor = defaultdict(list)
    for item in resultado.itens_selecionados:
        items_selecionados_por_fornecedor[item.fornecedor_id].append(item)

    impactos: list[ImpactoFornecedor] = []

    for fornecedor_id in fornecedores_envolvidos:
        items_ganhos = items_selecionados_por_fornecedor[fornecedor_id]
        items_originais = items_por_fornecedor[fornecedor_id]

        # Itens perdidos: items_originais que NÃO estão em items_ganhos
        items_perdidos = [
            item
            for item in items_originais
            if item.item_id not in item_ids_selecionados
        ]

        desembolso_ganho = sum(
            item.desembolso_total for item in items_ganhos
        )
        desembolso_perdido = sum(
            item.resultado.desembolso_total for item in items_perdidos
        )

        impactos.append(
            ImpactoFornecedor(
                fornecedor_id=fornecedor_id,
                itens_ganhos=len(items_ganhos),
                itens_perdidos=len(items_perdidos),
                desembolso_ganho=desembolso_ganho,
                desembolso_perdido=desembolso_perdido,
            )
        )

    # Ordenar por itens_ganhos DESC (fornecedores vencedores primeiro)
    impactos.sort(key=lambda i: i.itens_ganhos, reverse=True)

    return impactos
