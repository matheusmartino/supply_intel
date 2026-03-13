from collections import defaultdict
from decimal import Decimal

from ..models import ItemCotacao
from apps.tax_engine.services.calculadora_iet import (
    FATOR_REGIME,
    PESO_CREDITO,
    PESO_CUSTO,
    PESO_REGIME,
    PESO_SELETIVO,
    calcular_iet_item,
    calcular_iet_por_inr,
)

# Re-exporta constantes para manter compatibilidade com testes existentes
__all__ = [
    "FATOR_REGIME",
    "PESO_CREDITO",
    "PESO_CUSTO",
    "PESO_REGIME",
    "PESO_SELETIVO",
    "IETService",
]


class IETService:

    @staticmethod
    def calcular_iet_item(
        item,
        melhor_desembolso_item: Decimal,
        params=None,
        ncm_incide_seletivo: bool = False,
    ) -> Decimal:
        """
        IET 1.0 — cálculo ponderado por credito, custo, seletivo e regime.
        Delega para tax_engine.calculadora_iet.calcular_iet_item().
        """
        return calcular_iet_item(
            item,
            melhor_desembolso_item,
            params=params,
            ncm_incide_seletivo=ncm_incide_seletivo,
        )

    @staticmethod
    def _calcular_iet_item_2(inr: Decimal, menor_inr: Decimal) -> Decimal:
        """
        IET 2.0 — pontuação pura baseada no INR.
        Delega para tax_engine.calculadora_iet.calcular_iet_por_inr().
        """
        return calcular_iet_por_inr(inr, menor_inr)

    @staticmethod
    def calcular_iet_cotacao(cotacao) -> None:
        """
        IET 2.0: calcula e persiste iet_item para todos os itens processados,
        usando a fórmula pura baseada em INR (sem pesos, sem regime, sem seletivo).

        Fórmula: IET = 100 × (menor INR do produto / INR do fornecedor)
        INR = 0 → IET = 100 (custo tributário nulo é o melhor cenário).
        """
        itens = list(
            ItemCotacao.objects
            .filter(
                cotacao=cotacao,
                desembolso_total__isnull=False,
            )
            .select_related("produto")
        )

        if not itens:
            return

        por_produto: dict = defaultdict(list)
        for item in itens:
            por_produto[item.produto_id].append(item)

        for items_produto in por_produto.values():
            menor_inr = min(
                (item.imposto_nao_recuperavel or Decimal("0"))
                for item in items_produto
            )
            for item in items_produto:
                inr = item.imposto_nao_recuperavel or Decimal("0")
                item.iet_item = calcular_iet_por_inr(inr, menor_inr)
                item.save(update_fields=["iet_item"])

    @staticmethod
    def atualizar_iet_historico(fornecedor, empresa) -> None:
        """
        Recalcula iet_historico do fornecedor usando média ponderada por
        CEE (desembolso_unitario) dos itens das últimas 10 cotações distintas.

        Peso = CEE (custo econômico efetivo unitário) em vez do desembolso_total,
        pois o IET 2.0 é uma métrica unitária — ponderar pela quantidade distorceria
        fornecedores que vencem itens com volume muito alto.
        """
        itens = list(
            ItemCotacao.objects
            .filter(
                fornecedor=fornecedor,
                cotacao__empresa=empresa,
                iet_item__isnull=False,
            )
            .select_related("cotacao")
            .order_by("-cotacao__created_at")
        )

        if not itens:
            return

        cotacao_ids_top10: list = []
        seen: set = set()
        for item in itens:
            if item.cotacao_id not in seen:
                seen.add(item.cotacao_id)
                cotacao_ids_top10.append(item.cotacao_id)
                if len(cotacao_ids_top10) >= 10:
                    break

        cotacao_ids_set = set(cotacao_ids_top10)
        itens_filtrados = [i for i in itens if i.cotacao_id in cotacao_ids_set]

        soma_ponderada = Decimal("0")
        soma_peso      = Decimal("0")
        for item in itens_filtrados:
            cee = item.desembolso_unitario or Decimal("0")
            if cee > 0:
                soma_ponderada += item.iet_item * cee
                soma_peso      += cee

        if soma_peso == 0:
            return

        fornecedor.iet_historico = (soma_ponderada / soma_peso).quantize(Decimal("0.01"))
        fornecedor.save(update_fields=["iet_historico"])
