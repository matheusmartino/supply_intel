"""
Serviço de otimização de cotação.

Orquestra o módulo procurement_optimizer para calcular o melhor cenário
de fornecedores para uma cotação, minimizando o desembolso total.

Fluxo:
    ItemCotacao (ORM) → ItemParaAnalise (contrato)
                     → OtimizadorCotacao
                     → AvaliadorCenario
                     → AvaliacaoCenario (resultado final)
"""
from decimal import Decimal

from apps.compras.models import ItemCotacao
from apps.procurement_optimizer.domain.cenario_otimizacao import CenarioOtimizacao
from apps.procurement_optimizer.services.avaliador_cenario import AvaliadorCenario
from apps.procurement_optimizer.services.otimizador_cotacao import OtimizadorCotacao
from apps.tax_engine.domain.resultado_tributario import ResultadoTributario
from apps.tax_intelligence.contratos import ItemParaAnalise


def _item_cotacao_para_analise(item_cotacao: ItemCotacao) -> ItemParaAnalise:
    """
    Converte um ItemCotacao (ORM) para ItemParaAnalise (contrato de inteligência).

    Responsável por:
        1. Construir ResultadoTributario a partir dos campos já calculados
        2. Mapear as chaves e normalizações necessárias
        3. Manter None como fallback para campos opcionais

    Nota: imposto_estimado é recalculado a partir de preco e iva_aplicado.
    """
    iva_efetivo = item_cotacao.iva_aplicado or Decimal("0")
    preco = item_cotacao.preco_unitario or Decimal("0")

    # Recalcular TBE = preço × IVA efetivo
    imposto_estimado = preco * iva_efetivo

    resultado = ResultadoTributario(
        iva_efetivo=iva_efetivo,
        imposto_estimado=imposto_estimado,
        credito_estimado=item_cotacao.credito_estimado or Decimal("0"),
        imposto_nao_recuperavel=item_cotacao.imposto_nao_recuperavel or Decimal("0"),
        desembolso_unitario=item_cotacao.desembolso_unitario or Decimal("0"),
        desembolso_total=item_cotacao.desembolso_total or Decimal("0"),
    )

    return ItemParaAnalise(
        item_id=item_cotacao.pk,
        produto_id=item_cotacao.produto_id,
        fornecedor_id=item_cotacao.fornecedor_id,
        resultado=resultado,
        score=item_cotacao.score,
        iet=item_cotacao.iet_item,
    )


class OtimizacaoCotacaoService:
    """
    Serviço de otimização de cotação.

    Responsável por:
        1. Mapear ItemCotacao (ORM) para ItemParaAnalise (contrato puro)
        2. Criar CenarioOtimizacao
        3. Chamar OtimizadorCotacao para escolher melhores fornecedores
        4. Chamar AvaliadorCenario para calcular economia
        5. Retornar AvaliacaoCenario com resultado consolidado

    Não acessa banco de dados além da entrada recebida.
    Toda a lógica de otimização é pura (sem efeitos colaterais).
    """

    @staticmethod
    def otimizar_cotacao(itens: list[ItemCotacao]):
        """
        Otimiza uma cotação escolhendo o melhor fornecedor para cada produto.

        Algoritmo:
            Para cada produto, seleciona o fornecedor com menor desembolso_total.

        Parâmetros:
            itens – lista de ItemCotacao já processados (com desembolso_total
                    e outras métricas calculadas)

        Retorna:
            AvaliacaoCenario com:
                - resultado_otimizacao: cesta otimizada
                - economia_total e percentual_economia
                - impactos_por_fornecedor: análise de ganhos/perdas por supplier

        Exceções:
            ValueError se a lista de itens for vazia
        """
        if not itens:
            raise ValueError("Lista de itens não pode estar vazia")

        # Mapear ItemCotacao → ItemParaAnalise
        itens_para_analise = [_item_cotacao_para_analise(item) for item in itens]

        # Criar cenário de otimização
        cenario = CenarioOtimizacao(itens=itens_para_analise)

        # Executar otimização greedy
        resultado_otimizacao = OtimizadorCotacao.otimizar(cenario)

        # Avaliar economia e impactos
        avaliacao = AvaliadorCenario.avaliar(cenario, resultado_otimizacao)

        return avaliacao
