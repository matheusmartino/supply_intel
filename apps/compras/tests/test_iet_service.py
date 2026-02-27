"""
Testes unitários puros para IETService.
Sem ORM, sem fixtures — mesmo padrão de test_motor_financeiro.py.
"""
from decimal import Decimal
from types import SimpleNamespace

import pytest

from apps.compras.services.iet_service import (
    FATOR_REGIME,
    PESO_CREDITO,
    PESO_CUSTO,
    PESO_REGIME,
    PESO_SELETIVO,
    IETService,
)


def _make_item(
    credito_estimado,
    preco_unitario,
    desembolso_total,
    incidencia_seletivo=False,
    regime_tributario="lucro_real",
):
    """Cria um objeto item-like sem ORM."""
    fornecedor = SimpleNamespace(
        incidencia_seletivo=incidencia_seletivo,
        regime_tributario=regime_tributario,
    )
    return SimpleNamespace(
        credito_estimado=Decimal(str(credito_estimado)),
        preco_unitario=Decimal(str(preco_unitario)),
        desembolso_total=Decimal(str(desembolso_total)),
        fornecedor=fornecedor,
    )


class TestIETServiceCalcItem:

    def test_iet_melhor_fornecedor(self):
        """
        score_custo = 1.0 (melhor da cotação), sem seletivo, lucro_real.
        credito_estimado=10, preco_unitario=100 → score_credito=0.1
        iet = (0.35*0.1 + 0.45*1.0 - 0.10*0 + 0.10*1.0) * 100
            = (0.035 + 0.45 + 0.10) * 100 = 58.5
        """
        item = _make_item(
            credito_estimado="10",
            preco_unitario="100",
            desembolso_total="1000",
        )
        melhor = Decimal("1000")  # próprio item é o melhor → score_custo = 1.0

        resultado = IETService.calcular_iet_item(item, melhor)

        esperado = (
            PESO_CREDITO * Decimal("0.1")
            + PESO_CUSTO * Decimal("1.0")
            - PESO_SELETIVO * Decimal("0")
            + PESO_REGIME * FATOR_REGIME["lucro_real"]
        ) * Decimal("100")
        assert resultado == esperado.quantize(Decimal("0.01"))

    def test_iet_com_seletivo(self):
        """
        Penalidade seletivo deduz PESO_SELETIVO*100 pontos do resultado.
        Comparando com test_iet_melhor_fornecedor: iet deve ser 10 pontos menor.
        """
        item_sem = _make_item("10", "100", "1000", incidencia_seletivo=False)
        item_com = _make_item("10", "100", "1000", incidencia_seletivo=True)
        melhor = Decimal("1000")

        iet_sem = IETService.calcular_iet_item(item_sem, melhor)
        iet_com = IETService.calcular_iet_item(item_com, melhor)

        diferenca = iet_sem - iet_com
        assert diferenca == PESO_SELETIVO * Decimal("100")

    def test_iet_regime_simples(self):
        """
        Regime simples usa fator 0.4 (vs. lucro_real 1.0).
        A diferença no IET deve ser PESO_REGIME*(1.0-0.4)*100 = 6 pontos.
        """
        item_lr = _make_item("10", "100", "1000", regime_tributario="lucro_real")
        item_si = _make_item("10", "100", "1000", regime_tributario="simples")
        melhor = Decimal("1000")

        iet_lr = IETService.calcular_iet_item(item_lr, melhor)
        iet_si = IETService.calcular_iet_item(item_si, melhor)

        diferenca = iet_lr - iet_si
        esperada = PESO_REGIME * (FATOR_REGIME["lucro_real"] - FATOR_REGIME["simples"]) * Decimal("100")
        assert diferenca == esperada.quantize(Decimal("0.01"))

    def test_iet_normalizado_zero(self):
        """
        Resultado pré-clamp negativo → deve retornar 0.
        score_credito=0, score_custo=0, seletivo=True, regime=mei (fator=0.3)
        iet = (0.35*0 + 0.45*0 - 0.10*1 + 0.10*0.3)*100 = -7 → clamp → 0
        """
        item = _make_item(
            credito_estimado="0",
            preco_unitario="100",
            desembolso_total="0",  # força score_custo=0
            incidencia_seletivo=True,
            regime_tributario="mei",
        )
        melhor = Decimal("100")

        resultado = IETService.calcular_iet_item(item, melhor)

        assert resultado == Decimal("0.00")

    def test_iet_normalizado_cem(self):
        """
        Resultado pré-clamp > 100 → deve retornar 100.
        score_credito=3.0 (credito >> preco), score_custo=1.0, sem seletivo, lucro_real
        iet = (0.35*3.0 + 0.45*1.0 + 0.10*1.0)*100 = 160 → clamp → 100
        """
        item = _make_item(
            credito_estimado="300",  # credito_estimado / preco = 3.0
            preco_unitario="100",
            desembolso_total="1000",
            incidencia_seletivo=False,
            regime_tributario="lucro_real",
        )
        melhor = Decimal("1000")  # score_custo = 1.0

        resultado = IETService.calcular_iet_item(item, melhor)

        assert resultado == Decimal("100.00")


# ──────────────────────────────────────────────────────────────────────────────
# IET 2.0 — _calcular_iet_item_2 (fórmula pura baseada em INR)
# ──────────────────────────────────────────────────────────────────────────────

class TestIETService2:

    def test_melhor_fornecedor_score_100(self):
        """
        INR do item == menor INR do produto → score exatamente 100.
        """
        inr = Decimal("50")
        resultado = IETService._calcular_iet_item_2(inr, menor_inr=Decimal("50"))
        assert resultado == Decimal("100.00")

    def test_proporcional(self):
        """
        INR = 100, menor INR = 50 → score = 50.
        IET = 100 × (50 / 100) = 50.00
        """
        resultado = IETService._calcular_iet_item_2(Decimal("100"), Decimal("50"))
        assert resultado == Decimal("50.00")

    def test_inr_zero_score_100(self):
        """
        INR = 0 (sem imposto não recuperável) → score máximo 100,
        independentemente do menor_inr do grupo.
        """
        resultado = IETService._calcular_iet_item_2(Decimal("0"), Decimal("0"))
        assert resultado == Decimal("100.00")

    def test_clamp_cem(self):
        """
        Se menor_inr > inr (situação atípica), raw > 100 → clampado a 100.
        """
        resultado = IETService._calcular_iet_item_2(Decimal("30"), Decimal("100"))
        assert resultado == Decimal("100.00")
