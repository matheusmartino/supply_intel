"""
DashboardSelector — camada de leitura/agregação para o dashboard executivo.

Responsabilidades:
  - Todas as queries filtradas por empresa (multi-tenant obrigatório)
  - Nunca usar .all() global
  - Sem lógica de negócio: apenas consulta e agrupamento
  - Cálculos de agregação simples feitos em Python para clareza e portabilidade
  - Métodos de chart retornam {"labels": list[str], "values": list[float]}
    para ser serializados diretamente com json_script e consumidos pelo Chart.js
"""
from collections import defaultdict
from decimal import Decimal

from django.db.models import Avg, Count, Max, Min

from ..models import Cotacao, ItemCotacao


class DashboardSelector:

    # ------------------------------------------------------------------
    # KPIs de resumo
    # ------------------------------------------------------------------

    @staticmethod
    def get_resumo_empresa(empresa) -> dict:
        """
        Retorna 4 indicadores estratégicos para a empresa logada:

        - total_cotacoes         : número de cotações registradas
        - total_itens            : itens com cálculo financeiro realizado
        - economia_potencial_total : soma das economias por grupo (cotacao × produto)
        - economia_media_por_cotacao : média das economias sobre cotações com comparação real
        """
        # 1) Total de cotações (processadas ou não)
        total_cotacoes = Cotacao.objects.filter(empresa=empresa).count()

        # 2) Total de itens com desembolso calculado
        total_itens = ItemCotacao.objects.filter(
            cotacao__empresa=empresa,
            desembolso_total__isnull=False,
        ).count()

        # 3) Economia potencial:
        #    Para cada par (cotacao, produto), economia = max(desembolso_total) - min(desembolso_total)
        #    Isso representa o quanto pode ser economizado escolhendo o melhor fornecedor.
        itens_vals = list(
            ItemCotacao.objects
            .filter(cotacao__empresa=empresa, desembolso_total__isnull=False)
            .values("cotacao_id", "produto_id", "desembolso_total")
        )

        # Agrupa por (cotacao, produto) em Python — evita ORM aninhado e é mais legível
        grupos: dict = defaultdict(list)
        for item in itens_vals:
            grupos[(item["cotacao_id"], item["produto_id"])].append(
                item["desembolso_total"]
            )

        cotacoes_com_economia: set = set()
        economia_total = Decimal("0")

        for (cotacao_id, _), valores in grupos.items():
            # Só há economia potencial quando há pelo menos 2 fornecedores para comparar
            if len(valores) > 1:
                economia_total += max(valores) - min(valores)
                cotacoes_com_economia.add(cotacao_id)

        # 4) Economia média por cotação (somente cotações que têm comparação real)
        n_cotacoes = len(cotacoes_com_economia)
        economia_media = (economia_total / n_cotacoes) if n_cotacoes > 0 else Decimal("0")

        return {
            "total_cotacoes": total_cotacoes,
            "total_itens": total_itens,
            "economia_potencial_total": economia_total,
            "economia_media_por_cotacao": economia_media,
        }

    # ------------------------------------------------------------------
    # Ranking de fornecedores
    # ------------------------------------------------------------------

    @staticmethod
    def get_ranking_fornecedores(empresa) -> list:
        """
        Fornecedores da empresa ordenados por média de score (decrescente).

        Um score alto indica que o fornecedor frequentemente apresenta o
        menor desembolso total dentro das cotações onde participa.

        Retorna lista de dicts com:
          fornecedor_id, fornecedor__razao_social, media_score, total_itens
        """
        ranking = (
            ItemCotacao.objects
            .filter(cotacao__empresa=empresa, score__isnull=False)
            .values("fornecedor_id", "fornecedor__razao_social")
            .annotate(
                media_score=Avg("score"),
                total_itens=Count("id"),
            )
            .order_by("-media_score")
        )
        return list(ranking)

    # ------------------------------------------------------------------
    # Produtos com maior variação de eficiência
    # ------------------------------------------------------------------

    @staticmethod
    def get_top_produtos_variacao(empresa, top_n: int = 10) -> list:
        """
        Produtos com maior diferença entre o pior e melhor desembolso total
        registrado entre todos os fornecedores e cotações da empresa.

        Uma variação alta indica que vale a pena negociar mais agressivamente
        esse produto, pois o diferencial entre fornecedores é grande.

        Retorna lista de dicts com:
          produto_id, produto__descricao, produto__codigo_erp,
          max_desembolso, min_desembolso, variacao, total_cotacoes
        """
        grupos = (
            ItemCotacao.objects
            .filter(cotacao__empresa=empresa, desembolso_total__isnull=False)
            .values("produto_id", "produto__descricao", "produto__codigo_erp")
            .annotate(
                max_desembolso=Max("desembolso_total"),
                min_desembolso=Min("desembolso_total"),
                total_cotacoes=Count("cotacao", distinct=True),
            )
        )

        # Calcula variação em Python e filtra somente produtos com comparação real
        resultado = []
        for g in grupos:
            variacao = g["max_desembolso"] - g["min_desembolso"]
            if variacao > 0:
                resultado.append({
                    "produto_id": g["produto_id"],
                    "produto__descricao": g["produto__descricao"],
                    "produto__codigo_erp": g["produto__codigo_erp"],
                    "max_desembolso": g["max_desembolso"],
                    "min_desembolso": g["min_desembolso"],
                    "variacao": variacao,
                    "total_cotacoes": g["total_cotacoes"],
                })

        resultado.sort(key=lambda x: x["variacao"], reverse=True)
        return resultado[:top_n]

    # ------------------------------------------------------------------
    # Dados para Chart.js — Bar: Economia por Cotação
    # ------------------------------------------------------------------

    @staticmethod
    def get_economia_por_cotacao(empresa) -> dict:
        """
        Retorna economia potencial de cada cotação (apenas cotações com
        comparação real entre fornecedores, ou seja, economia > 0).

        Formato: {"labels": [str, ...], "values": [float, ...]}
        Ordenado por data_cotacao crescente para o eixo temporal do bar chart.

        values são float para serialização direta via json_script → Chart.js.
        """
        itens_vals = list(
            ItemCotacao.objects
            .filter(cotacao__empresa=empresa, desembolso_total__isnull=False)
            .values(
                "cotacao_id",
                "cotacao__descricao",
                "cotacao__data_cotacao",
                "produto_id",
                "desembolso_total",
            )
        )

        # Metadados de cada cotação
        cotacao_info: dict = {}
        grupos: dict = defaultdict(list)

        for item in itens_vals:
            cid = item["cotacao_id"]
            if cid not in cotacao_info:
                cotacao_info[cid] = {
                    "label": item["cotacao__descricao"],
                    "date": item["cotacao__data_cotacao"],
                }
            grupos[(cid, item["produto_id"])].append(item["desembolso_total"])

        # Soma de economia por cotação
        economia_por_cot: dict = defaultdict(float)
        for (cid, _), valores in grupos.items():
            if len(valores) > 1:
                economia_por_cot[cid] += float(max(valores) - min(valores))

        # Apenas cotações com economia real, ordenadas por data
        cotacoes_com_economia = [
            (cid, info)
            for cid, info in cotacao_info.items()
            if economia_por_cot[cid] > 0
        ]
        cotacoes_com_economia.sort(key=lambda x: x[1]["date"])

        return {
            "labels": [info["label"] for _, info in cotacoes_com_economia],
            "values": [round(economia_por_cot[cid], 2) for cid, _ in cotacoes_com_economia],
        }

    # ------------------------------------------------------------------
    # Dados para Chart.js — Horizontal bar: Ranking de fornecedores
    # ------------------------------------------------------------------

    @staticmethod
    def get_ranking_fornecedores_chart(empresa, top_n: int = 10) -> dict:
        """
        Score médio dos top_n fornecedores da empresa, pronto para
        o gráfico horizontal bar do Chart.js.

        A lista é ordenada do menor para o maior score para que, com
        indexAxis: 'y', o melhor apareça no topo do gráfico.

        Formato: {"labels": [str, ...], "values": [float, ...]}
        """
        ranking = list(
            ItemCotacao.objects
            .filter(cotacao__empresa=empresa, score__isnull=False)
            .values("fornecedor__razao_social")
            .annotate(media_score=Avg("score"))
            .order_by("-media_score")
            [:top_n]
        )

        # Inverte para Chart.js renderizar o melhor no topo (indexAxis: 'y')
        ranking.reverse()

        return {
            "labels": [r["fornecedor__razao_social"] for r in ranking],
            "values": [round(float(r["media_score"]), 2) for r in ranking],
        }

    # ------------------------------------------------------------------
    # Dados para Chart.js — Line: Evolução temporal (acumulada)
    # ------------------------------------------------------------------

    @staticmethod
    def get_evolucao_economia(empresa) -> dict:
        """
        Economia potencial acumulada ao longo do tempo (uma entrada por cotação,
        ordenada por data_cotacao), exibida como line chart.

        O valor em cada ponto representa o total acumulado até aquela cotação,
        permitindo visualizar a evolução da economia capturada ao longo dos processos.

        Formato: {"labels": [str, ...], "values": [float, ...]}
        """
        base = DashboardSelector.get_economia_por_cotacao(empresa)

        # Soma acumulada (running total)
        acumulado = []
        total = 0.0
        for v in base["values"]:
            total += v
            acumulado.append(round(total, 2))

        return {
            "labels": base["labels"],
            "values": acumulado,
        }
