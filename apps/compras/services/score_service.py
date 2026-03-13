from decimal import Decimal

from apps.tax_engine.services.calculadora_score import calcular_score_economico


class ScoreService:
    """
    Serviço de pontuação de fornecedores.

    Modelo 1 (legado) — calcular_scores()
        Compara desembolso_total em uma lista plana (sem agrupamento por produto).
        Mantido apenas para cobertura de testes; não é usado em produção.

    Modelo 2.0 — calcular_score_economico()
        Score Econômico baseado no CEE (Custo Econômico Efetivo) unitário,
        calculado dentro de cada grupo de produto. Implementação em tax_engine.
    """

    # ------------------------------------------------------------------
    # Modelo 1 — legado (não usado em produção; mantido para os testes)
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

        melhor = min(
            Decimal(str(item["desembolso_total"])) for item in lista_itens
        )

        for item in lista_itens:
            desembolso = Decimal(str(item["desembolso_total"]))
            item["score"] = (melhor / desembolso) * Decimal("100")

        return lista_itens

    # ------------------------------------------------------------------
    # Modelo 2.0 — delega para tax_engine
    # ------------------------------------------------------------------

    @staticmethod
    def calcular_score_economico(lista_itens: list[dict]) -> list[dict]:
        return calcular_score_economico(lista_itens)
