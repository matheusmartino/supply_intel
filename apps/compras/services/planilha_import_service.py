import csv
from decimal import Decimal, InvalidOperation

from ..models import Fornecedor, ItemCotacao, Produto
from .cotacao_service import CotacaoService


class PlanilhaImportService:
    """
    Importa um arquivo CSV de cotação e cria ItemCotacao para cada linha válida.

    Após criar os itens, chama CotacaoService.processar_cotacao() para calcular
    o motor financeiro e os scores automaticamente.

    Responsabilidades:
      - Parsing e validação do CSV (sem pandas, usando csv stdlib)
      - Lookup de Produto e Fornecedor sempre filtrado pela empresa (multi-tenant)
      - Acúmulo de erros sem interromper o processamento das demais linhas
      - Retorno de resumo estruturado
    """

    COLUNAS_OBRIGATORIAS = frozenset({"codigo_erp", "fornecedor_cnpj", "preco_unitario", "quantidade"})

    # ------------------------------------------------------------------
    # Método público principal
    # ------------------------------------------------------------------

    @classmethod
    def importar_planilha(cls, cotacao, arquivo_csv, empresa) -> dict:
        """
        Parâmetros:
            cotacao     – instância de Cotacao (já pertencente à empresa)
            arquivo_csv – file-like object em modo texto (StringIO ou similar)
            empresa     – instância de Empresa do usuário autenticado

        Retorna:
            {
                "total_linhas": int,
                "itens_criados": int,
                "erros": [{"linha": int, "mensagem": str}, ...]
            }
        """
        # --- 1) Tentar montar o reader ---
        try:
            reader = csv.DictReader(arquivo_csv)
            fieldnames = reader.fieldnames or []
        except Exception as exc:
            return cls._resumo(0, 0, [cls._erro(0, f"Arquivo inválido: {exc}")])

        # --- 2) Validar colunas obrigatórias ---
        colunas_ausentes = cls.COLUNAS_OBRIGATORIAS - set(fieldnames)
        if colunas_ausentes:
            msg = f"Colunas obrigatórias ausentes: {', '.join(sorted(colunas_ausentes))}"
            return cls._resumo(0, 0, [cls._erro(0, msg)])

        # --- 3) Processar linhas ---
        linhas = list(reader)
        erros: list[dict] = []
        itens_criados = 0

        for num_linha, row in enumerate(linhas, start=2):  # linha 1 = cabeçalho
            linha_erros = cls._processar_linha(row, num_linha, cotacao, empresa)
            if linha_erros:
                erros.extend(linha_erros)
            else:
                itens_criados += 1

        # --- 4) Processar motor e scores somente se houve itens criados ---
        if itens_criados > 0:
            CotacaoService.processar_cotacao(cotacao)

        return cls._resumo(len(linhas), itens_criados, erros)

    # ------------------------------------------------------------------
    # Processamento de uma linha individual
    # ------------------------------------------------------------------

    @classmethod
    def _processar_linha(cls, row: dict, num_linha: int, cotacao, empresa) -> list[dict]:
        """
        Valida uma linha do CSV, faz lookup de Produto e Fornecedor pela empresa
        e cria o ItemCotacao se tudo estiver correto.

        Retorna lista vazia em caso de sucesso, ou lista de erros.
        """
        erros: list[dict] = []

        # --- Leitura e sanitização dos campos ---
        codigo_erp     = (row.get("codigo_erp") or "").strip()
        fornecedor_cnpj = (row.get("fornecedor_cnpj") or "").strip()
        preco_str      = (row.get("preco_unitario") or "").strip().replace(",", ".")
        qtd_str        = (row.get("quantidade") or "").strip().replace(",", ".")

        # --- Validação de campos obrigatórios não-vazios ---
        if not codigo_erp:
            erros.append(cls._erro(num_linha, "codigo_erp não pode ser vazio."))
        if not fornecedor_cnpj:
            erros.append(cls._erro(num_linha, "fornecedor_cnpj não pode ser vazio."))

        # --- Validação e conversão de preco_unitario ---
        preco: Decimal | None = None
        try:
            preco = Decimal(preco_str)
            if preco <= 0:
                raise ValueError("Deve ser positivo.")
        except (InvalidOperation, ValueError):
            erros.append(cls._erro(num_linha, f"preco_unitario inválido: '{preco_str}'."))

        # --- Validação e conversão de quantidade ---
        quantidade: Decimal | None = None
        try:
            quantidade = Decimal(qtd_str)
            if quantidade <= 0:
                raise ValueError("Deve ser positivo.")
        except (InvalidOperation, ValueError):
            erros.append(cls._erro(num_linha, f"quantidade inválida: '{qtd_str}'."))

        # Aborta a linha se alguma validação básica falhou
        if erros:
            return erros

        # --- Lookup de Produto (isolado por empresa) ---
        produto = (
            Produto.objects
            .filter(empresa=empresa, codigo_erp=codigo_erp)
            .first()
        )
        if produto is None:
            return [cls._erro(
                num_linha,
                f"Produto '{codigo_erp}' não encontrado para esta empresa.",
            )]

        # --- Lookup de Fornecedor (isolado por empresa) ---
        fornecedor = (
            Fornecedor.objects
            .filter(empresa=empresa, cnpj=fornecedor_cnpj)
            .first()
        )
        if fornecedor is None:
            return [cls._erro(
                num_linha,
                f"Fornecedor com CNPJ '{fornecedor_cnpj}' não encontrado para esta empresa.",
            )]

        # --- Criação do item ---
        ItemCotacao.objects.create(
            cotacao=cotacao,
            produto=produto,
            fornecedor=fornecedor,
            preco_unitario=preco,
            quantidade=quantidade,
        )
        return []  # sucesso

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------

    @staticmethod
    def _erro(linha: int, mensagem: str) -> dict:
        return {"linha": linha, "mensagem": mensagem}

    @staticmethod
    def _resumo(total_linhas: int, itens_criados: int, erros: list) -> dict:
        return {
            "total_linhas": total_linhas,
            "itens_criados": itens_criados,
            "erros": erros,
        }
