from collections import defaultdict
from decimal import Decimal

from ..models import ItemCotacao

# ── Defaults usados quando não há ParametrizacaoIET no banco ─────────────────
# Mantidos como constantes para retrocompatibilidade com testes unitários.
PESO_CREDITO  = Decimal("0.35")
PESO_CUSTO    = Decimal("0.45")
PESO_SELETIVO = Decimal("0.10")
PESO_REGIME   = Decimal("0.10")

FATOR_REGIME = {
    "lucro_real":      Decimal("1.0"),
    "lucro_presumido": Decimal("0.8"),
    "simples":         Decimal("0.4"),
    "mei":             Decimal("0.3"),
}


class IETService:

    @staticmethod
    def calcular_iet_item(
        item,
        melhor_desembolso_item: Decimal,
        params=None,
        ncm_incide_seletivo: bool = False,
    ) -> Decimal:
        """
        Calcula o IET (0–100) de um único item de cotação.
        Método puro — não acessa banco de dados.

        Parâmetros:
            item                  – objeto com atributos:
                                    credito_estimado, preco_unitario,
                                    desembolso_total, fornecedor.incidencia_seletivo,
                                    fornecedor.regime_tributario
            melhor_desembolso_item – menor desembolso_total do produto nesta cotação
            params                 – ParametrizacaoIET da empresa (opcional);
                                    se None, usa as constantes-padrão do módulo
            ncm_incide_seletivo   – True quando o NCM da empresa marca incide_seletivo
        """
        # ── Pesos e fatores: empresa ou defaults ──────────────────────────────
        if params is not None:
            peso_credito  = params.peso_credito
            peso_custo    = params.peso_custo
            peso_seletivo = params.peso_seletivo
            peso_regime   = params.peso_regime
            fator = params.fator_para_regime(item.fornecedor.regime_tributario)
        else:
            peso_credito  = PESO_CREDITO
            peso_custo    = PESO_CUSTO
            peso_seletivo = PESO_SELETIVO
            peso_regime   = PESO_REGIME
            fator = FATOR_REGIME.get(item.fornecedor.regime_tributario, Decimal("0.3"))

        credito    = item.credito_estimado or Decimal("0")
        preco      = item.preco_unitario   or Decimal("0")
        desembolso = item.desembolso_total or Decimal("0")

        score_credito = credito / preco if preco else Decimal("0")
        score_custo   = (
            melhor_desembolso_item / desembolso if desembolso else Decimal("0")
        )

        # Seletivo: penaliza se fornecedor OU NCM incide
        incide     = item.fornecedor.incidencia_seletivo or ncm_incide_seletivo
        penalidade = Decimal("1") if incide else Decimal("0")

        iet = (
            peso_credito  * score_credito
            + peso_custo  * score_custo
            - peso_seletivo * penalidade
            + peso_regime * fator
        ) * Decimal("100")

        iet = max(Decimal("0"), min(Decimal("100"), iet))
        return iet.quantize(Decimal("0.01"))

    @staticmethod
    def _calcular_iet_item_2(inr: Decimal, menor_inr: Decimal) -> Decimal:
        """
        IET 2.0 — pontuação pura baseada no INR (Imposto Não Recuperável).

        Lógica:
            Dentro de cada grupo-produto, o fornecedor com menor INR é a
            referência de eficiência tributária máxima.
            IET = 100 × (menor_inr / inr)

        Invariantes:
            - INR = 0 → custo tributário nulo → IET máximo (100)
            - Melhor fornecedor do produto → IET exatamente 100
            - Resultado clampado em [0, 100]
        """
        if inr == Decimal("0"):
            return Decimal("100.00")
        raw = (menor_inr / inr) * Decimal("100")
        return max(Decimal("0"), min(Decimal("100"), raw)).quantize(Decimal("0.01"))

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
                item.iet_item = IETService._calcular_iet_item_2(inr, menor_inr)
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
