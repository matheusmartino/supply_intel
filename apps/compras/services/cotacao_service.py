from decimal import Decimal

from ..models import ItemCotacao, NCMBase
from .motor_financeiro import MotorFinanceiroMVP
from .score_service import ScoreService

# Fallback usado quando o NCM do produto não existe na tabela NCMBase
_NCM_FALLBACK = {
    "iva_medio": Decimal("0"),
    "reducao_percentual": Decimal("0"),
    "percentual_credito_medio": Decimal("0"),
}


class CotacaoService:
    """
    Orquestra o processamento de uma cotação:
      1. Busca todos os itens da cotação
      2. Para cada item, chama o MotorFinanceiroMVP com os dados do NCM e do fornecedor
      3. Persiste os campos calculados
      4. Aplica o ScoreService sobre os desembolsos totais
      5. Persiste os scores
    """

    @staticmethod
    def processar_cotacao(cotacao) -> None:
        itens = (
            ItemCotacao.objects
            .filter(cotacao=cotacao)
            .select_related("produto", "fornecedor")
        )

        lista_para_score = []

        for item in itens:
            # --- 1) Buscar parâmetros do NCM ---
            try:
                ncm_base = NCMBase.objects.get(ncm=item.produto.ncm)
                iva_medio = ncm_base.iva_medio
                reducao_percentual = ncm_base.reducao_percentual
                percentual_credito_medio = ncm_base.percentual_credito_medio
            except NCMBase.DoesNotExist:
                # NCM ainda não cadastrado: assume carga zero para não travar o fluxo
                iva_medio = _NCM_FALLBACK["iva_medio"]
                reducao_percentual = _NCM_FALLBACK["reducao_percentual"]
                percentual_credito_medio = _NCM_FALLBACK["percentual_credito_medio"]

            # --- 2) Determinar percentual de crédito ---
            # Prioridade: valor específico do fornecedor; fallback: média do NCM
            percentual_credito = item.fornecedor.percentual_credito_estimado
            if percentual_credito is None:
                percentual_credito = percentual_credito_medio

            # --- 3) Chamar o motor financeiro puro ---
            resultado = MotorFinanceiroMVP.calcular(
                preco_unitario=item.preco_unitario,
                quantidade=item.quantidade,
                iva_medio=iva_medio,
                reducao_percentual=reducao_percentual,
                percentual_credito=percentual_credito,
            )

            # --- 4) Persistir campos calculados (score ainda vazio) ---
            item.iva_aplicado = resultado["iva_efetivo"]
            item.credito_estimado = resultado["credito_estimado"]
            item.imposto_nao_recuperavel = resultado["imposto_nao_recuperavel"]
            item.desembolso_unitario = resultado["desembolso_unitario"]
            item.desembolso_total = resultado["desembolso_total"]
            item.save(update_fields=[
                "iva_aplicado",
                "credito_estimado",
                "imposto_nao_recuperavel",
                "desembolso_unitario",
                "desembolso_total",
            ])

            lista_para_score.append({
                "item_id": item.pk,
                "desembolso_total": resultado["desembolso_total"],
            })

        # --- 5) Calcular scores relativos ---
        lista_com_scores = ScoreService.calcular_scores(lista_para_score)

        # --- 6) Persistir scores ---
        for entrada in lista_com_scores:
            ItemCotacao.objects.filter(pk=entrada["item_id"]).update(
                score=entrada["score"]
            )
