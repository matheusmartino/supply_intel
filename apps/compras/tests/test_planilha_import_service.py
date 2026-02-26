"""
Testes unitários para PlanilhaImportService.

Todos os testes usam banco de dados real (SQLite de teste), sem mocks,
para validar o fluxo completo incluindo o isolamento multi-tenant.
"""
import io
from datetime import date
from decimal import Decimal

import pytest

from apps.compras.models import Cotacao, Fornecedor, ItemCotacao, Produto
from apps.compras.services import PlanilhaImportService
from apps.core.models import Empresa


# ---------------------------------------------------------------------------
# Fixtures de setup
# ---------------------------------------------------------------------------

@pytest.fixture
def empresa(db):
    return Empresa.objects.create(
        razao_social="Empresa Alpha",
        cnpj="11.111.111/0001-11",
        regime_tributario="lucro_presumido",
        estado="SP",
    )


@pytest.fixture
def empresa_b(db):
    """Segunda empresa para testes de isolamento multi-tenant."""
    return Empresa.objects.create(
        razao_social="Empresa Beta",
        cnpj="22.222.222/0001-22",
        regime_tributario="simples",
        estado="RJ",
    )


@pytest.fixture
def cotacao(empresa):
    return Cotacao.objects.create(
        empresa=empresa,
        descricao="Cotação de Teste",
        data_cotacao=date.today(),
    )


@pytest.fixture
def produto(empresa):
    return Produto.objects.create(
        empresa=empresa,
        codigo_erp="PROD-001",
        descricao="Produto Alpha",
        ncm="12345678",
    )


@pytest.fixture
def fornecedor(empresa):
    return Fornecedor.objects.create(
        empresa=empresa,
        razao_social="Fornecedor Alpha",
        cnpj="33.333.333/0001-33",
        estado_origem="SP",
        regime_tributario="lucro_presumido",
        percentual_credito_estimado=Decimal("0.10"),
    )


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def csv_io(*linhas, header="codigo_erp,fornecedor_cnpj,preco_unitario,quantidade"):
    """Cria um StringIO com o CSV a partir de linhas de dados."""
    conteudo = "\n".join([header] + list(linhas))
    return io.StringIO(conteudo)


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestPlanilhaImportService:

    # ------------------------------------------------------------------
    # Caso de sucesso
    # ------------------------------------------------------------------

    def test_importacao_sucesso_cria_item_e_processa(self, cotacao, produto, fornecedor, empresa):
        """Uma linha válida deve criar 1 ItemCotacao com campos calculados."""
        arquivo = csv_io("PROD-001,33.333.333/0001-33,100.00,10")

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["total_linhas"] == 1
        assert resultado["itens_criados"] == 1
        assert resultado["erros"] == []

        # Verifica que o item foi criado no banco
        item = ItemCotacao.objects.get(cotacao=cotacao)
        assert item.preco_unitario == Decimal("100.00")
        assert item.quantidade == Decimal("10")

        # processar_cotacao foi chamado → desembolso_total deve estar preenchido
        assert item.desembolso_total is not None
        assert item.score is not None

    def test_importacao_multiplas_linhas(self, cotacao, produto, fornecedor, empresa):
        """Duas linhas válidas devem criar 2 itens e calcular scores relativos."""
        arquivo = csv_io(
            "PROD-001,33.333.333/0001-33,100.00,10",
            "PROD-001,33.333.333/0001-33,90.00,10",
        )

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 2
        assert resultado["erros"] == []

        itens = list(ItemCotacao.objects.filter(cotacao=cotacao).order_by("preco_unitario"))
        # O item mais barato deve ter score 100
        assert itens[0].score == Decimal("100")
        # O mais caro deve ter score < 100
        assert itens[1].score < Decimal("100")

    # ------------------------------------------------------------------
    # Erros de lookup
    # ------------------------------------------------------------------

    def test_fornecedor_inexistente_acumula_erro(self, cotacao, produto, empresa):
        """CNPJ desconhecido deve acumular erro sem criar item."""
        arquivo = csv_io("PROD-001,99.999.999/0001-99,100.00,10")

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 0
        assert len(resultado["erros"]) == 1
        assert resultado["erros"][0]["linha"] == 2
        assert "Fornecedor" in resultado["erros"][0]["mensagem"]
        assert "99.999.999/0001-99" in resultado["erros"][0]["mensagem"]
        # Nenhum item criado no banco
        assert ItemCotacao.objects.filter(cotacao=cotacao).count() == 0

    def test_produto_inexistente_acumula_erro(self, cotacao, fornecedor, empresa):
        """codigo_erp desconhecido deve acumular erro sem criar item."""
        arquivo = csv_io("PROD-INVALIDO,33.333.333/0001-33,100.00,10")

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 0
        assert len(resultado["erros"]) == 1
        assert resultado["erros"][0]["linha"] == 2
        assert "Produto" in resultado["erros"][0]["mensagem"]
        assert "PROD-INVALIDO" in resultado["erros"][0]["mensagem"]

    def test_erros_parciais_nao_interrompem_linhas_validas(self, cotacao, produto, fornecedor, empresa):
        """Linha com erro não deve impedir a criação de outras linhas válidas."""
        arquivo = csv_io(
            "PROD-001,33.333.333/0001-33,100.00,5",   # válida
            "PROD-INVALIDO,33.333.333/0001-33,50.00,3",  # erro: produto inexistente
        )

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 1
        assert len(resultado["erros"]) == 1
        assert resultado["total_linhas"] == 2

    # ------------------------------------------------------------------
    # Validações de campos
    # ------------------------------------------------------------------

    def test_preco_invalido_acumula_erro(self, cotacao, empresa):
        """Preço não numérico deve gerar erro na linha."""
        arquivo = csv_io("PROD-001,33.333.333/0001-33,abc,10")

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 0
        assert any("preco_unitario" in e["mensagem"] for e in resultado["erros"])

    def test_quantidade_zero_acumula_erro(self, cotacao, empresa):
        """Quantidade zero (não-positiva) deve gerar erro."""
        arquivo = csv_io("PROD-001,33.333.333/0001-33,100.00,0")

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 0
        assert any("quantidade" in e["mensagem"] for e in resultado["erros"])

    def test_coluna_obrigatoria_ausente_retorna_erro_imediato(self, cotacao, empresa):
        """CSV sem a coluna 'quantidade' deve ser rejeitado antes de processar linhas."""
        arquivo = io.StringIO("codigo_erp,fornecedor_cnpj,preco_unitario\nPROD-001,33.333.333/0001-33,100.00")

        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 0
        assert resultado["total_linhas"] == 0  # nem chegou a ler linhas
        assert any("quantidade" in e["mensagem"] for e in resultado["erros"])

    # ------------------------------------------------------------------
    # Isolamento multi-tenant
    # ------------------------------------------------------------------

    def test_fornecedor_de_outra_empresa_nao_e_encontrado(
        self, cotacao, produto, empresa, empresa_b
    ):
        """
        Um CNPJ que existe no banco mas pertence a empresa_b não deve ser
        encontrado ao importar na cotação de empresa_a.
        """
        # Cria fornecedor exclusivo da empresa_b
        Fornecedor.objects.create(
            empresa=empresa_b,
            razao_social="Fornecedor Beta",
            cnpj="44.444.444/0001-44",
            estado_origem="RJ",
            regime_tributario="simples",
        )

        # Tenta usar o CNPJ da empresa_b na cotação da empresa_a
        arquivo = csv_io("PROD-001,44.444.444/0001-44,100.00,5")
        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        assert resultado["itens_criados"] == 0
        assert len(resultado["erros"]) == 1
        assert "44.444.444/0001-44" in resultado["erros"][0]["mensagem"]
        # Nenhum item de empresa_b foi exposto
        assert ItemCotacao.objects.filter(cotacao=cotacao).count() == 0

    def test_produto_de_outra_empresa_nao_e_encontrado(
        self, cotacao, fornecedor, empresa, empresa_b
    ):
        """
        Um codigo_erp que existe no banco mas pertence a empresa_b não deve ser
        encontrado ao importar na cotação de empresa_a.
        """
        Produto.objects.create(
            empresa=empresa_b,
            codigo_erp="PROD-001",  # mesmo código, empresa diferente
            descricao="Produto Beta",
            ncm="99999999",
        )

        arquivo = csv_io("PROD-001,33.333.333/0001-33,100.00,5")
        resultado = PlanilhaImportService.importar_planilha(cotacao, arquivo, empresa)

        # empresa_a não tem produto com PROD-001 → erro de produto
        assert resultado["itens_criados"] == 0
        assert any("Produto" in e["mensagem"] for e in resultado["erros"])
