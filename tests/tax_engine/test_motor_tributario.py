"""
Testes unitários para MotorTributario.

Cobrem:
- calcular()    — item único: tipos de retorno, valores econômicos, casos-limite
- calcular_lote() — lote: score por produto, IET, ordem de saída, lista vazia
"""
from decimal import Decimal

import pytest

from apps.tax_engine.domain.contexto_tributario import ContextoTributario
from apps.tax_engine.domain.resultado_tributario import ResultadoTributario
from apps.tax_engine.motor_tributario import EntradaMotor, MotorTributario, ResultadoCompleto


# ── Helpers ───────────────────────────────────────────────────────────────────

def _contexto(
    preco: str,
    quantidade: str = "1",
    iva: str = "0.20",
    reducao: str = "0.00",
    credito: str = "0.10",
    regime_fornecedor: str = "lucro_real",
) -> ContextoTributario:
    return ContextoTributario(
        ncm="84715010",
        estado_origem="SP",
        estado_destino="MG",
        regime_empresa="lucro_real",
        regime_fornecedor=regime_fornecedor,
        preco_unitario=Decimal(preco),
        quantidade=Decimal(quantidade),
        iva_medio=Decimal(iva),
        reducao_percentual=Decimal(reducao),
        percentual_credito=Decimal(credito),
    )


def _entrada(
    item_id: int,
    produto_id: int,
    preco: str,
    quantidade: str = "1",
    iva: str = "0.20",
    reducao: str = "0.00",
    credito: str = "0.10",
    regime_fornecedor: str = "lucro_real",
    incidencia_seletivo: bool = False,
) -> EntradaMotor:
    return EntradaMotor(
        contexto=_contexto(preco, quantidade, iva, reducao, credito, regime_fornecedor),
        item_id=item_id,
        produto_id=produto_id,
        incidencia_seletivo_fornecedor=incidencia_seletivo,
    )


@pytest.fixture
def motor() -> MotorTributario:
    return MotorTributario()


# ── calcular() — tipo de retorno ─────────────────────────────────────────────

class TestMotorTributarioCalcular:

    def test_retorna_resultado_tributario(self, motor):
        resultado = motor.calcular(_contexto("100"))
        assert isinstance(resultado, ResultadoTributario)

    def test_todos_os_campos_presentes(self, motor):
        resultado = motor.calcular(_contexto("100"))
        assert hasattr(resultado, "iva_efetivo")
        assert hasattr(resultado, "imposto_estimado")
        assert hasattr(resultado, "credito_estimado")
        assert hasattr(resultado, "imposto_nao_recuperavel")
        assert hasattr(resultado, "desembolso_unitario")
        assert hasattr(resultado, "desembolso_total")

    # ── Caso base ────────────────────────────────────────────────────────────

    def test_iva_efetivo_descontada_reducao(self, motor):
        # iva_efetivo = 0.27 - 0.05 = 0.22
        resultado = motor.calcular(_contexto("100", iva="0.27", reducao="0.05"))
        assert resultado.iva_efetivo == Decimal("0.22")

    def test_imposto_estimado_sobre_preco_base(self, motor):
        # TBE = 100 * 0.22 = 22
        resultado = motor.calcular(_contexto("100", iva="0.27", reducao="0.05", credito="0.10"))
        assert resultado.imposto_estimado == Decimal("22")

    def test_credito_estimado_sobre_preco_base(self, motor):
        # CAE = 100 * 0.10 = 10
        resultado = motor.calcular(_contexto("100", iva="0.27", reducao="0.05", credito="0.10"))
        assert resultado.credito_estimado == Decimal("10")

    def test_imposto_nao_recuperavel_diferenca_positiva(self, motor):
        # INR = max(22 - 10, 0) = 12
        resultado = motor.calcular(_contexto("100", iva="0.27", reducao="0.05", credito="0.10"))
        assert resultado.imposto_nao_recuperavel == Decimal("12")

    def test_desembolso_unitario_preco_mais_inr(self, motor):
        # CEE = 100 + 12 = 112
        resultado = motor.calcular(_contexto("100", iva="0.27", reducao="0.05", credito="0.10"))
        assert resultado.desembolso_unitario == Decimal("112")

    def test_desembolso_total_escalado_por_quantidade(self, motor):
        # desembolso_total = 112 * 10 = 1120
        resultado = motor.calcular(
            _contexto("100", quantidade="10", iva="0.27", reducao="0.05", credito="0.10")
        )
        assert resultado.desembolso_total == Decimal("1120")

    # ── Casos-limite ─────────────────────────────────────────────────────────

    def test_credito_maior_que_imposto_zera_inr(self, motor):
        # TBE = 100 * 0.10 = 10; CAE = 100 * 0.15 = 15; INR = max(-5, 0) = 0
        resultado = motor.calcular(_contexto("100", iva="0.10", credito="0.15"))
        assert resultado.imposto_nao_recuperavel == Decimal("0")

    def test_credito_maior_que_imposto_cee_igual_a_preco(self, motor):
        resultado = motor.calcular(_contexto("100", iva="0.10", credito="0.15"))
        assert resultado.desembolso_unitario == Decimal("100")

    def test_reducao_total_zera_imposto(self, motor):
        # iva_efetivo = 0.20 - 0.20 = 0 → TBE = 0 → INR = 0
        resultado = motor.calcular(_contexto("200", iva="0.20", reducao="0.20", credito="0.00"))
        assert resultado.iva_efetivo == Decimal("0.00")
        assert resultado.imposto_estimado == Decimal("0")
        assert resultado.imposto_nao_recuperavel == Decimal("0")

    def test_sem_credito_e_sem_iva_desembolso_igual_a_preco(self, motor):
        resultado = motor.calcular(_contexto("150", iva="0.00", credito="0.00"))
        assert resultado.desembolso_unitario == Decimal("150")

    def test_quantidade_nao_afeta_desembolso_unitario(self, motor):
        resultado_q1 = motor.calcular(_contexto("100", quantidade="1"))
        resultado_q5 = motor.calcular(_contexto("100", quantidade="5"))
        assert resultado_q1.desembolso_unitario == resultado_q5.desembolso_unitario

    def test_desembolso_total_proporcional_a_quantidade(self, motor):
        resultado_q1 = motor.calcular(_contexto("100", quantidade="1"))
        resultado_q5 = motor.calcular(_contexto("100", quantidade="5"))
        assert resultado_q5.desembolso_total == resultado_q1.desembolso_total * 5


# ── calcular_lote() ───────────────────────────────────────────────────────────

class TestMotorTributarioCalcularLote:

    def test_lista_vazia_retorna_lista_vazia(self, motor):
        assert motor.calcular_lote([]) == []

    def test_retorna_resultado_completo(self, motor):
        entradas = [_entrada(item_id=1, produto_id=10, preco="100")]
        saidas = motor.calcular_lote(entradas)
        assert len(saidas) == 1
        assert isinstance(saidas[0], ResultadoCompleto)

    def test_item_id_e_produto_id_preservados(self, motor):
        entradas = [_entrada(item_id=42, produto_id=99, preco="100")]
        saida = motor.calcular_lote(entradas)[0]
        assert saida.item_id == 42
        assert saida.produto_id == 99

    def test_resultado_tributario_embutido(self, motor):
        entradas = [_entrada(item_id=1, produto_id=1, preco="100")]
        saida = motor.calcular_lote(entradas)[0]
        assert isinstance(saida.resultado, ResultadoTributario)

    def test_ordem_de_saida_preservada(self, motor):
        entradas = [
            _entrada(item_id=1, produto_id=1, preco="100"),
            _entrada(item_id=2, produto_id=1, preco="120"),
            _entrada(item_id=3, produto_id=1, preco="110"),
        ]
        saidas = motor.calcular_lote(entradas)
        assert [s.item_id for s in saidas] == [1, 2, 3]

    # ── Score ─────────────────────────────────────────────────────────────────

    def test_score_item_unico_e_cem(self, motor):
        # Um único item por produto → sempre score 100
        entradas = [_entrada(item_id=1, produto_id=1, preco="100")]
        saida = motor.calcular_lote(entradas)[0]
        assert saida.score == Decimal("100")

    def test_score_melhor_fornecedor_e_cem(self, motor):
        # Fornecedor A: preco=100, iva=0.20, reducao=0, credito=0.10
        #   INR = max(100*0.20 - 100*0.10, 0) = 10 → CEE = 110
        # Fornecedor B: preco=130, iva=0.20, reducao=0, credito=0.05
        #   INR = max(130*0.20 - 130*0.05, 0) = max(26-6.5,0) = 19.5 → CEE = 149.5
        # Menor CEE = 110 → A recebe score 100
        entradas = [
            _entrada(item_id=1, produto_id=1, preco="100", credito="0.10"),
            _entrada(item_id=2, produto_id=1, preco="130", credito="0.05"),
        ]
        saidas = motor.calcular_lote(entradas)
        score_a = saidas[0].score
        score_b = saidas[1].score
        assert score_a == Decimal("100")
        assert score_b < Decimal("100")

    def test_score_proporcional_ao_cee(self, motor):
        # A: CEE = 100 (sem IVA, sem crédito)
        # B: CEE = 200 (sem IVA, sem crédito)
        # score_B = (100 / 200) * 100 = 50
        entradas = [
            _entrada(item_id=1, produto_id=1, preco="100", iva="0.00", credito="0.00"),
            _entrada(item_id=2, produto_id=1, preco="200", iva="0.00", credito="0.00"),
        ]
        saidas = motor.calcular_lote(entradas)
        assert saidas[0].score == Decimal("100")
        assert saidas[1].score == Decimal("50")

    def test_score_calculado_por_grupo_de_produto(self, motor):
        # Produto 1: A=100, B=200 → A=100, B=50
        # Produto 2: C=300 → C=100 (único do grupo)
        entradas = [
            _entrada(item_id=1, produto_id=1, preco="100", iva="0.00", credito="0.00"),
            _entrada(item_id=2, produto_id=1, preco="200", iva="0.00", credito="0.00"),
            _entrada(item_id=3, produto_id=2, preco="300", iva="0.00", credito="0.00"),
        ]
        saidas = motor.calcular_lote(entradas)
        mapa = {s.item_id: s.score for s in saidas}
        assert mapa[1] == Decimal("100")
        assert mapa[2] == Decimal("50")
        assert mapa[3] == Decimal("100")

    # ── IET ───────────────────────────────────────────────────────────────────

    def test_iet_dentro_do_intervalo_valido(self, motor):
        entradas = [_entrada(item_id=1, produto_id=1, preco="100")]
        saida = motor.calcular_lote(entradas)[0]
        assert Decimal("0") <= saida.iet <= Decimal("100")

    def test_iet_presente_em_todos_os_itens(self, motor):
        entradas = [
            _entrada(item_id=1, produto_id=1, preco="100"),
            _entrada(item_id=2, produto_id=1, preco="150"),
        ]
        saidas = motor.calcular_lote(entradas)
        assert all(s.iet is not None for s in saidas)

    def test_iet_menor_com_seletivo(self, motor):
        # Mesmo contexto, seletivo penaliza o IET
        entradas_sem = [_entrada(item_id=1, produto_id=1, preco="100", incidencia_seletivo=False)]
        entradas_com = [_entrada(item_id=1, produto_id=1, preco="100", incidencia_seletivo=True)]
        iet_sem = motor.calcular_lote(entradas_sem)[0].iet
        iet_com = motor.calcular_lote(entradas_com)[0].iet
        assert iet_sem > iet_com

    def test_iet_menor_com_regime_simples(self, motor):
        # lucro_real tem fator 1.0; simples tem fator 0.4
        entradas_lr = [_entrada(item_id=1, produto_id=1, preco="100", regime_fornecedor="lucro_real")]
        entradas_si = [_entrada(item_id=1, produto_id=1, preco="100", regime_fornecedor="simples")]
        iet_lr = motor.calcular_lote(entradas_lr)[0].iet
        iet_si = motor.calcular_lote(entradas_si)[0].iet
        assert iet_lr > iet_si
