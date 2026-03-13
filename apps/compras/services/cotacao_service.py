from decimal import Decimal

from ..models import ItemCotacao, NCMBase, NCMEmpresa
from .iet_service import IETService
from .score_service import ScoreService
from apps.tax_engine.contexto_factory import ContextoTributarioFactory, DadosNCM
from apps.tax_engine.motor_tributario import MotorTributario

# Fallback usado quando o NCM do produto não existe na tabela NCMBase
_NCM_FALLBACK = {
    "iva_medio": Decimal("0"),
    "reducao_percentual": Decimal("0"),
    "percentual_credito_medio": Decimal("0"),
}

_motor = MotorTributario()


class CotacaoService:
    """
    Orquestra o processamento de uma cotação:
      1. Busca todos os itens da cotação
      2. Para cada item, resolve NCM → monta ContextoTributario via factory
         → executa MotorTributario → persiste ResultadoTributario
      3. Aplica o ScoreService sobre os desembolsos
      4. Persiste os scores
      5. Calcula e persiste IET por item
      6. Atualiza IET histórico dos fornecedores
    """

    @staticmethod
    def processar_cotacao(cotacao) -> None:
        itens = (
            ItemCotacao.objects
            .filter(cotacao=cotacao)
            .select_related("produto", "fornecedor", "cotacao__empresa")
        )

        lista_para_score = []

        for item in itens:
            # --- 1) Resolver parâmetros do NCM ---
            # Prioridade: NCMEmpresa (configuração do tenant) → NCMBase (global) → fallback zero
            ncm_empresa = NCMEmpresa.objects.filter(
                empresa=cotacao.empresa,
                codigo=item.produto.ncm,
                ativo=True,
            ).first()

            if ncm_empresa:
                iva_medio          = ncm_empresa.iva_medio
                reducao_percentual = ncm_empresa.reducao_iva
                # percentual_credito_medio: NCMEmpresa não tem esse campo;
                # busca no NCMBase como referência de mercado
                try:
                    percentual_credito_medio = NCMBase.objects.get(
                        ncm=item.produto.ncm
                    ).percentual_credito_medio
                except NCMBase.DoesNotExist:
                    percentual_credito_medio = _NCM_FALLBACK["percentual_credito_medio"]
            else:
                try:
                    ncm_base = NCMBase.objects.get(ncm=item.produto.ncm)
                    iva_medio                = ncm_base.iva_medio
                    reducao_percentual       = ncm_base.reducao_percentual
                    percentual_credito_medio = ncm_base.percentual_credito_medio
                except NCMBase.DoesNotExist:
                    iva_medio                = _NCM_FALLBACK["iva_medio"]
                    reducao_percentual       = _NCM_FALLBACK["reducao_percentual"]
                    percentual_credito_medio = _NCM_FALLBACK["percentual_credito_medio"]

            # --- 2) Montar ContextoTributario via factory ---
            ncm_dados = DadosNCM(
                iva_medio=iva_medio,
                reducao_percentual=reducao_percentual,
                percentual_credito_medio=percentual_credito_medio,
            )
            contexto = ContextoTributarioFactory.criar_de_item_cotacao(item, ncm_dados)

            # --- 3) Executar motor tributário ---
            resultado = _motor.calcular(contexto)

            # --- 4) Persistir campos calculados (score e iet ainda vazios) ---
            item.iva_aplicado            = resultado.iva_efetivo
            item.credito_estimado        = resultado.credito_estimado
            item.imposto_nao_recuperavel = resultado.imposto_nao_recuperavel
            item.desembolso_unitario     = resultado.desembolso_unitario
            item.desembolso_total        = resultado.desembolso_total
            item.save(update_fields=[
                "iva_aplicado",
                "credito_estimado",
                "imposto_nao_recuperavel",
                "desembolso_unitario",
                "desembolso_total",
            ])

            # CEE = desembolso_unitario (Custo Econômico Efetivo)
            # produto_id define o grupo de comparação para o Score Econômico
            lista_para_score.append({
                "item_id":    item.pk,
                "produto_id": item.produto_id,
                "cee":        resultado.desembolso_unitario,
            })

        # --- 5) Calcular Score Econômico por produto (Modelo 2.0) ---
        # Agrupa por produto_id; dentro de cada grupo, o menor CEE recebe 100.
        lista_com_scores = ScoreService.calcular_score_economico(lista_para_score)

        # --- 6) Persistir scores ---
        for entrada in lista_com_scores:
            ItemCotacao.objects.filter(pk=entrada["item_id"]).update(
                score=entrada["score"]
            )

        # --- 7) Calcular IET por item ---
        IETService.calcular_iet_cotacao(cotacao)

        # --- 8) Atualizar IET histórico de cada fornecedor envolvido ---
        # Recarrega itens para pegar scores e iet_item já persistidos
        itens_atualizados = (
            ItemCotacao.objects
            .filter(cotacao=cotacao)
            .select_related("fornecedor")
        )
        fornecedores_unicos = {item.fornecedor for item in itens_atualizados}
        for forn in fornecedores_unicos:
            IETService.atualizar_iet_historico(forn, cotacao.empresa)
