"""
Testes unitários para ContextoTributario.

Verificam:
- instanciação e acesso a todos os campos
- imutabilidade esperada de dataclass
- identidade entre instâncias com os mesmos valores
"""
from decimal import Decimal

import pytest

from apps.tax_engine.domain.contexto_tributario import ContextoTributario


# ── Fixture central ───────────────────────────────────────────────────────────

@pytest.fixture
def contexto_padrao() -> ContextoTributario:
    return ContextoTributario(
        ncm="84715010",
        estado_origem="SP",
        estado_destino="MG",
        regime_empresa="lucro_real",
        regime_fornecedor="simples",
        preco_unitario=Decimal("100.00"),
        quantidade=Decimal("10"),
        iva_medio=Decimal("0.27"),
        reducao_percentual=Decimal("0.05"),
        percentual_credito=Decimal("0.10"),
    )


# ── Instanciação e campos ─────────────────────────────────────────────────────

class TestContextoTributarioInstanciacao:

    def test_ncm_acessivel(self, contexto_padrao):
        assert contexto_padrao.ncm == "84715010"

    def test_estados_acessiveis(self, contexto_padrao):
        assert contexto_padrao.estado_origem == "SP"
        assert contexto_padrao.estado_destino == "MG"

    def test_regimes_acessiveis(self, contexto_padrao):
        assert contexto_padrao.regime_empresa == "lucro_real"
        assert contexto_padrao.regime_fornecedor == "simples"

    def test_preco_e_quantidade_acessiveis(self, contexto_padrao):
        assert contexto_padrao.preco_unitario == Decimal("100.00")
        assert contexto_padrao.quantidade == Decimal("10")

    def test_parametros_ncm_acessiveis(self, contexto_padrao):
        assert contexto_padrao.iva_medio == Decimal("0.27")
        assert contexto_padrao.reducao_percentual == Decimal("0.05")
        assert contexto_padrao.percentual_credito == Decimal("0.10")

    def test_todos_os_campos_presentes(self, contexto_padrao):
        campos_esperados = {
            "ncm",
            "estado_origem",
            "estado_destino",
            "regime_empresa",
            "regime_fornecedor",
            "preco_unitario",
            "quantidade",
            "iva_medio",
            "reducao_percentual",
            "percentual_credito",
        }
        campos_instancia = {f.name for f in contexto_padrao.__dataclass_fields__.values()}
        assert campos_instancia == campos_esperados


# ── Comportamento de dataclass ────────────────────────────────────────────────

class TestContextoTributarioDataclass:

    def test_igualdade_por_valor(self):
        contexto_a = ContextoTributario(
            ncm="12345678",
            estado_origem="RJ",
            estado_destino="SP",
            regime_empresa="lucro_presumido",
            regime_fornecedor="lucro_real",
            preco_unitario=Decimal("200.00"),
            quantidade=Decimal("5"),
            iva_medio=Decimal("0.18"),
            reducao_percentual=Decimal("0.00"),
            percentual_credito=Decimal("0.12"),
        )
        contexto_b = ContextoTributario(
            ncm="12345678",
            estado_origem="RJ",
            estado_destino="SP",
            regime_empresa="lucro_presumido",
            regime_fornecedor="lucro_real",
            preco_unitario=Decimal("200.00"),
            quantidade=Decimal("5"),
            iva_medio=Decimal("0.18"),
            reducao_percentual=Decimal("0.00"),
            percentual_credito=Decimal("0.12"),
        )
        assert contexto_a == contexto_b

    def test_desigualdade_quando_campo_diferente(self):
        contexto_a = ContextoTributario(
            ncm="11111111",
            estado_origem="SP",
            estado_destino="MG",
            regime_empresa="simples",
            regime_fornecedor="simples",
            preco_unitario=Decimal("50.00"),
            quantidade=Decimal("1"),
            iva_medio=Decimal("0.10"),
            reducao_percentual=Decimal("0.00"),
            percentual_credito=Decimal("0.05"),
        )
        contexto_b = ContextoTributario(
            ncm="22222222",  # NCM diferente
            estado_origem="SP",
            estado_destino="MG",
            regime_empresa="simples",
            regime_fornecedor="simples",
            preco_unitario=Decimal("50.00"),
            quantidade=Decimal("1"),
            iva_medio=Decimal("0.10"),
            reducao_percentual=Decimal("0.00"),
            percentual_credito=Decimal("0.05"),
        )
        assert contexto_a != contexto_b

    def test_campo_mutavel_apos_criacao(self, contexto_padrao):
        # ContextoTributario não é frozen — campos podem ser alterados
        contexto_padrao.quantidade = Decimal("99")
        assert contexto_padrao.quantidade == Decimal("99")

    def test_operacao_interna_interestadual(self):
        """Estado destino == estado origem caracteriza operação interna."""
        contexto_interno = ContextoTributario(
            ncm="84715010",
            estado_origem="SP",
            estado_destino="SP",
            regime_empresa="lucro_real",
            regime_fornecedor="lucro_real",
            preco_unitario=Decimal("100.00"),
            quantidade=Decimal("1"),
            iva_medio=Decimal("0.18"),
            reducao_percentual=Decimal("0.00"),
            percentual_credito=Decimal("0.12"),
        )
        assert contexto_interno.estado_origem == contexto_interno.estado_destino
