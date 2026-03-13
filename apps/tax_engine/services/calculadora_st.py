from dataclasses import dataclass
from decimal import Decimal

from apps.tax_engine.domain.contexto_tributario import ContextoTributario


@dataclass
class ResultadoST:
    """
    Resultado do cálculo de Substituição Tributária.

    Campos (nomenclatura conforme TAX_DECISION_MATRIX):
        base_st          – base de cálculo do ICMS ST: preço × (1 + IVA)
        icms_total       – imposto total sobre a base ST: base_st × alíquota_destino
        icms_proprio     – ICMS da operação própria: preço × alíquota_origem
        icms_st          – parcela ST devida: icms_total − icms_proprio
    """
    base_st: Decimal
    icms_total: Decimal
    icms_proprio: Decimal
    icms_st: Decimal


class CalculadoraSubstituicaoTributaria:
    """
    Calcula o ICMS-ST para produtos com perfil ST.

    Fórmula (TAX_DECISION_MATRIX — Regra de Substituição Tributária):

        base_ST     = preço × (1 + IVA)
        ICMS_total  = base_ST × alíquota_ICMS_destino
        ICMS_próprio = preço × alíquota_ICMS_origem
        ICMS_ST     = ICMS_total − ICMS_próprio

    O ICMS_ST é imposto não recuperável e compõe o custo real de aquisição.

    Observações sobre esta versão inicial:
        - Alíquota de origem e destino são derivadas do contexto via iva_medio
          e reducao_percentual (mesma convenção do MotorFinanceiroMVP).
        - Operação INTERNA: alíquota_origem == alíquota_destino → ICMS_ST tende a zero.
        - Operação INTERESTADUAL: alíquotas distintas → ICMS_ST positivo.
        - Não integrado ao MotorFinanceiroMVP nesta versão inicial.
    """

    @staticmethod
    def calcular_icms_st(contexto: ContextoTributario) -> ResultadoST:
        """
        Calcula o ICMS-ST a partir do ContextoTributario.

        Convenção de alíquotas nesta versão:
            alíquota_destino = contexto.iva_medio
            alíquota_origem  = contexto.iva_medio − contexto.reducao_percentual
              (a reducao_percentual representa o diferencial entre origem e destino
               em operações interestaduais; em operações internas é zero)

        Parâmetros:
            contexto – ContextoTributario com preco_unitario, iva_medio e
                       reducao_percentual já resolvidos pelo caller
        """
        preco = Decimal(str(contexto.preco_unitario))
        iva = Decimal(str(contexto.iva_medio))
        reducao = Decimal(str(contexto.reducao_percentual))

        aliquota_destino = iva
        aliquota_origem = iva - reducao

        # base_ST = preço × (1 + IVA)
        base_st = preco * (Decimal("1") + iva)

        # ICMS_total = base_ST × alíquota do estado destino
        icms_total = base_st * aliquota_destino

        # ICMS_próprio = preço × alíquota do estado origem
        icms_proprio = preco * aliquota_origem

        # ICMS_ST = diferença entre o imposto devido na cadeia e o já recolhido
        icms_st = max(icms_total - icms_proprio, Decimal("0"))

        return ResultadoST(
            base_st=base_st,
            icms_total=icms_total,
            icms_proprio=icms_proprio,
            icms_st=icms_st,
        )
