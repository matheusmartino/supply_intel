import io
from decimal import Decimal, InvalidOperation

import openpyxl
from openpyxl import Workbook

from ..models import NCMEmpresa

_COLUNAS = [
    "codigo_ncm", "descricao", "iva_medio", "reducao_iva",
    "incide_seletivo", "sujeito_st", "monofasico", "ativo",
]

_BOOL_TRUE = {"true", "1", "sim", "s", "yes", "y"}
_BOOL_FALSE = {"false", "0", "não", "nao", "n", "no"}


def _parse_bool(valor, padrao=False):
    if valor is None:
        return padrao
    v = str(valor).strip().lower()
    if v in _BOOL_TRUE:
        return True
    if v in _BOOL_FALSE:
        return False
    return padrao


def _parse_decimal(valor):
    if valor is None:
        return None
    try:
        return Decimal(str(valor).strip().replace(",", "."))
    except InvalidOperation:
        return None


def _para_codigo(valor):
    """Converte célula (str, int ou float) para string de 8 dígitos com zero-fill."""
    if valor is None:
        return ""
    if isinstance(valor, float):
        valor = int(valor)
    return str(valor).strip().zfill(8)


class NCMImportService:

    @staticmethod
    def gerar_modelo() -> bytes:
        """Retorna bytes de um xlsx com cabeçalho e 2 linhas de exemplo."""
        wb = Workbook()
        ws = wb.active
        ws.title = "NCMs"
        ws.append(_COLUNAS)
        ws.append(["39020000", "Polipropileno", "0.2700", "0.0000", "FALSE", "FALSE", "FALSE", "TRUE"])
        ws.append(["84149090", "Compressores de ar", "0.2200", "0.0500", "FALSE", "TRUE", "FALSE", "TRUE"])
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    @staticmethod
    def processar_planilha(arquivo) -> dict:
        """
        Lê o arquivo xlsx e retorna:
        {
            "total": int,
            "validas": [{"codigo": ..., "descricao": ..., ...}, ...],
            "erros":   [{"linha": int, "mensagem": str}, ...],
        }
        Todos os valores em "validas" são tipos primitivos Python (serializáveis em JSON/session).
        """
        try:
            wb = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        except Exception as exc:
            return {
                "total": 0,
                "validas": [],
                "erros": [{"linha": 0, "mensagem": f"Arquivo inválido: {exc}"}],
            }

        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))

        if not rows:
            return {"total": 0, "validas": [], "erros": [{"linha": 0, "mensagem": "Planilha vazia."}]}

        # Valida cabeçalho (case-insensitive, strip)
        cabecalho = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
        ausentes = [col for col in _COLUNAS if col not in cabecalho]
        if ausentes:
            return {
                "total": 0,
                "validas": [],
                "erros": [{"linha": 1, "mensagem": f"Colunas ausentes: {', '.join(ausentes)}."}],
            }

        idx = {col: cabecalho.index(col) for col in _COLUNAS}
        validas = []
        erros = []

        for linha_num, row in enumerate(rows[1:], start=2):
            def cell(col, row=row):
                i = idx[col]
                return row[i] if i < len(row) else None

            codigo = _para_codigo(cell("codigo_ncm"))
            descricao = str(cell("descricao") or "").strip()
            iva_medio = _parse_decimal(cell("iva_medio"))
            reducao_iva_raw = _parse_decimal(cell("reducao_iva"))
            reducao_iva = reducao_iva_raw if reducao_iva_raw is not None else Decimal("0")
            incide_seletivo = _parse_bool(cell("incide_seletivo"))
            sujeito_st = _parse_bool(cell("sujeito_st"))
            monofasico = _parse_bool(cell("monofasico"))
            ativo = _parse_bool(cell("ativo"), padrao=True)

            erros_linha = []
            if not codigo or not codigo.isdigit() or len(codigo) != 8:
                erros_linha.append("codigo_ncm deve ter exatamente 8 dígitos numéricos.")
            if not descricao:
                erros_linha.append("descricao é obrigatória.")
            if iva_medio is None:
                erros_linha.append("iva_medio inválido ou ausente.")
            elif iva_medio < 0:
                erros_linha.append("iva_medio não pode ser negativo.")
            if iva_medio is not None and reducao_iva > iva_medio:
                erros_linha.append("reducao_iva não pode ser maior que iva_medio.")

            if erros_linha:
                erros.append({"linha": linha_num, "mensagem": "; ".join(erros_linha)})
            else:
                validas.append({
                    "codigo": codigo,
                    "descricao": descricao,
                    "iva_medio": str(iva_medio),
                    "reducao_iva": str(reducao_iva),
                    "incide_seletivo": incide_seletivo,
                    "sujeito_st": sujeito_st,
                    "monofasico": monofasico,
                    "ativo": ativo,
                })

        return {"total": len(rows) - 1, "validas": validas, "erros": erros}

    @staticmethod
    def persistir(empresa, validas: list) -> int:
        """
        Salva as linhas válidas via update_or_create usando (empresa, codigo) como lookup.
        Retorna a quantidade de registros persistidos.
        """
        count = 0
        for item in validas:
            NCMEmpresa.objects.update_or_create(
                empresa=empresa,
                codigo=item["codigo"],
                defaults={
                    "descricao": item["descricao"],
                    "iva_medio": Decimal(item["iva_medio"]),
                    "reducao_iva": Decimal(item["reducao_iva"]),
                    "incide_seletivo": item["incide_seletivo"],
                    "sujeito_st": item["sujeito_st"],
                    "monofasico": item["monofasico"],
                    "ativo": item["ativo"],
                },
            )
            count += 1
        return count
