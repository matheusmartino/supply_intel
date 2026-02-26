from django.contrib import admin

from .models import Cotacao, Fornecedor, ItemCotacao, NCMBase, Produto


@admin.register(Fornecedor)
class FornecedorAdmin(admin.ModelAdmin):
    list_display = ("razao_social", "cnpj", "empresa", "estado_origem", "regime_tributario", "created_at")
    list_filter = ("empresa", "regime_tributario", "estado_origem")
    search_fields = ("razao_social", "cnpj")


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ("codigo_erp", "descricao", "empresa", "ncm", "unidade_medida", "created_at")
    list_filter = ("empresa",)
    search_fields = ("codigo_erp", "descricao")


@admin.register(NCMBase)
class NCMBaseAdmin(admin.ModelAdmin):
    list_display = ("ncm", "descricao", "iva_medio", "percentual_credito_medio", "reducao_percentual")
    search_fields = ("ncm", "descricao")


class ItemCotacaoInline(admin.TabularInline):
    model = ItemCotacao
    extra = 0
    readonly_fields = (
        "iva_aplicado",
        "credito_estimado",
        "imposto_nao_recuperavel",
        "desembolso_unitario",
        "desembolso_total",
        "score",
    )
    fields = (
        "produto",
        "fornecedor",
        "preco_unitario",
        "quantidade",
        "iva_aplicado",
        "credito_estimado",
        "imposto_nao_recuperavel",
        "desembolso_unitario",
        "desembolso_total",
        "score",
    )


@admin.register(Cotacao)
class CotacaoAdmin(admin.ModelAdmin):
    list_display = ("descricao", "empresa", "data_cotacao", "created_at")
    list_filter = ("empresa",)
    search_fields = ("descricao",)
    inlines = [ItemCotacaoInline]


@admin.register(ItemCotacao)
class ItemCotacaoAdmin(admin.ModelAdmin):
    list_display = (
        "cotacao", "produto", "fornecedor",
        "preco_unitario", "quantidade",
        "desembolso_total", "score",
    )
    list_filter = ("cotacao__empresa",)
    readonly_fields = (
        "iva_aplicado",
        "credito_estimado",
        "imposto_nao_recuperavel",
        "desembolso_unitario",
        "desembolso_total",
        "score",
    )
