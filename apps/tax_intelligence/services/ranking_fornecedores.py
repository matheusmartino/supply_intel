"""
RankingFornecedores — classifica fornecedores com base nos resultados
tributários calculados pelo Tax Engine.
"""
from collections import defaultdict
from decimal import Decimal
from typing import Optional

from apps.tax_intelligence.contratos import FornecedorClassificado, ItemParaAnalise


class RankingFornecedores:
    """
    Serviço de inteligência que classifica fornecedores a partir dos
    resultados tributários de uma cotação.

    Critérios de ranking disponíveis:
        por_custo   – ordena por desembolso_total crescente (menor custo real = melhor)
        por_score   – ordena por score_medio decrescente
        por_iet     – ordena por iet_medio decrescente (maior eficiência tributária = melhor)

    Lógica de agregação por fornecedor:
        desembolso_total = soma do CEE total de todos os itens do fornecedor
        score_medio      = média dos scores dos itens (ignora itens sem score)
        iet_medio        = média dos IETs dos itens (ignora itens sem IET)

    Não acessa banco de dados. Trabalha exclusivamente com os dados já
    calculados pelo MotorTributario e recebidos via ItemParaAnalise.
    """

    @staticmethod
    def rankear_por_custo(itens: list[ItemParaAnalise]) -> list[FornecedorClassificado]:
        """
        Classifica fornecedores pelo menor custo real total (desembolso_total).

        Posição 1 = fornecedor com menor custo consolidado.
        """
        agregados = RankingFornecedores._agregar_por_fornecedor(itens)
        ordenados = sorted(agregados.values(), key=lambda f: f.desembolso_total)
        return RankingFornecedores._atribuir_posicoes(ordenados)

    @staticmethod
    def rankear_por_score(itens: list[ItemParaAnalise]) -> list[FornecedorClassificado]:
        """
        Classifica fornecedores pelo maior score econômico médio.

        Posição 1 = fornecedor com maior score_medio.
        Fornecedores sem score são posicionados ao final.
        """
        agregados = RankingFornecedores._agregar_por_fornecedor(itens)
        ordenados = sorted(
            agregados.values(),
            key=lambda f: f.score_medio if f.score_medio is not None else Decimal("-1"),
            reverse=True,
        )
        return RankingFornecedores._atribuir_posicoes(ordenados)

    @staticmethod
    def rankear_por_iet(itens: list[ItemParaAnalise]) -> list[FornecedorClassificado]:
        """
        Classifica fornecedores pelo maior IET médio.

        Posição 1 = fornecedor com maior eficiência tributária média.
        Fornecedores sem IET são posicionados ao final.
        """
        agregados = RankingFornecedores._agregar_por_fornecedor(itens)
        ordenados = sorted(
            agregados.values(),
            key=lambda f: f.iet_medio if f.iet_medio is not None else Decimal("-1"),
            reverse=True,
        )
        return RankingFornecedores._atribuir_posicoes(ordenados)

    # ── Internos ──────────────────────────────────────────────────────────────

    @staticmethod
    def _agregar_por_fornecedor(
        itens: list[ItemParaAnalise],
    ) -> dict[int, FornecedorClassificado]:
        """
        Agrega todos os itens por fornecedor, somando desembolsos e
        calculando médias de score e IET.
        """
        desembolhos: dict[int, Decimal]        = defaultdict(Decimal)
        scores:      dict[int, list[Decimal]]  = defaultdict(list)
        iets:        dict[int, list[Decimal]]  = defaultdict(list)

        for item in itens:
            fid = item.fornecedor_id
            desembolhos[fid] += item.resultado.desembolso_total
            if item.score is not None:
                scores[fid].append(item.score)
            if item.iet is not None:
                iets[fid].append(item.iet)

        agregados: dict[int, FornecedorClassificado] = {}
        for fid, desembolso_total in desembolhos.items():
            score_medio = _media(scores[fid])
            iet_medio   = _media(iets[fid])
            agregados[fid] = FornecedorClassificado(
                fornecedor_id=fid,
                posicao=0,  # atribuído em _atribuir_posicoes
                desembolso_total=desembolso_total,
                score_medio=score_medio,
                iet_medio=iet_medio,
            )

        return agregados

    @staticmethod
    def _atribuir_posicoes(
        ordenados: list[FornecedorClassificado],
    ) -> list[FornecedorClassificado]:
        for posicao, fornecedor in enumerate(ordenados, start=1):
            fornecedor.posicao = posicao
        return ordenados


def _media(valores: list[Decimal]) -> Optional[Decimal]:
    """Retorna a média de uma lista de Decimals, ou None se vazia."""
    if not valores:
        return None
    return (sum(valores) / len(valores)).quantize(Decimal("0.01"))
