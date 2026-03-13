from dataclasses import dataclass
from decimal import Decimal

from apps.tax_engine.domain.contexto_tributario import ContextoTributario


@dataclass
class DadosNCM:
    """
    Parâmetros tributários do NCM já resolvidos pelo caller.

    Separado da factory porque a resolução envolve acesso ao banco
    (NCMEmpresa → NCMBase → fallback zero), responsabilidade que
    pertence à camada de serviço, não à factory.

    Campos:
        iva_medio                – alíquota efetiva do NCM
        reducao_percentual       – redução aplicada sobre o IVA
        percentual_credito_medio – crédito médio de referência do NCM;
                                   usado como fallback quando o fornecedor
                                   não tem percentual_credito_estimado
    """
    iva_medio: Decimal
    reducao_percentual: Decimal
    percentual_credito_medio: Decimal


class ContextoTributarioFactory:
    """
    Factory responsável por montar um ContextoTributario a partir de um
    item de cotação e dos dados de NCM já resolvidos.

    Não acessa banco de dados. Apenas lê atributos já carregados nos
    objetos recebidos por parâmetro e monta o contexto de entrada do
    Tax Engine.

    Dependências esperadas nos objetos recebidos:

        item_cotacao
            .preco_unitario
            .quantidade
            .produto.ncm
            .fornecedor.estado_origem
            .fornecedor.regime_tributario
            .fornecedor.percentual_credito_estimado  ← pode ser None
            .cotacao.empresa.estado
            .cotacao.empresa.regime_tributario

        ncm_dados (DadosNCM)
            .iva_medio
            .reducao_percentual
            .percentual_credito_medio
    """

    @staticmethod
    def criar_de_item_cotacao(
        item_cotacao,
        ncm_dados: DadosNCM,
    ) -> ContextoTributario:
        """
        Monta e retorna um ContextoTributario para o item informado.

        Regra de crédito:
            Usa o percentual específico do fornecedor quando disponível.
            Caso contrário, aplica a média de referência do NCM.
        """
        percentual_credito = (
            item_cotacao.fornecedor.percentual_credito_estimado
            if item_cotacao.fornecedor.percentual_credito_estimado is not None
            else ncm_dados.percentual_credito_medio
        )

        return ContextoTributario(
            ncm=item_cotacao.produto.ncm,
            estado_origem=item_cotacao.fornecedor.estado_origem,
            estado_destino=item_cotacao.cotacao.empresa.estado,
            regime_empresa=item_cotacao.cotacao.empresa.regime_tributario,
            regime_fornecedor=item_cotacao.fornecedor.regime_tributario,
            preco_unitario=item_cotacao.preco_unitario,
            quantidade=item_cotacao.quantidade,
            iva_medio=ncm_dados.iva_medio,
            reducao_percentual=ncm_dados.reducao_percentual,
            percentual_credito=percentual_credito,
        )
