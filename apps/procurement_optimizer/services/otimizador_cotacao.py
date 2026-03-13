"""
OtimizadorCotacao — implementa otimização greedy de cotação.

Algoritmo: para cada produto, escolhe o fornecedor com menor custo real (desembolso_total).
"""
from collections import defaultdict
from decimal import Decimal

from apps.procurement_optimizer.domain.cenario_otimizacao import CenarioOtimizacao
from apps.procurement_optimizer.domain.resultado_otimizacao import (
    ItemOtimizado,
    ResultadoOtimizacao,
)


class OtimizadorCotacao:
    """
    Otimizador de cotação com algoritmo greedy.

    Estratégia:
        Para cada produto (agrupado por produto_id), seleciona o item
        com menor desembolso_total. Ignora outras dimensões (score, IET)
        nesta versão — focado em puro custo real.

    Resultado:
        Uma cesta otimizada com um fornecedor por produto,
        minimizando o custo consolidado da cotação.

    Não acessa banco de dados. Trabalha exclusivamente com dados já
    calculados recebidos via CenarioOtimizacao.
    """

    @staticmethod
    def otimizar(cenario: CenarioOtimizacao) -> ResultadoOtimizacao:
        """
        Executa a otimização greedy da cotação.

        Algoritmo:
            1. Agrupa itens por produto_id
            2. Para cada produto, seleciona o item com min(desembolso_total)
            3. Calcula economia por produto (pior − selecionado)
            4. Retorna cesta otimizada com total consolidado

        Parâmetros:
            cenario – CenarioOtimizacao com todos os itens da cotação

        Retorna ResultadoOtimizacao com a cesta otimizada e economias.
        """
        if not cenario.itens:
            return ResultadoOtimizacao(
                itens_selecionados=[],
                desembolso_total=Decimal("0"),
                economias_por_produto={},
            )

        # Agrupar itens por produto
        grupos_por_produto: dict = defaultdict(list)
        for item in cenario.itens:
            grupos_por_produto[item.produto_id].append(item)

        itens_selecionados: list[ItemOtimizado] = []
        economias_por_produto: dict[int, Decimal] = {}
        desembolso_total = Decimal("0")

        # Para cada produto, selecionar o melhor (menor custo)
        for produto_id, items_do_produto in grupos_por_produto.items():
            # Encontrar o item com menor desembolso_total
            melhor_item = min(
                items_do_produto,
                key=lambda item: item.resultado.desembolso_total,
            )

            # Encontrar o pior item para calcular economia
            pior_item = max(
                items_do_produto,
                key=lambda item: item.resultado.desembolso_total,
            )

            # Registrar a seleção
            itens_selecionados.append(
                ItemOtimizado(
                    item_id=melhor_item.item_id,
                    produto_id=melhor_item.produto_id,
                    fornecedor_id=melhor_item.fornecedor_id,
                    desembolso_total=melhor_item.resultado.desembolso_total,
                )
            )

            # Calcular economia do produto
            economia = (
                pior_item.resultado.desembolso_total
                - melhor_item.resultado.desembolso_total
            )
            economias_por_produto[produto_id] = economia

            # Acumular desembolso total
            desembolso_total += melhor_item.resultado.desembolso_total

        return ResultadoOtimizacao(
            itens_selecionados=itens_selecionados,
            desembolso_total=desembolso_total,
            economias_por_produto=economias_por_produto,
        )
