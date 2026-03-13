"""
Testes para a fórmula central do sistema:

    custo_real = preço + imposto_nao_recuperavel - credito_total

Conforme CLAUDE.md, todo cálculo converge para essa identidade.

No motor, isso se traduz em:
    desembolso_unitario = preco_unitario + imposto_nao_recuperavel
    (o crédito já está absorvido no INR = max(TBE - CAE, 0))

Equivalência formal:
    INR = max(TBE - CAE, 0)
    CEE = PB + INR

    Quando TBE > CAE:  CEE = PB + TBE - CAE  (imposto parcialmente coberto)
    Quando TBE <= CAE: CEE = PB               (crédito cobre todo o imposto)
"""
from decimal import Decimal

import pytest

from apps.tax_engine.domain.contexto_tributario import ContextoTributario
from apps.tax_engine.motor_tributario import MotorTributario


# ── Fixture e helpers ─────────────────────────────────────────────────────────

@pytest.fixture
def motor() -> MotorTributario:
    return MotorTributario()


def _contexto(
    preco: str,
    quantidade: str = "1",
    iva: str = "0.20",
    reducao: str = "0.00",
    credito: str = "0.10",
) -> ContextoTributario:
    return ContextoTributario(
        ncm="84715010",
        estado_origem="SP",
        estado_destino="MG",
        regime_empresa="lucro_real",
        regime_fornecedor="lucro_real",
        preco_unitario=Decimal(preco),
        quantidade=Decimal(quantidade),
        iva_medio=Decimal(iva),
        reducao_percentual=Decimal(reducao),
        percentual_credito=Decimal(credito),
    )


# ── Identidade fundamental ────────────────────────────────────────────────────

class TestFormulaCustoReal:

    def test_custo_real_e_preco_mais_inr(self, motor):
        """desembolso_unitario deve sempre ser exatamente preco + INR."""
        contexto = _contexto("100", iva="0.27", reducao="0.05", credito="0.10")
        r = motor.calcular(contexto)
        assert r.desembolso_unitario == contexto.preco_unitario + r.imposto_nao_recuperavel

    def test_custo_real_nunca_menor_que_preco(self, motor):
        """INR >= 0 garante que o custo real nunca será inferior ao preço."""
        contexto = _contexto("100", iva="0.15", credito="0.30")  # crédito > imposto
        r = motor.calcular(contexto)
        assert r.desembolso_unitario >= contexto.preco_unitario

    def test_inr_nunca_negativo(self, motor):
        """Crédito excedente não gera receita — INR é clampado em zero."""
        contexto = _contexto("100", iva="0.10", credito="0.50")
        r = motor.calcular(contexto)
        assert r.imposto_nao_recuperavel >= Decimal("0")

    # ── Cenário: crédito insuficiente ─────────────────────────────────────────

    def test_custo_maior_que_preco_quando_credito_insuficiente(self, motor):
        # iva=0.20, credito=0.05 → TBE=20, CAE=5, INR=15 → CEE=115
        contexto = _contexto("100", iva="0.20", credito="0.05")
        r = motor.calcular(contexto)
        assert r.desembolso_unitario > contexto.preco_unitario

    def test_inr_e_diferenca_entre_imposto_e_credito(self, motor):
        # TBE = 100 * 0.20 = 20; CAE = 100 * 0.05 = 5; INR = 15
        contexto = _contexto("100", iva="0.20", credito="0.05")
        r = motor.calcular(contexto)
        assert r.imposto_nao_recuperavel == r.imposto_estimado - r.credito_estimado

    # ── Cenário: crédito suficiente ───────────────────────────────────────────

    def test_custo_igual_a_preco_quando_credito_cobre_imposto(self, motor):
        # iva=0.10, credito=0.10 → TBE=CAE → INR=0 → CEE=preco
        contexto = _contexto("100", iva="0.10", credito="0.10")
        r = motor.calcular(contexto)
        assert r.imposto_nao_recuperavel == Decimal("0")
        assert r.desembolso_unitario == contexto.preco_unitario

    def test_custo_igual_a_preco_quando_credito_excede_imposto(self, motor):
        # iva=0.10, credito=0.20 → CAE > TBE → INR=0 → CEE=preco
        contexto = _contexto("100", iva="0.10", credito="0.20")
        r = motor.calcular(contexto)
        assert r.imposto_nao_recuperavel == Decimal("0")
        assert r.desembolso_unitario == contexto.preco_unitario

    # ── Cenário: sem impostos ─────────────────────────────────────────────────

    def test_custo_igual_a_preco_quando_sem_iva(self, motor):
        contexto = _contexto("250", iva="0.00", credito="0.00")
        r = motor.calcular(contexto)
        assert r.desembolso_unitario == Decimal("250")
        assert r.imposto_nao_recuperavel == Decimal("0")

    def test_custo_igual_a_preco_quando_reducao_anula_iva(self, motor):
        # iva_efetivo = 0.20 - 0.20 = 0 → sem imposto
        contexto = _contexto("300", iva="0.20", reducao="0.20", credito="0.00")
        r = motor.calcular(contexto)
        assert r.iva_efetivo == Decimal("0.00")
        assert r.desembolso_unitario == Decimal("300")

    # ── Escala: custo total ───────────────────────────────────────────────────

    def test_custo_total_e_unitario_vezes_quantidade(self, motor):
        """desembolso_total deve ser desembolso_unitario × quantidade."""
        contexto = _contexto("100", quantidade="7", iva="0.20", credito="0.05")
        r = motor.calcular(contexto)
        assert r.desembolso_total == r.desembolso_unitario * contexto.quantidade

    def test_custo_total_proporcional_com_multiplos(self, motor):
        resultado_q1 = motor.calcular(_contexto("100", quantidade="1"))
        resultado_q3 = motor.calcular(_contexto("100", quantidade="3"))
        assert resultado_q3.desembolso_total == resultado_q1.desembolso_total * 3

    # ── Comparação entre fornecedores ─────────────────────────────────────────

    def test_fornecedor_com_mais_credito_tem_menor_custo_real(self, motor):
        # Mesmo preço e IVA, crédito diferente
        contexto_pouco_credito = _contexto("100", iva="0.20", credito="0.05")
        contexto_mais_credito  = _contexto("100", iva="0.20", credito="0.15")
        r_pouco = motor.calcular(contexto_pouco_credito)
        r_mais  = motor.calcular(contexto_mais_credito)
        assert r_mais.desembolso_unitario < r_pouco.desembolso_unitario

    def test_fornecedor_com_menor_preco_pode_ter_maior_custo_real(self, motor):
        # Preço menor mas IVA muito alto e sem crédito pode inverter o ranking
        contexto_barato_sem_credito = _contexto("90", iva="0.40", credito="0.00")
        contexto_caro_com_credito   = _contexto("100", iva="0.10", credito="0.10")
        r_barato = motor.calcular(contexto_barato_sem_credito)
        r_caro   = motor.calcular(contexto_caro_com_credito)
        # CEE barato = 90 + 90*0.40 = 90 + 36 = 126
        # CEE caro   = 100 + 0 = 100
        assert r_barato.desembolso_unitario > r_caro.desembolso_unitario
