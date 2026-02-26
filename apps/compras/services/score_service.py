from decimal import Decimal


class ScoreService:
    """
    Calcula o score relativo de cada fornecedor a partir do desembolso total.

    O melhor fornecedor (menor desembolso) recebe score 100.
    Os demais recebem score proporcional: (melhor / desembolso_total) * 100.
    """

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
