from decimal import Decimal

from django import forms

from .models import Cotacao, Fornecedor, ItemCotacao, NCMEmpresa, ParametrizacaoIET, Produto

AJUDA_CSV = (
    "Colunas obrigatórias: codigo_erp, fornecedor_cnpj, preco_unitario, quantidade. "
    "Separador: vírgula. Encoding: UTF-8."
)


class CotacaoForm(forms.ModelForm):
    class Meta:
        model = Cotacao
        fields = ["descricao", "data_cotacao"]
        widgets = {
            "data_cotacao": forms.DateInput(attrs={"type": "date"}),
        }


class ItemCotacaoForm(forms.ModelForm):
    class Meta:
        model = ItemCotacao
        fields = ["produto", "fornecedor", "preco_unitario", "quantidade"]

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        if empresa is not None:
            # Garante que apenas registros da empresa aparecem no form
            self.fields["produto"].queryset = Produto.objects.filter(empresa=empresa)
            self.fields["fornecedor"].queryset = Fornecedor.objects.filter(empresa=empresa)
        else:
            self.fields["produto"].queryset = Produto.objects.none()
            self.fields["fornecedor"].queryset = Fornecedor.objects.none()


class UploadCotacaoForm(forms.Form):
    cotacao = forms.ModelChoiceField(
        queryset=Cotacao.objects.none(),
        label="Cotação de destino",
        empty_label="Selecione uma cotação",
    )
    arquivo = forms.FileField(
        label="Arquivo CSV",
        help_text=AJUDA_CSV,
    )

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        if empresa is not None:
            self.fields["cotacao"].queryset = (
                Cotacao.objects.filter(empresa=empresa).order_by("-created_at")
            )
        # Se empresa for None, cotacao permanece como none() — sem dados expostos


# ── Parametrização IET ────────────────────────────────────────────────────────

class ParametrizacaoIETForm(forms.ModelForm):
    class Meta:
        model = ParametrizacaoIET
        fields = [
            "peso_credito", "peso_custo", "peso_seletivo", "peso_regime",
            "fator_lucro_real", "fator_lucro_presumido", "fator_simples", "fator_mei",
        ]

    def clean(self):
        cleaned = super().clean()
        pesos = [
            cleaned.get("peso_credito"),
            cleaned.get("peso_custo"),
            cleaned.get("peso_seletivo"),
            cleaned.get("peso_regime"),
        ]
        if all(p is not None for p in pesos):
            total = sum(pesos)
            if total != Decimal("1.0"):
                raise forms.ValidationError(
                    f"A soma dos pesos deve ser exatamente 1.0 (atual: {total})."
                )
        return cleaned


# ── NCM da Empresa ─────────────────────────────────────────────────────────────

class NCMEmpresaForm(forms.ModelForm):
    class Meta:
        model = NCMEmpresa
        fields = [
            "codigo", "descricao",
            "iva_medio", "reducao_iva",
            "incide_seletivo", "sujeito_st", "monofasico",
            "ativo",
        ]


# ── Importação de NCM via Excel ────────────────────────────────────────────────

class UploadNCMForm(forms.Form):
    arquivo = forms.FileField(
        label="Planilha Excel (.xlsx)",
        help_text=(
            "Use o modelo disponível para download. "
            "Colunas: codigo_ncm, descricao, iva_medio, reducao_iva, "
            "incide_seletivo, sujeito_st, monofasico, ativo."
        ),
    )

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if not arquivo.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Somente arquivos .xlsx são aceitos.")
        return arquivo
