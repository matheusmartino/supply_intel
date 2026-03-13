from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from apps.tax_engine.domain.contexto_tributario import ContextoTributario
from apps.tax_engine.domain.resultado_tributario import ResultadoTributario
from apps.tax_engine.services.calculadora_impostos import MotorFinanceiroMVP
from apps.tax_engine.services.calculadora_score import calcular_score_economico
from apps.tax_engine.services.calculadora_iet import calcular_iet_item


# ── Adaptadores internos ──────────────────────────────────────────────────────

@dataclass
class _FornecedorProxy:
    """
    Adaptador interno que expõe a interface de fornecedor esperada por
    calcular_iet_item sem depender de ORM.
    """
    regime_tributario: str
    incidencia_seletivo: bool = False


@dataclass
class _ItemProxy:
    """
    Adaptador interno que expõe a interface de item esperada por
    calcular_iet_item sem depender de ORM.
    """
    credito_estimado: Decimal
    preco_unitario: Decimal
    desembolso_total: Decimal
    fornecedor: _FornecedorProxy


# ── Contratos públicos da fachada ─────────────────────────────────────────────

@dataclass
class EntradaMotor:
    """
    Unidade de entrada para processamento em lote pelo MotorTributario.

    Campos:
        contexto                       – ContextoTributario com todos os dados
                                         tributários do item
        item_id                        – identificador do item (opaco para o motor)
        produto_id                     – identificador do produto, define o grupo
                                         de comparação para score e IET
        incidencia_seletivo_fornecedor – True se o fornecedor incide imposto
                                         seletivo
        ncm_incide_seletivo            – True se o NCM da empresa marca
                                         incide_seletivo
    """
    contexto: ContextoTributario
    item_id: int
    produto_id: int
    incidencia_seletivo_fornecedor: bool = False
    ncm_incide_seletivo: bool = False


@dataclass
class ResultadoCompleto:
    """
    Saída unificada do MotorTributario para processamento em lote.

    Agrega:
        resultado – ResultadoTributario com os componentes econômicos
        score     – Score econômico relativo ao melhor CEE do produto (0–100)
        iet       – Índice de Eficiência Tributária ponderado (0–100)
    """
    item_id: int
    produto_id: int
    resultado: ResultadoTributario
    score: Optional[Decimal] = None
    iet: Optional[Decimal] = None


# ── Fachada ───────────────────────────────────────────────────────────────────

class MotorTributario:
    """
    Fachada do Tax Engine.

    Centraliza e orquestra a execução completa do motor tributário:

        1. MotorFinanceiroMVP        – cálculo econômico (TBE → CAE → INR → CEE)
        2. calcular_score_economico  – ranking relativo por produto
        3. calcular_iet_item         – Índice de Eficiência Tributária

    Fluxo:
        contexto → MotorFinanceiroMVP → ResultadoTributario → score → iet

    Métodos públicos:
        calcular(contexto)              – item único, retorna ResultadoTributario
        calcular_lote(entradas, params) – lote com score e IET
    """

    def calcular(self, contexto: ContextoTributario) -> ResultadoTributario:
        """
        Executa o motor financeiro para um único contexto tributário.

        Retorna ResultadoTributario com todos os componentes econômicos.
        Score e IET não são calculados neste método — use calcular_lote
        quando comparação entre fornecedores for necessária.
        """
        dados = MotorFinanceiroMVP.calcular(
            preco_unitario=contexto.preco_unitario,
            quantidade=contexto.quantidade,
            iva_medio=contexto.iva_medio,
            reducao_percentual=contexto.reducao_percentual,
            percentual_credito=contexto.percentual_credito,
        )
        return ResultadoTributario(
            iva_efetivo=dados["iva_efetivo"],
            imposto_estimado=dados["imposto_estimado"],
            credito_estimado=dados["credito_estimado"],
            imposto_nao_recuperavel=dados["imposto_nao_recuperavel"],
            desembolso_unitario=dados["desembolso_unitario"],
            desembolso_total=dados["desembolso_total"],
        )

    def calcular_lote(
        self,
        entradas: list[EntradaMotor],
        params=None,
    ) -> list[ResultadoCompleto]:
        """
        Processa um lote de entradas e aplica score econômico e IET.

        Fluxo por entrada:
            1. MotorFinanceiroMVP       → ResultadoTributario
            2. calcular_score_economico → score relativo por produto (0–100)
            3. calcular_iet_item        → IET ponderado (0–100)

        Parâmetros:
            entradas – lista de EntradaMotor com contexto e metadados
            params   – ParametrizacaoIET da empresa (opcional);
                       se None, usa os pesos-padrão do calculadora_iet

        Retorna lista de ResultadoCompleto na mesma ordem das entradas.
        """
        if not entradas:
            return []

        # Passo 1: calcular resultado tributário para cada entrada
        pares: list[tuple[EntradaMotor, ResultadoTributario]] = [
            (entrada, self.calcular(entrada.contexto))
            for entrada in entradas
        ]

        # Passo 2: calcular score econômico relativo por produto
        lista_score = [
            {
                "item_id":    entrada.item_id,
                "produto_id": entrada.produto_id,
                "cee":        resultado.desembolso_unitario,
            }
            for entrada, resultado in pares
        ]
        lista_score = calcular_score_economico(lista_score)
        mapa_score: dict[int, Decimal] = {
            item["item_id"]: item["score"] for item in lista_score
        }

        # Passo 3: determinar melhor desembolso por produto para referência do IET
        melhor_por_produto: dict[int, Decimal] = {}
        for entrada, resultado in pares:
            pid = entrada.produto_id
            desembolso = resultado.desembolso_total
            if pid not in melhor_por_produto or desembolso < melhor_por_produto[pid]:
                melhor_por_produto[pid] = desembolso

        # Passo 4: calcular IET para cada item usando adaptadores internos
        saidas: list[ResultadoCompleto] = []
        for entrada, resultado in pares:
            fornecedor_proxy = _FornecedorProxy(
                regime_tributario=entrada.contexto.regime_fornecedor,
                incidencia_seletivo=entrada.incidencia_seletivo_fornecedor,
            )
            item_proxy = _ItemProxy(
                credito_estimado=resultado.credito_estimado,
                preco_unitario=entrada.contexto.preco_unitario,
                desembolso_total=resultado.desembolso_total,
                fornecedor=fornecedor_proxy,
            )
            melhor_desembolso = melhor_por_produto[entrada.produto_id]
            iet = calcular_iet_item(
                item=item_proxy,
                melhor_desembolso_item=melhor_desembolso,
                params=params,
                ncm_incide_seletivo=entrada.ncm_incide_seletivo,
            )

            saidas.append(ResultadoCompleto(
                item_id=entrada.item_id,
                produto_id=entrada.produto_id,
                resultado=resultado,
                score=mapa_score.get(entrada.item_id),
                iet=iet,
            ))

        return saidas
