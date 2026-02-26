from decimal import Decimal

import pytest

from apps.compras.services import ScoreService


class TestScoreService:

    # ------------------------------------------------------------------
    # Lista com 2 fornecedores: verifica score 100 no melhor e proporcional
    # ------------------------------------------------------------------
    def test_melhor_fornecedor_recebe_score_100(self):
        itens = [
            {"fornecedor": "Fornecedor A", "desembolso_total": Decimal("1000")},
            {"fornecedor": "Fornecedor B", "desembolso_total": Decimal("1250")},
        ]

        resultado = ScoreService.calcular_scores(itens)

        # Fornecedor A tem menor desembolso → score = 100
        score_a = resultado[0]["score"]
        assert score_a == Decimal("100")

    def test_fornecedor_mais_caro_recebe_score_proporcional(self):
        itens = [
            {"fornecedor": "Fornecedor A", "desembolso_total": Decimal("1000")},
            {"fornecedor": "Fornecedor B", "desembolso_total": Decimal("1250")},
        ]

        resultado = ScoreService.calcular_scores(itens)

        # Fornecedor B: score = (1000 / 1250) * 100 = 80
        score_b = resultado[1]["score"]
        assert score_b == Decimal("80")

    # ------------------------------------------------------------------
    # Lista com 3 fornecedores: verifica ranking completo
    # ------------------------------------------------------------------
    def test_tres_fornecedores_ranking(self):
        itens = [
            {"nome": "C1", "desembolso_total": Decimal("500")},
            {"nome": "C2", "desembolso_total": Decimal("1000")},
            {"nome": "C3", "desembolso_total": Decimal("2000")},
        ]

        resultado = ScoreService.calcular_scores(itens)

        # C1 é o melhor → score 100
        assert resultado[0]["score"] == Decimal("100")

        # C2: (500 / 1000) * 100 = 50
        assert resultado[1]["score"] == Decimal("50")

        # C3: (500 / 2000) * 100 = 25
        assert resultado[2]["score"] == Decimal("25")

    # ------------------------------------------------------------------
    # Lista com um único item: score deve ser 100
    # ------------------------------------------------------------------
    def test_item_unico_recebe_score_100(self):
        itens = [{"desembolso_total": Decimal("800")}]

        resultado = ScoreService.calcular_scores(itens)

        assert resultado[0]["score"] == Decimal("100")

    # ------------------------------------------------------------------
    # Lista vazia: deve retornar lista vazia sem erro
    # ------------------------------------------------------------------
    def test_lista_vazia_retorna_vazia(self):
        resultado = ScoreService.calcular_scores([])
        assert resultado == []

    # ------------------------------------------------------------------
    # Verifica que a chave "score" é adicionada sem remover as demais
    # ------------------------------------------------------------------
    def test_chave_score_adicionada_sem_remover_existentes(self):
        itens = [
            {"fornecedor": "X", "desembolso_total": Decimal("300"), "ncm": "1234567890"},
        ]

        resultado = ScoreService.calcular_scores(itens)

        assert "score" in resultado[0]
        assert "fornecedor" in resultado[0]
        assert "ncm" in resultado[0]
