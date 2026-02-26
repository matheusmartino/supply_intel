from decimal import Decimal


class MotorFinanceiroMVP:
    """
    Motor financeiro puro: sem ORM, sem models, sem request.
    Recebe números e retorna dict com os resultados do cálculo.
    """

    @staticmethod
    def calcular(
        preco_unitario: Decimal,
        quantidade: Decimal,
        iva_medio: Decimal,
        reducao_percentual: Decimal,
        percentual_credito: Decimal,
    ) -> dict:
        """
        Calcula o desembolso real considerando IVA e crédito estimado.

        Parâmetros (todos como Decimal ou numérico):
            preco_unitario      – preço de compra por unidade
            quantidade          – volume adquirido
            iva_medio           – IVA médio do NCM (ex: 0.27 para 27%)
            reducao_percentual  – redução aplicada sobre o IVA (ex: 0.05 para 5%)
            percentual_credito  – crédito estimado do fornecedor (ex: 0.10 para 10%)

        Retorna dict com cada etapa do cálculo.
        """
        p = Decimal(str(preco_unitario))
        q = Decimal(str(quantidade))
        iva = Decimal(str(iva_medio))
        reducao = Decimal(str(reducao_percentual))
        credito_pct = Decimal(str(percentual_credito))

        # 1) IVA efetivo após aplicar a redução concedida pelo regime/NCM
        iva_efetivo = iva - reducao

        # 2) Imposto estimado a pagar sobre o preço unitário
        imposto_estimado = p * iva_efetivo

        # 3) Crédito que o fornecedor consegue recuperar/repassar
        credito_estimado = p * credito_pct

        # 4) Parcela do imposto que não será recuperada (nunca negativo)
        imposto_nao_recuperavel = max(imposto_estimado - credito_estimado, Decimal("0"))

        # 5) Custo real unitário incluindo a carga tributária não recuperável
        desembolso_unitario = p + imposto_nao_recuperavel

        # 6) Custo total para o volume adquirido
        desembolso_total = desembolso_unitario * q

        return {
            "iva_efetivo": iva_efetivo,
            "imposto_estimado": imposto_estimado,
            "credito_estimado": credito_estimado,
            "imposto_nao_recuperavel": imposto_nao_recuperavel,
            "desembolso_unitario": desembolso_unitario,
            "desembolso_total": desembolso_total,
        }
