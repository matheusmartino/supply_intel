"""
Resultado da otimização — saída do OtimizadorCotacao.

Define os artefatos produzidos pela otimização greedy de cotação.
"""
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class ItemOtimizado:
    """
    Item selecionado na cesta otimizada.

    Representa uma escolha de compra após a otimização greedy:
    para cada produto, o fornecedor escolhido com menor desembolso.

    Campos:
        item_id           – identificador do item selecionado
        produto_id        – produto do item
        fornecedor_id     – fornecedor escolhido
        desembolso_total  – custo real (CEE × quantidade) do item escolhido
    """
    item_id: int
    produto_id: int
    fornecedor_id: int
    desembolso_total: Decimal


@dataclass
class ResultadoOtimizacao:
    """
    Resultado consolidado da otimização greedy.

    Fórmula aplicada:
        Para cada produto, seleciona o item com menor desembolso_total.

    Campos:
        itens_selecionados      – lista de itens escolhidos
        desembolso_total        – soma do desembolso de todos os itens selecionados
        economias_por_produto   – dict {produto_id: economia}
                                  economia = pior_desembolso − selecionado_desembolso
    """
    itens_selecionados: list[ItemOtimizado]
    desembolso_total: Decimal
    economias_por_produto: dict[int, Decimal]
