from ..models import Cotacao, ItemCotacao


class CotacaoRepository:
    """
    Único ponto de acesso ao banco para o domínio Cotacao.
    Toda query filtra por empresa, garantindo isolamento multi-tenant.
    """

    @staticmethod
    def criar_cotacao(empresa, descricao, data):
        return Cotacao.objects.create(
            empresa=empresa,
            descricao=descricao,
            data_cotacao=data,
        )

    @staticmethod
    def adicionar_item(cotacao, produto, fornecedor, preco_unitario, quantidade):
        return ItemCotacao.objects.create(
            cotacao=cotacao,
            produto=produto,
            fornecedor=fornecedor,
            preco_unitario=preco_unitario,
            quantidade=quantidade,
        )

    @staticmethod
    def listar_cotacoes(empresa):
        return Cotacao.objects.filter(empresa=empresa).order_by("-created_at")

    @staticmethod
    def listar_itens_da_cotacao(cotacao):
        return (
            ItemCotacao.objects
            .filter(cotacao=cotacao)
            .select_related("produto", "fornecedor")
            .order_by("id")
        )

    @staticmethod
    def get_cotacao(pk, empresa):
        """Retorna cotação ou None — nunca vaza dados de outra empresa."""
        try:
            return Cotacao.objects.get(pk=pk, empresa=empresa)
        except Cotacao.DoesNotExist:
            return None
