from collections import defaultdict
from decimal import Decimal


class ScoreService:
    """
    Serviço de pontuação de fornecedores.

    Modelo 1 (legado) — calcular_scores()
        Compara desembolso_total em uma lista plana (sem agrupamento por produto).
        Mantido para compatibilidade e cobertura de testes.

    Modelo 2.0 — calcular_score_economico()
        Score Econômico baseado no CEE (Custo Econômico Efetivo) unitário,
        calculado dentro de cada grupo de produto.
        Fórmula: Score = 100 × (menor CEE do produto / CEE do fornecedor)
    """

    # ------------------------------------------------------------------
    # Modelo 1 — legado (mantido; coberto pelos testes existentes)
    # ------------------------------------------------------------------

    @staticmethod
    def calcular_scores(lista_itens: list[dict]) -> list[dict]:
        """
        Recebe lista de dicts, cada um contendo pelo menos:
            {"desembolso_total": Decimal}

        Adiciona a chave "score" em cada item e retorna a lista atualizada.
        """
        if not lista_itens:
            return lista_itens

        # 1) Encontra o menor desembolso total (referência = melhor cenário)
        melhor = min(
            Decimal(str(item["desembolso_total"])) for item in lista_itens
        )

        # 2) Atribui score proporcional a cada item
        for item in lista_itens:
            desembolso = Decimal(str(item["desembolso_total"]))
            # Score = 100 para o melhor; proporcional para os demais
            item["score"] = (melhor / desembolso) * Decimal("100")

        return lista_itens

    # ------------------------------------------------------------------
    # Modelo 2.0 — Score Econômico baseado no CEE por produto
    # ------------------------------------------------------------------

    @staticmethod
    def calcular_score_economico(lista_itens: list[dict]) -> list[dict]:
        """
        Score Econômico (Modelo 2.0): pontuação por produto com base no CEE.

        Cada item deve conter:
            "item_id"    – pk do ItemCotacao (opaco para este método)
            "produto_id" – FK do produto (define o grupo de comparação)
            "cee"        – Custo Econômico Efetivo unitário (= desembolso_unitario)

        Lógica:
            Para cada produto, o fornecedor com menor CEE é a referência.
            Score = 100 × (menor_cee_do_produto / cee_do_item)

        Invariantes:
            - Melhor fornecedor por produto → score exatamente 100
            - Demais fornecedores → proporcionais ao melhor (0 < score ≤ 100)
            - CEE = 0 → score 100 (custo nulo é o melhor cenário possível)
            - Lista vazia → retornada sem modificação
        """
        if not lista_itens:
            return lista_itens

        # 1) Agrupar itens por produto
        grupos: dict[int, list[dict]] = defaultdict(list)
        for item in lista_itens:
            grupos[item["produto_id"]].append(item)

        # 2) Para cada grupo-produto, calcular score relativo ao menor CEE
        for grupo in grupos.values():
            # Menor CEE do produto: referência de eficiência econômica máxima
            menor_cee = min(Decimal(str(item["cee"])) for item in grupo)

            for item in grupo:
                cee = Decimal(str(item["cee"]))

                if cee == Decimal("0"):
                    # CEE nulo → custo zero → pontuação máxima
                    item["score"] = Decimal("100")
                else:
                    # Score Econômico = 100 × (referência / custo do item)
                    # Limitado a 100 por garantia (menor_cee ≤ cee → raw ≤ 100)
                    raw = (menor_cee / cee) * Decimal("100")
                    item["score"] = min(raw, Decimal("100"))

        return lista_itens
