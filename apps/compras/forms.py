from django import forms

from .models import Cotacao, Fornecedor, ItemCotacao, Produto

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
