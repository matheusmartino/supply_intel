from decimal import Decimal

import pytest

from apps.compras.services import MotorFinanceiroMVP


class TestMotorFinanceiroMVP:

    # ------------------------------------------------------------------
    # Caso básico: crédito < imposto → imposto_nao_recuperavel > 0
    # ------------------------------------------------------------------
    def test_caso_basico(self):
        resultado = MotorFinanceiroMVP.calcular(
            preco_unitario=Decimal("100"),
            quantidade=Decimal("10"),
            iva_medio=Decimal("0.27"),
            reducao_percentual=Decimal("0.05"),
            percentual_credito=Decimal("0.10"),
        )

        # iva_efetivo = 0.27 - 0.05 = 0.22
        assert resultado["iva_efetivo"] == Decimal("0.22")

        # imposto_estimado = 100 * 0.22 = 22
        assert resultado["imposto_estimado"] == Decimal("22")

        # credito_estimado = 100 * 0.10 = 10
        assert resultado["credito_estimado"] == Decimal("10")

        # imposto_nao_recuperavel = max(22 - 10, 0) = 12
        assert resultado["imposto_nao_recuperavel"] == Decimal("12")

        # desembolso_unitario = 100 + 12 = 112
        assert resultado["desembolso_unitario"] == Decimal("112")

        # desembolso_total = 112 * 10 = 1120
        assert resultado["desembolso_total"] == Decimal("1120")

    # ------------------------------------------------------------------
    # Caso: crédito >= imposto → imposto_nao_recuperavel deve ser 0
    # ------------------------------------------------------------------
    def test_credito_maior_que_imposto_zera_nao_recuperavel(self):
        resultado = MotorFinanceiroMVP.calcular(
            preco_unitario=Decimal("100"),
            quantidade=Decimal("5"),
            iva_medio=Decimal("0.10"),
            reducao_percentual=Decimal("0.00"),
            percentual_credito=Decimal("0.15"),  # crédito > imposto
        )

        # imposto_estimado = 100 * 0.10 = 10
        # credito_estimado = 100 * 0.15 = 15
        # max(10 - 15, 0) = 0
        assert resultado["imposto_nao_recuperavel"] == Decimal("0")

        # desembolso_unitario = 100 + 0 = 100
        assert resultado["desembolso_unitario"] == Decimal("100")

        # desembolso_total = 100 * 5 = 500
        assert resultado["desembolso_total"] == Decimal("500")

    # ------------------------------------------------------------------
    # Caso: redução zera o IVA → imposto_estimado = 0
    # ------------------------------------------------------------------
    def test_reducao_total_do_iva(self):
        resultado = MotorFinanceiroMVP.calcular(
            preco_unitario=Decimal("200"),
            quantidade=Decimal("1"),
            iva_medio=Decimal("0.20"),
            reducao_percentual=Decimal("0.20"),  # redução = iva → iva_efetivo = 0
            percentual_credito=Decimal("0.00"),
        )

        assert resultado["iva_efetivo"] == Decimal("0.00")
        assert resultado["imposto_estimado"] == Decimal("0")
        assert resultado["imposto_nao_recuperavel"] == Decimal("0")
        assert resultado["desembolso_unitario"] == Decimal("200")
        assert resultado["desembolso_total"] == Decimal("200")

    # ------------------------------------------------------------------
    # Verifica que o retorno contém todas as chaves esperadas
    # ------------------------------------------------------------------
    def test_estrutura_do_retorno(self):
        resultado = MotorFinanceiroMVP.calcular(
            preco_unitario=Decimal("50"),
            quantidade=Decimal("2"),
            iva_medio=Decimal("0.18"),
            reducao_percentual=Decimal("0.02"),
            percentual_credito=Decimal("0.05"),
        )

        chaves_esperadas = {
            "iva_efetivo",
            "imposto_estimado",
            "credito_estimado",
            "imposto_nao_recuperavel",
            "desembolso_unitario",
            "desembolso_total",
        }
        assert chaves_esperadas == set(resultado.keys())
