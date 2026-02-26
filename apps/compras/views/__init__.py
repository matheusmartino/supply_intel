import io

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from ..forms import CotacaoForm, ItemCotacaoForm, UploadCotacaoForm
from ..repositories import CotacaoRepository
from ..selectors import CotacaoSelector
from ..services import CotacaoService, PlanilhaImportService
from .dashboard_views import dashboard_view  # noqa: F401  (re-exportado para urls.py)


def _empresa(request):
    """Retorna a empresa do usuário logado, ou None se não vinculado."""
    return getattr(request.user, "empresa", None)


# ---------------------------------------------------------------------------
# Cotações
# ---------------------------------------------------------------------------

@login_required
def cotacao_lista(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    cotacoes = CotacaoRepository.listar_cotacoes(empresa)
    return render(request, "compras/cotacao_lista.html", {"cotacoes": cotacoes})


@login_required
def cotacao_nova(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    if request.method == "POST":
        form = CotacaoForm(request.POST)
        if form.is_valid():
            cotacao = CotacaoRepository.criar_cotacao(
                empresa=empresa,
                descricao=form.cleaned_data["descricao"],
                data=form.cleaned_data["data_cotacao"],
            )
            messages.success(request, "Cotação criada.")
            return redirect("compras:cotacao_detalhe", pk=cotacao.pk)
    else:
        form = CotacaoForm()

    return render(request, "compras/cotacao_form.html", {"form": form})


@login_required
def cotacao_detalhe(request, pk):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    cotacao = CotacaoRepository.get_cotacao(pk=pk, empresa=empresa)
    if cotacao is None:
        return render(request, "compras/sem_empresa.html", status=404)

    # consolidacao → card executivo + ranking (Blocos 1 e 2)
    # tributario   → inteligência tributária  (Blocos 4 e 5)
    # resumo       → accordion de produtos   (Bloco 3)
    consolidacao = CotacaoSelector.get_consolidacao_geral(cotacao=cotacao, empresa=empresa)
    tributario = CotacaoSelector.get_inteligencia_tributaria(cotacao=cotacao, empresa=empresa)
    resumo = CotacaoSelector.get_resumo_cotacao(cotacao=cotacao, empresa=empresa)

    return render(request, "compras/cotacao_detalhe.html", {
        "cotacao": cotacao,
        "consolidacao": consolidacao,
        "tributario": tributario,
        "resumo": resumo,
    })


@login_required
def cotacao_processar(request, pk):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    cotacao = CotacaoRepository.get_cotacao(pk=pk, empresa=empresa)
    if cotacao is None:
        return render(request, "compras/sem_empresa.html", status=404)

    if request.method == "POST":
        CotacaoService.processar_cotacao(cotacao)
        messages.success(request, "Cotação processada com sucesso.")

    return redirect("compras:cotacao_detalhe", pk=cotacao.pk)


# ---------------------------------------------------------------------------
# Itens
# ---------------------------------------------------------------------------

@login_required
def item_novo(request, cotacao_pk):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    cotacao = CotacaoRepository.get_cotacao(pk=cotacao_pk, empresa=empresa)
    if cotacao is None:
        return render(request, "compras/sem_empresa.html", status=404)

    if request.method == "POST":
        form = ItemCotacaoForm(request.POST, empresa=empresa)
        if form.is_valid():
            cd = form.cleaned_data
            # Dupla checagem: produto e fornecedor devem pertencer à empresa
            if cd["produto"].empresa_id != empresa.pk or cd["fornecedor"].empresa_id != empresa.pk:
                messages.error(request, "Produto ou fornecedor não pertencem à sua empresa.")
                return redirect("compras:item_novo", cotacao_pk=cotacao.pk)

            CotacaoRepository.adicionar_item(
                cotacao=cotacao,
                produto=cd["produto"],
                fornecedor=cd["fornecedor"],
                preco_unitario=cd["preco_unitario"],
                quantidade=cd["quantidade"],
            )
            messages.success(request, "Item adicionado.")
            return redirect("compras:cotacao_detalhe", pk=cotacao.pk)
    else:
        form = ItemCotacaoForm(empresa=empresa)

    return render(request, "compras/item_cotacao_form.html", {
        "form": form,
        "cotacao": cotacao,
    })


# ---------------------------------------------------------------------------
# Upload em lote
# ---------------------------------------------------------------------------

@login_required
def upload_cotacao(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    resultado = None

    if request.method == "POST":
        form = UploadCotacaoForm(request.POST, request.FILES, empresa=empresa)
        if form.is_valid():
            cotacao = form.cleaned_data["cotacao"]
            arquivo = form.cleaned_data["arquivo"]

            # Decodifica com utf-8-sig para suportar BOM gerado pelo Excel
            conteudo = arquivo.read().decode("utf-8-sig")
            arquivo_io = io.StringIO(conteudo)

            resultado = PlanilhaImportService.importar_planilha(
                cotacao=cotacao,
                arquivo_csv=arquivo_io,
                empresa=empresa,
            )
    else:
        form = UploadCotacaoForm(empresa=empresa)

    return render(request, "compras/upload_cotacao.html", {
        "form": form,
        "resultado": resultado,
    })
