"""
Serviço de análise estratégica de cotação.

Orquestra tax_intelligence e procurement_optimizer para gerar um resumo
consolidado e executivo da cotação, destacando:
    - Economia potencial
    - Fornecedor dominante
    - Produto de maior impacto

Fluxo:
    ItemCotacao → ItemParaAnalise
              → OtimizadorCotacao.otimizar()
              → AvaliadorCenario.avaliar()
              → AnalisadorEconomia.analisar()
              → ResumoCotacao
"""
from dataclasses import dataclass
from decimal import Decimal

from apps.compras.models import ItemCotacao
from apps.procurement_optimizer.domain.cenario_otimizacao import CenarioOtimizacao
from apps.procurement_optimizer.services.avaliador_cenario import AvaliadorCenario
from apps.procurement_optimizer.services.otimizador_cotacao import OtimizadorCotacao
from apps.tax_intelligence.contratos import ItemParaAnalise
from apps.tax_intelligence.services.analisador_economia import AnalisadorEconomia
from apps.tax_engine.domain.resultado_tributario import ResultadoTributario


# ── Utilidade de mapeamento ───────────────────────────────────────────────────

def _item_cotacao_para_analise(item_cotacao: ItemCotacao) -> ItemParaAnalise:
    """
    Converte ItemCotacao (ORM) para ItemParaAnalise (contrato puro).

    Reutiliza a mesma lógica de mapeamento do OtimizacaoCotacaoService.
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


# ── Contrato de saída ─────────────────────────────────────────────────────────

@dataclass
class ResumoCotacao:
    """
    Resumo executivo estratégico de uma cotação.

    Agrega os principais KPIs para tomada de decisão na análise de compras:
        - Custo atual vs custo otimizado
        - Economia absoluta e percentual
        - Fornecedor dominante na solução otimizada
        - Produto com maior oportunidade de economia

    Campos:
        custo_atual            – soma do desembolso de todos os itens (cenário atual)
        custo_otimizado        – soma do desembolso dos itens selecionados (após otimização)
        economia_total         – diferença absoluta (custo_atual − custo_otimizado)
        percentual_economia    – economia em relação ao custo atual (%)
        fornecedor_dominante   – fornecedor_id com maior itens_ganhos na otimização
        produto_maior_economia – produto_id com maior economia absoluta
    """
    custo_atual: Decimal
    custo_otimizado: Decimal
    economia_total: Decimal
    percentual_economia: Decimal
    fornecedor_dominante: int
    produto_maior_economia: int


# ── Serviço ───────────────────────────────────────────────────────────────────

class AnaliseCotacaoService:
    """
    Serviço de análise estratégica de cotação.

    Responsável por:
        1. Mapear ItemCotacao para contratos puros (ItemParaAnalise)
        2. Orquestrar OtimizadorCotacao para encontrar melhor solução
        3. Orquestrar AvaliadorCenario para quantificar economia
        4. Orquestrar AnalisadorEconomia para detalhar impactos
        5. Consolidar em ResumoCotacao com principais KPIs

    Não acessa banco de dados além da entrada recebida.
    Toda a lógica de análise é pura (sem efeitos colaterais).
    """

    @staticmethod
    def gerar_resumo(itens: list[ItemCotacao]) -> ResumoCotacao:
        """
        Gera um resumo executivo estratégico da cotação.

        Orquestra o fluxo de otimização e análise para fornecer visão consolidada:

            1. Mapear ItemCotacao → ItemParaAnalise
            2. Calcular custo atual (Σ desembolso_total)
            3. Usar OtimizacaoCotacaoService para otimizar (melhor fornecedor/produto)
            4. Usar AnalisadorEconomia para detalhar economia por produto
            5. Extrair KPIs: custo otimizado, economia, fornecedor dominante, produto

        Parâmetros:
            itens – lista de ItemCotacao já processados (com desembolso_total, score, iet_item)

        Retorna:
            ResumoCotacao contendo:
                - custo_atual: desembolso total cenário atual
                - custo_otimizado: desembolso total após otimização
                - economia_total: diferença absoluta
                - percentual_economia: economia / custo_atual × 100
                - fornecedor_dominante: fornecedor_id com maior itens_ganhos
                - produto_maior_economia: produto_id com maior economia

        Exceções:
            ValueError se itens estiver vazio
        """
        if not itens:
            raise ValueError("Lista de itens não pode estar vazia")

        # Passo 1: Mapear para análise
        itens_para_analise = [_item_cotacao_para_analise(item) for item in itens]

        # Passo 2: Custo atual
        custo_atual = sum(i.resultado.desembolso_total for i in itens_para_analise)

        # Passo 3: Otimizar
        cenario = CenarioOtimizacao(itens=itens_para_analise)
        resultado_otimizacao = OtimizadorCotacao.otimizar(cenario)

        # Passo 4: Avaliar
        avaliacao = AvaliadorCenario.avaliar(cenario, resultado_otimizacao)

        # Passo 5: Analisar economia por produto
        resumo_economia = AnalisadorEconomia.analisar(itens_para_analise)

        # Passo 6: Extrair KPIs
        custo_otimizado = resultado_otimizacao.desembolso_total
        economia_total = avaliacao.economia_total
        economia_percentual = avaliacao.percentual_economia

        # Fornecedor dominante: o que ganhou mais itens
        fornecedor_dominante = max(
            avaliacao.impactos_por_fornecedor,
            key=lambda impacto: impacto.itens_ganhos,
        ).fornecedor_id

        # Produto de maior economia
        produto_maior_economia_obj = AnalisadorEconomia.produto_com_maior_economia(
            resumo_economia
        )
        produto_maior_economia = (
            produto_maior_economia_obj.produto_id
            if produto_maior_economia_obj
            else None
        )

        # Passo 7: Consolidar
        return ResumoCotacao(
            custo_atual=custo_atual,
            custo_otimizado=custo_otimizado,
            economia_total=economia_total,
            percentual_economia=economia_percentual,
            fornecedor_dominante=fornecedor_dominante,
            produto_maior_economia=produto_maior_economia,
        )
