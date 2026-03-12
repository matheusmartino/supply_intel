import io

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render

from ..forms import (
    CotacaoForm,
    ItemCotacaoForm,
    NCMEmpresaForm,
    ParametrizacaoIETForm,
    UploadCotacaoForm,
    UploadNCMForm,
)
from ..models import Fornecedor, NCMEmpresa, ParametrizacaoIET
from ..repositories import CotacaoRepository
from ..selectors import CotacaoSelector
from ..services import CotacaoService, NCMImportService, PlanilhaImportService
from .dashboard_views import dashboard_view  # noqa: F401  (re-exportado para urls.py)

_SESSION_NCM_PREVIEW = "ncm_import_preview"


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
def fornecedor_detalhe(request, pk):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)
    fornecedor = Fornecedor.objects.filter(pk=pk, empresa=empresa).first()
    if fornecedor is None:
        return render(request, "compras/sem_empresa.html", status=404)
    return render(request, "compras/fornecedor_detalhe.html", {"fornecedor": fornecedor})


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


# ---------------------------------------------------------------------------
# Parametrização IET
# ---------------------------------------------------------------------------

@login_required
def parametrizacao_iet(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    param = ParametrizacaoIET.para_empresa(empresa)

    if request.method == "POST":
        form = ParametrizacaoIETForm(request.POST, instance=param)
        if form.is_valid():
            form.save()
            messages.success(request, "Parametrização do IET salva com sucesso.")
            return redirect("compras:parametrizacao_iet")
    else:
        form = ParametrizacaoIETForm(instance=param)

    return render(request, "compras/parametrizacao_iet.html", {
        "form": form,
        "param": param,
    })


# ---------------------------------------------------------------------------
# NCM da Empresa
# ---------------------------------------------------------------------------

@login_required
def ncm_lista(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    ncms = NCMEmpresa.objects.filter(empresa=empresa)
    return render(request, "compras/ncm_lista.html", {"ncms": ncms})


@login_required
def ncm_form(request, pk=None):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    instancia = None
    if pk is not None:
        instancia = NCMEmpresa.objects.filter(pk=pk, empresa=empresa).first()
        if instancia is None:
            return render(request, "compras/sem_empresa.html", status=404)

    if request.method == "POST":
        form = NCMEmpresaForm(request.POST, instance=instancia)
        if form.is_valid():
            ncm = form.save(commit=False)
            ncm.empresa = empresa
            ncm.save()
            messages.success(request, "NCM salvo com sucesso.")
            return redirect("compras:ncm_lista")
    else:
        form = NCMEmpresaForm(instance=instancia)

    return render(request, "compras/ncm_form.html", {
        "form": form,
        "instancia": instancia,
    })


@login_required
def ncm_inativar(request, pk):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    if request.method == "POST":
        NCMEmpresa.objects.filter(pk=pk, empresa=empresa).update(ativo=False)
        messages.success(request, "NCM inativado.")

    return redirect("compras:ncm_lista")


# ---------------------------------------------------------------------------
# Importação de NCM via Excel
# ---------------------------------------------------------------------------

@login_required
def ncm_modelo_download(request):
    """Retorna o modelo .xlsx para download."""
    conteudo = NCMImportService.gerar_modelo()
    response = HttpResponse(
        conteudo,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="modelo_ncm.xlsx"'
    return response


@login_required
def ncm_importar(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    if request.method == "POST":
        form = UploadNCMForm(request.POST, request.FILES)
        if form.is_valid():
            resultado = NCMImportService.processar_planilha(form.cleaned_data["arquivo"])
            request.session[_SESSION_NCM_PREVIEW] = resultado
            return redirect("compras:ncm_importar_preview")
    else:
        form = UploadNCMForm()

    return render(request, "compras/ncm_importar.html", {"form": form})


@login_required
def ncm_importar_preview(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    resultado = request.session.get(_SESSION_NCM_PREVIEW)
    if not resultado:
        return redirect("compras:ncm_importar")

    return render(request, "compras/ncm_importar_preview.html", {"resultado": resultado})


@login_required
def ncm_importar_confirmar(request):
    empresa = _empresa(request)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    if request.method != "POST":
        return redirect("compras:ncm_lista")

    resultado = request.session.pop(_SESSION_NCM_PREVIEW, None)
    if resultado and resultado.get("validas"):
        count = NCMImportService.persistir(empresa, resultado["validas"])
        messages.success(request, f"{count} NCM(s) importado(s) com sucesso.")
    else:
        messages.warning(request, "Nenhum dado válido encontrado para importar.")

    return redirect("compras:ncm_lista")
