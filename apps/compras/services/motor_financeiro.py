from decimal import Decimal


class MotorFinanceiroMVP:
    """
    Motor financeiro puro: sem ORM, sem models, sem request.
    Recebe números e retorna dict com os resultados do cálculo.

    Modelo econômico formal (Fase 1):
    ──────────────────────────────────────────────────────────
    PB  – Preço Base
    TBE – Tributo Bruto Estimado
    CAE – Crédito Aproveitável Estimado
    INR – Imposto Não Recuperável
    CEE – Custo Econômico Efetivo
    ──────────────────────────────────────────────────────────
    """

    @staticmethod
    def _calcular_componentes_economicos(
        preco_base: Decimal,
        iva_efetivo: Decimal,
        percentual_credito: Decimal,
    ) -> dict:
        """
        Separação formal dos componentes econômicos do custo unitário.

        PB  (Preço Base)
            Ponto de entrada do cálculo. Igual ao preço unitário negociado.

        TBE (Tributo Bruto Estimado)
            Carga tributária estimada sobre o preço de compra, antes de
            qualquer abatimento.
            TBE = PB × iva_efetivo

        CAE (Crédito Aproveitável Estimado)
            Parcela que o adquirente consegue recuperar como crédito fiscal.
            O percentual é aplicado ao Preço Base — referência de mercado
            parametrizada no NCM; representa a fração do preço que retorna
            ao caixa via aproveitamento de crédito.
            CAE = PB × percentual_credito

        INR (Imposto Não Recuperável)
            Saldo de tributo que se converte em custo real irrecuperável.
            Limitado a zero: crédito excedente não gera receita.
            INR = max(TBE − CAE, 0)

        CEE (Custo Econômico Efetivo)
            Desembolso real por unidade após o impacto tributário líquido.
            É o número que alimenta o ranking de fornecedores e o IET.
            CEE = PB + INR
        """
        # PB – ponto de partida do cálculo
        pb = preco_base

        # TBE – imposto nominal estimado sobre o preço de compra
        tbe = pb * iva_efetivo

        # CAE – benefício fiscal recuperável estimado
        cae = pb * percentual_credito

        # INR – parcela tributária que vira custo efetivo; nunca negativo
        inr = max(tbe - cae, Decimal("0"))

        # CEE – o que efetivamente sai do caixa por unidade
        cee = pb + inr

        return {
            "preco_base":                  pb,
            "tributo_bruto_estimado":      tbe,
            "credito_aproveitavel_estimado": cae,
            "imposto_nao_recuperavel":     inr,
            "custo_economico_efetivo":     cee,
        }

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

        # Pré-processamento: IVA efetivo após aplicar a redução concedida pelo regime/NCM
        # Este passo é anterior ao modelo econômico formal porque a redução é
        # uma propriedade do NCM/regime, não um componente autônomo do custo.
        iva_efetivo = iva - reducao

        # Componentes econômicos formais (PB, TBE, CAE, INR, CEE)
        """_summary_
                PB  (Preço Base)
                TBE (Tributo Bruto Estimado)
                CAE (Crédito Aproveitável Estimado)
                INR (Imposto Não Recuperável)
                CEE (Custo Econômico Efetivo)
        Returns:
            _type_: _description_
        """
        comp = MotorFinanceiroMVP._calcular_componentes_economicos(
            preco_base=p,
            iva_efetivo=iva_efetivo,
            percentual_credito=credito_pct,
        )

        # Custo total para o volume adquirido: CEE escalado pela quantidade
        desembolso_total = comp["custo_economico_efetivo"] * q

        # Retorna no formato histórico para compatibilidade com CotacaoService,
        # IETService e testes existentes. Os aliases abaixo mapeiam os nomes
        # econômicos formais para os nomes operacionais da camada de persistência.
        return {
            "iva_efetivo":              iva_efetivo,                          # pré-processamento
            "imposto_estimado":         comp["tributo_bruto_estimado"],       # TBE
            "credito_estimado":         comp["credito_aproveitavel_estimado"], # CAE
            "imposto_nao_recuperavel":  comp["imposto_nao_recuperavel"],      # INR
            "desembolso_unitario":      comp["custo_economico_efetivo"],      # CEE
            "desembolso_total":         desembolso_total,                     # CEE × q
        }
