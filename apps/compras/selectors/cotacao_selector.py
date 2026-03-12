"""
CotacaoSelector — agrega e consolida os dados de uma cotação específica
para a tela de detalhamento estratégico.

Responsabilidades:
  - Queries sempre filtradas por empresa (multi-tenant obrigatório)
  - Toda lógica de agrupamento e cálculo fica aqui — view só orquestra
  - Sem ORM na view, sem regra de negócio no model
  - Não altera MotorFinanceiro nem ScoreService

Métodos públicos:
──────────────────────────────────────────────────────────────────────────

get_inteligencia_tributaria(cotacao, empresa) → dict | None
  Retorno:
  {
    "consolidado": {
        "total_preco_base": Decimal,
        "total_imposto_nao_recuperavel": Decimal,
        "total_credito_estimado": Decimal,
        "economia_total": Decimal,
        "economia_tributaria_total": Decimal,
        "percentual_tributario_global": Decimal   # 0-100
    },
    "produtos": [
        {
            "produto": str,
            "codigo_erp": str,
            "preco_base_total": Decimal,
            "imposto_nao_recuperavel_total": Decimal,
            "credito_total": Decimal,
            "economia_total_produto": Decimal,
            "economia_tributaria_produto": Decimal,
            "percentual_tributario": Decimal       # 0-100
        }
    ]                                              # ordenado por economia_total_produto desc
  } | None                                         # None se cotação não processada

──────────────────────────────────────────────────────────────────────────

get_consolidacao_geral(cotacao, empresa) → dict | None
  Retorno:
  {
    "fornecedor_vencedor": {
        "nome": str,
        "total_desembolso": Decimal,
        "score_medio": Decimal,
        "vitorias": int
    } | None,
    "ranking_fornecedores": [
        {
            "nome": str,
            "total_desembolso": Decimal,
            "score_medio": Decimal,
            "vitorias": int,
            "melhor": bool
        }
    ],                          # ordenado por total_desembolso asc
    "economia_total": Decimal,
    "economia_percentual": Decimal   # 0-100
  } | None                           # None se cotação não processada

──────────────────────────────────────────────────────────────────────────

get_resumo_cotacao(cotacao, empresa) → dict
  Retorno (usado exclusivamente para o accordion de produtos):
  {
    "resumo_executivo": {...} | None,
    "ranking_fornecedores": [...],
    "produtos": [
        {
            "produto": str,
            "codigo_erp": str,
            "economia": Decimal,
            "itens": list[ItemCotacao]  # ordenado por desembolso_total asc
        }
    ]                                   # ordenado por economia desc
  }
"""
from collections import defaultdict
from decimal import Decimal

from ..models import ItemCotacao


class CotacaoSelector:

    # ------------------------------------------------------------------
    # Inteligência tributária — impacto fiscal por produto e consolidado
    # ------------------------------------------------------------------

    @staticmethod
    def get_inteligencia_tributaria(cotacao, empresa) -> dict | None:
        """
        Retorna a análise de inteligência tributária da cotação.

        Para cada produto, usa o melhor fornecedor (menor desembolso_total)
        como cenário de compra ótimo e computa:
          - preco_base_total, credito_total, imposto_nao_recuperavel_total
          - economia_tributaria: diferença de imposto_nao_recuperavel entre
            o pior e o melhor fornecedor do produto
          - percentual_tributario: fatia da economia total explicada pelo fisco

        Consolida os mesmos campos no nível da cotação e calcula o insight
        global de eficiência tributária.

        Retorna None se a cotação não tiver itens processados.
        """
        # ── 1) Itens processados, filtrados por empresa (multi-tenant) ────
        itens = list(
            ItemCotacao.objects
            .filter(
                cotacao=cotacao,
                cotacao__empresa=empresa,
                desembolso_total__isnull=False,
            )
            .select_related("produto")
        )

        if not itens:
            return None

        # ── 2) Agrupar por produto ─────────────────────────────────────────
        por_produto: dict = defaultdict(list)
        for item in itens:
            por_produto[item.produto_id].append(item)

        # Acumuladores consolidados
        total_preco_base = Decimal("0")
        total_imposto_nao_recuperavel = Decimal("0")
        total_credito_estimado = Decimal("0")
        economia_total = Decimal("0")
        economia_tributaria_total = Decimal("0")

        produtos_lista = []

        for items_produto in por_produto.values():
            items_produto.sort(key=lambda x: x.desembolso_total)
            melhor = items_produto[0]
            pior = items_produto[-1]

            # Métricas do melhor fornecedor (cenário ótimo de compra)
            q_melhor = melhor.quantidade
            preco_base_total = melhor.preco_unitario * q_melhor
            imp_nao_rec_total = (melhor.imposto_nao_recuperavel or Decimal("0")) * q_melhor
            credito_total = (melhor.credito_estimado or Decimal("0")) * q_melhor

            economia_produto = pior.desembolso_total - melhor.desembolso_total

            # Economia tributária: quanto a mais o pior fornecedor cobra em
            # imposto não recuperável em relação ao melhor
            imp_pior = (pior.imposto_nao_recuperavel or Decimal("0")) * pior.quantidade
            imp_melhor = (melhor.imposto_nao_recuperavel or Decimal("0")) * melhor.quantidade
            economia_tributaria_produto = max(imp_pior - imp_melhor, Decimal("0"))

            percentual_tributario = Decimal("0")
            if economia_produto > 0:
                percentual_tributario = (
                    (economia_tributaria_produto / economia_produto) * Decimal("100")
                ).quantize(Decimal("0.1"))

            # Acumula no consolidado
            total_preco_base += preco_base_total
            total_imposto_nao_recuperavel += imp_nao_rec_total
            total_credito_estimado += credito_total
            economia_total += economia_produto
            economia_tributaria_total += economia_tributaria_produto

            produtos_lista.append({
                "produto": melhor.produto.descricao,
                "codigo_erp": melhor.produto.codigo_erp,
                "preco_base_total": preco_base_total,
                "imposto_nao_recuperavel_total": imp_nao_rec_total,
                "credito_total": credito_total,
                "economia_total_produto": economia_produto,
                "economia_tributaria_produto": economia_tributaria_produto,
                "percentual_tributario": percentual_tributario,
            })

        # Produtos com maior economia potencial aparecem primeiro
        produtos_lista.sort(key=lambda x: x["economia_total_produto"], reverse=True)

        # ── 3) Percentual tributário global ───────────────────────────────
        percentual_tributario_global = Decimal("0")
        if economia_total > 0:
            percentual_tributario_global = (
                (economia_tributaria_total / economia_total) * Decimal("100")
            ).quantize(Decimal("0.1"))

        return {
            "consolidado": {
                "total_preco_base": total_preco_base,
                "total_imposto_nao_recuperavel": total_imposto_nao_recuperavel,
                "total_credito_estimado": total_credito_estimado,
                "economia_total": economia_total,
                "economia_tributaria_total": economia_tributaria_total,
                "percentual_tributario_global": percentual_tributario_global,
            },
            "produtos": produtos_lista,
        }

    # ------------------------------------------------------------------
    # Consolidação geral — card executivo + ranking por total_desembolso
    # ------------------------------------------------------------------

    @staticmethod
    def get_consolidacao_geral(cotacao, empresa) -> dict | None:
        """
        Retorna a consolidação estratégica da cotação:
        vencedor geral (menor total_desembolso), ranking de fornecedores
        e economia potencial total.

        Query independente de get_resumo_cotacao — só carrega
        select_related("fornecedor"), sem dados de produto.

        Retorna None se a cotação não tiver itens processados.
        """
        # ── 1) Itens processados, filtrados por empresa (multi-tenant) ────
        itens = list(
            ItemCotacao.objects
            .filter(
                cotacao=cotacao,
                cotacao__empresa=empresa,
                desembolso_total__isnull=False,
            )
            .select_related("fornecedor")
        )

        if not itens:
            return None

        # ── 2) Agrupar por produto para economia e vitórias ───────────────
        # produto_id → [ItemCotacao, ...]
        por_produto: dict = defaultdict(list)
        for item in itens:
            por_produto[item.produto_id].append(item)

        vitorias: dict = defaultdict(int)   # fornecedor_id → contagem
        economia_total = Decimal("0")
        soma_piores = Decimal("0")          # Σ max(desembolso) por produto

        for items_prod in por_produto.values():
            items_prod.sort(key=lambda x: x.desembolso_total)
            # Vencedor deste produto = fornecedor com menor desembolso
            vitorias[items_prod[0].fornecedor_id] += 1
            economia_total += items_prod[-1].desembolso_total - items_prod[0].desembolso_total
            soma_piores += items_prod[-1].desembolso_total

        # ── 3) Agrupar por fornecedor → total_desembolso + score_medio + iet ─
        # iet_cee_pairs: lista de (iet_item, desembolso_unitario) para média ponderada por CEE
        por_fornecedor: dict = defaultdict(lambda: {
            "nome": "",
            "total_desembolso": Decimal("0"),
            "scores": [],
            "iet_cee_pairs": [],
        })
        for item in itens:
            fid = item.fornecedor_id
            por_fornecedor[fid]["nome"] = item.fornecedor.razao_social
            por_fornecedor[fid]["total_desembolso"] += item.desembolso_total
            if item.score is not None:
                por_fornecedor[fid]["scores"].append(item.score)
            if item.iet_item is not None and item.desembolso_unitario is not None:
                por_fornecedor[fid]["iet_cee_pairs"].append(
                    (item.iet_item, item.desembolso_unitario)
                )

        # ── 4) Construir ranking (total_desembolso crescente) ─────────────
        ranking = []
        for fid, dados in por_fornecedor.items():
            scores = dados["scores"]
            score_medio = sum(scores) / len(scores) if scores else Decimal("0")
            pairs = dados["iet_cee_pairs"]
            if pairs:
                soma_iet_cee = sum(iet * cee for iet, cee in pairs)
                soma_cee = sum(cee for _, cee in pairs)
                iet_medio = soma_iet_cee / soma_cee if soma_cee > 0 else None
            else:
                iet_medio = None
            ranking.append({
                "fornecedor_id": fid,
                "nome": dados["nome"],
                "total_desembolso": dados["total_desembolso"],
                "score_medio": score_medio,
                "iet_medio": iet_medio,
                "vitorias": vitorias[fid],
                "melhor": False,
                "melhor_iet": False,
            })

        ranking.sort(key=lambda x: x["total_desembolso"])

        if ranking:
            ranking[0]["melhor"] = True

        # Destacar fornecedor com maior IET médio
        iet_validos = [(i, r["iet_medio"]) for i, r in enumerate(ranking) if r["iet_medio"] is not None]
        if iet_validos:
            melhor_iet_idx = max(iet_validos, key=lambda x: x[1])[0]
            ranking[melhor_iet_idx]["melhor_iet"] = True

        # ── 5) Percentual de economia vs. comprar tudo do pior fornecedor ─
        economia_percentual = Decimal("0")
        if soma_piores > 0:
            economia_percentual = (
                (economia_total / soma_piores) * Decimal("100")
            ).quantize(Decimal("0.01"))

        vencedor = ranking[0] if ranking else None

        return {
            "fornecedor_vencedor": {
                "nome": vencedor["nome"],
                "total_desembolso": vencedor["total_desembolso"],
                "score_medio": vencedor["score_medio"],
                "vitorias": vencedor["vitorias"],
            } if vencedor else None,
            "ranking_fornecedores": ranking,
            "economia_total": economia_total,
            "economia_percentual": economia_percentual,
        }

    # ------------------------------------------------------------------
    # Serialização de item individual
    #
    # Decisão arquitetural: get_resumo_cotacao é o único método que expõe
    # objetos item a item ao template. Centralizar a extração de campos aqui
    # garante que qualquer novo indicador calculado (score, iet_item, …) só
    # precisa ser adicionado neste método para aparecer em toda a UI — sem
    # risco de "campo esquecido entre camadas".
    #
    # get_consolidacao_geral e get_inteligencia_tributaria constroem dicts
    # agregados com campos nomeados explicitamente, então não usam este helper.
    # ------------------------------------------------------------------

    @staticmethod
    def _serializar_item_cotacao(item) -> dict:
        """
        Retorna um dicionário com todos os campos relevantes de um ItemCotacao.
        Substitui o repasse direto do objeto ORM ao template.
        """
        return {
            "fornecedor":             item.fornecedor.razao_social,
            "fornecedor_id":          item.fornecedor_id,
            "preco_unitario":         item.preco_unitario,
            "quantidade":             item.quantidade,
            "iva_aplicado":           item.iva_aplicado,
            "credito_estimado":       item.credito_estimado,
            "imposto_nao_recuperavel": item.imposto_nao_recuperavel,
            "desembolso_unitario":    item.desembolso_unitario,
            "desembolso_total":       item.desembolso_total,
            "score":                  item.score,
            "iet_item":               item.iet_item,
        }

    # ------------------------------------------------------------------
    # Resumo completo — inclui accordion de produtos (Bloco 3)
    # ------------------------------------------------------------------

    @staticmethod
    def get_resumo_cotacao(cotacao, empresa) -> dict:
        """
        Retorna a visão estratégica consolidada de uma cotação:

        1. Busca todos os ItemCotacao processados filtrados por empresa.
        2. Agrupa por produto para calcular economia e identificar vencedores.
        3. Agrupa por fornecedor para construir o ranking.
        4. Determina o fornecedor com menor desembolso total no conjunto.
        5. Calcula percentual de economia potencial.
        """
        # ── 1) Query única com select_related para evitar N+1 ─────────────
        # Duplo filtro: cotacao=cotacao + cotacao__empresa=empresa (multi-tenant)
        itens = list(
            ItemCotacao.objects
            .filter(
                cotacao=cotacao,
                cotacao__empresa=empresa,
                desembolso_total__isnull=False,
            )
            .select_related("produto", "fornecedor")
            .order_by("produto__descricao", "desembolso_total")
        )

        # Cotação não processada ainda
        if not itens:
            return {
                "resumo_executivo": None,
                "ranking_fornecedores": [],
                "produtos": [],
            }

        # ── 2) Agrupar por produto ─────────────────────────────────────────
        # produto_id → [ItemCotacao, ...] já ordenados por desembolso asc
        por_produto: dict = defaultdict(list)
        for item in itens:
            por_produto[item.produto_id].append(item)

        # Contadores que serão preenchidos no loop abaixo
        vitorias: dict = defaultdict(int)   # fornecedor_id → int
        economia_total = Decimal("0")
        soma_piores = Decimal("0")          # soma do pior fornecedor por produto

        produtos_lista = []
        for items_produto in por_produto.values():
            # A query já ordena por desembolso_total asc dentro do produto,
            # mas reforçamos aqui para garantia após o agrupamento em Python.
            items_produto.sort(key=lambda x: x.desembolso_total)

            melhor_item = items_produto[0]
            pior_item = items_produto[-1]

            # Vitória para o fornecedor com o menor desembolso neste produto
            vitorias[melhor_item.fornecedor_id] += 1

            economia_produto = pior_item.desembolso_total - melhor_item.desembolso_total
            economia_total += economia_produto
            soma_piores += pior_item.desembolso_total

            produtos_lista.append({
                "produto": melhor_item.produto.descricao,
                "codigo_erp": melhor_item.produto.codigo_erp,
                "economia": economia_produto,
                "itens": [
                    CotacaoSelector._serializar_item_cotacao(i)
                    for i in items_produto
                ],
            })

        # Produtos com maior economia potencial aparecem primeiro
        produtos_lista.sort(key=lambda x: x["economia"], reverse=True)

        # ── 3) Agrupar por fornecedor ──────────────────────────────────────
        # Acumula total_desembolso e scores de cada fornecedor no conjunto
        por_fornecedor: dict = defaultdict(lambda: {
            "nome": "",
            "total_desembolso": Decimal("0"),
            "scores": [],
        })
        for item in itens:
            fid = item.fornecedor_id
            por_fornecedor[fid]["nome"] = item.fornecedor.razao_social
            por_fornecedor[fid]["total_desembolso"] += item.desembolso_total
            if item.score is not None:
                por_fornecedor[fid]["scores"].append(item.score)

        # ── 4) Construir ranking (total_desembolso crescente = melhor primeiro)
        ranking = []
        for fid, dados in por_fornecedor.items():
            scores = dados["scores"]
            score_medio = (
                sum(scores) / len(scores) if scores else Decimal("0")
            )
            ranking.append({
                "fornecedor_id": fid,
                "fornecedor": dados["nome"],
                "total_desembolso": dados["total_desembolso"],
                "score_medio": score_medio,
                "vitorias": vitorias[fid],
                "melhor": False,          # preenchido abaixo
            })

        ranking.sort(key=lambda x: x["total_desembolso"])

        # Sinaliza o vencedor no ranking
        if ranking:
            ranking[0]["melhor"] = True

        # ── 5) Resumo executivo ────────────────────────────────────────────
        melhor = ranking[0] if ranking else None

        # Percentual de economia: quanto se evita em relação ao custo máximo
        # por produto (i.e., comprar tudo do pior fornecedor de cada item).
        percentual_economia = Decimal("0")
        if soma_piores > 0:
            percentual_economia = (
                (economia_total / soma_piores) * Decimal("100")
            ).quantize(Decimal("0.01"))

        return {
            "resumo_executivo": {
                "melhor_fornecedor": melhor["fornecedor"] if melhor else "—",
                "total_desembolso_melhor": melhor["total_desembolso"] if melhor else Decimal("0"),
                "economia_total": economia_total,
                "percentual_economia": percentual_economia,
            },
            "ranking_fornecedores": ranking,
            "produtos": produtos_lista,
        }
