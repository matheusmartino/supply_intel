"""
AnalisadorEconomia — identifica e quantifica a economia tributária potencial
em uma cotação comparando fornecedores para o mesmo produto.
"""
from collections import defaultdict
from decimal import Decimal

from apps.tax_intelligence.contratos import (
    EconomiaProduto,
    ItemParaAnalise,
    ResumoEconomia,
)


class AnalisadorEconomia:
    """
    Serviço de inteligência que identifica a economia tributária potencial
    de uma cotação.

    Lógica central:
        Para cada produto com mais de um fornecedor, compara o melhor e o
        pior CEE (desembolso_total). A diferença é a economia potencial.

        economia_produto = pior_desembolso − melhor_desembolso
        economia_total   = Σ economia_produto
        percentual_total = economia_total / Σ pior_desembolso × 100

    Não acessa banco de dados. Trabalha exclusivamente com os dados já
    calculados pelo MotorTributario e recebidos via ItemParaAnalise.
    """

    @staticmethod
    def analisar(itens: list[ItemParaAnalise]) -> ResumoEconomia:
        """
        Analisa a economia tributária potencial do conjunto de itens.

        Produtos com apenas um fornecedor são ignorados — sem comparação,
        não há economia identificável.

        Parâmetros:
            itens – lista de ItemParaAnalise já processados pelo MotorTributario

        Retorna ResumoEconomia com detalhamento por produto e totais consolidados.
        """
        if not itens:
            return ResumoEconomia(
                economia_por_produto=[],
                economia_total=Decimal("0"),
                percentual_total=Decimal("0"),
            )

        # Agrupar desembolsos por produto
        grupos: dict[int, list[Decimal]] = defaultdict(list)
        for item in itens:
            grupos[item.produto_id].append(item.resultado.desembolso_total)

        economia_por_produto: list[EconomiaProduto] = []
        soma_piores = Decimal("0")
        soma_economia = Decimal("0")

        for produto_id, desembolhos in grupos.items():
            if len(desembolhos) < 2:
                # Produto com único fornecedor: sem comparação possível
                continue

            melhor = min(desembolhos)
            pior   = max(desembolhos)
            economia = pior - melhor
            percentual = (economia / pior * Decimal("100")) if pior else Decimal("0")

            economia_por_produto.append(EconomiaProduto(
                produto_id=produto_id,
                melhor_desembolso=melhor,
                pior_desembolso=pior,
                economia=economia,
                percentual=percentual.quantize(Decimal("0.01")),
            ))

            soma_piores   += pior
            soma_economia += economia

        percentual_total = (
            (soma_economia / soma_piores * Decimal("100")).quantize(Decimal("0.01"))
            if soma_piores
            else Decimal("0")
        )

        return ResumoEconomia(
            economia_por_produto=economia_por_produto,
            economia_total=soma_economia,
            percentual_total=percentual_total,
        )

    @staticmethod
    def produto_com_maior_economia(resumo: ResumoEconomia) -> EconomiaProduto | None:
        """
        Retorna o produto com maior economia absoluta identificada.
        Útil para destacar o item de maior impacto na tomada de decisão.
        """
        if not resumo.economia_por_produto:
            return None
        return max(resumo.economia_por_produto, key=lambda ep: ep.economia)
