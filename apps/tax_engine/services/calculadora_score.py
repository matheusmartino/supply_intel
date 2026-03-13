from collections import defaultdict
from decimal import Decimal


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
        menor_cee = min(Decimal(str(item["cee"])) for item in grupo)

        for item in grupo:
            cee = Decimal(str(item["cee"]))

            if cee == Decimal("0"):
                item["score"] = Decimal("100")
            else:
                raw = (menor_cee / cee) * Decimal("100")
                item["score"] = min(raw, Decimal("100"))

    return lista_itens
