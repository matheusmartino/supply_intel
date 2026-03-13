from decimal import Decimal

# ── Pesos padrão usados quando não há ParametrizacaoIET configurada ──────────
PESO_CREDITO  = Decimal("0.35")
PESO_CUSTO    = Decimal("0.45")
PESO_SELETIVO = Decimal("0.10")
PESO_REGIME   = Decimal("0.10")

# ── Fatores de regime: quanto cada regime contribui para o score de regime ───
FATOR_REGIME = {
    "lucro_real":      Decimal("1.0"),
    "lucro_presumido": Decimal("0.8"),
    "simples":         Decimal("0.4"),
    "mei":             Decimal("0.3"),
}


def calcular_iet_item(
    item,
    melhor_desembolso_item: Decimal,
    params=None,
    ncm_incide_seletivo: bool = False,
) -> Decimal:
    """
    IET 1.0 — cálculo ponderado por credito, custo, seletivo e regime.
    Método puro: não acessa banco de dados.

    Parâmetros:
        item                   – objeto com atributos:
                                 credito_estimado, preco_unitario,
                                 desembolso_total, fornecedor.incidencia_seletivo,
                                 fornecedor.regime_tributario
        melhor_desembolso_item – menor desembolso_total do produto nesta cotação
        params                 – ParametrizacaoIET da empresa (opcional);
                                 se None, usa as constantes-padrão do módulo
        ncm_incide_seletivo    – True quando o NCM da empresa marca incide_seletivo
    """
    if params is not None:
        peso_credito  = params.peso_credito
        peso_custo    = params.peso_custo
        peso_seletivo = params.peso_seletivo
        peso_regime   = params.peso_regime
        fator = params.fator_para_regime(item.fornecedor.regime_tributario)
    else:
        peso_credito  = PESO_CREDITO
        peso_custo    = PESO_CUSTO
        peso_seletivo = PESO_SELETIVO
        peso_regime   = PESO_REGIME
        fator = FATOR_REGIME.get(item.fornecedor.regime_tributario, Decimal("0.3"))

    credito    = item.credito_estimado or Decimal("0")
    preco      = item.preco_unitario   or Decimal("0")
    desembolso = item.desembolso_total or Decimal("0")

    score_credito = credito / preco if preco else Decimal("0")
    score_custo   = melhor_desembolso_item / desembolso if desembolso else Decimal("0")

    incide     = item.fornecedor.incidencia_seletivo or ncm_incide_seletivo
    penalidade = Decimal("1") if incide else Decimal("0")

    iet = (
        peso_credito  * score_credito
        + peso_custo  * score_custo
        - peso_seletivo * penalidade
        + peso_regime * fator
    ) * Decimal("100")

    iet = max(Decimal("0"), min(Decimal("100"), iet))
    return iet.quantize(Decimal("0.01"))


def calcular_iet_por_inr(inr: Decimal, menor_inr: Decimal) -> Decimal:
    """
    IET 2.0 — pontuação pura baseada no INR (Imposto Não Recuperável).

    Lógica:
        Dentro de cada grupo-produto, o fornecedor com menor INR é a
        referência de eficiência tributária máxima.
        IET = 100 × (menor_inr / inr)

    Invariantes:
        - INR = 0 → custo tributário nulo → IET máximo (100)
        - Melhor fornecedor do produto → IET exatamente 100
        - Resultado clampado em [0, 100]
    """
    if inr == Decimal("0"):
        return Decimal("100.00")
    raw = (menor_inr / inr) * Decimal("100")
    return max(Decimal("0"), min(Decimal("100"), raw)).quantize(Decimal("0.01"))
