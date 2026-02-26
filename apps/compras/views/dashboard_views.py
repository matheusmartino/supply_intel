from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from ..selectors import DashboardSelector


@login_required
def dashboard_view(request):
    """
    Dashboard executivo: agrega indicadores financeiros da empresa logada.

    Todos os dados são isolados por empresa (multi-tenant).
    A view não faz nenhum cálculo — apenas chama o DashboardSelector
    e repassa o resultado ao template.

    Chaves de chart (*_chart) retornam {"labels": [...], "values": [...]}
    serializados via {{ ... |json_script:"id" }} no template.
    """
    empresa = getattr(request.user, "empresa", None)
    if not empresa:
        return render(request, "compras/sem_empresa.html", status=403)

    contexto = {
        # Indicadores de resumo (cards)
        "resumo": DashboardSelector.get_resumo_empresa(empresa),
        # Tabelas
        "ranking_fornecedores": DashboardSelector.get_ranking_fornecedores(empresa),
        "top_produtos": DashboardSelector.get_top_produtos_variacao(empresa),
        # Dados para Chart.js
        "chart_economia": DashboardSelector.get_economia_por_cotacao(empresa),
        "chart_fornecedores": DashboardSelector.get_ranking_fornecedores_chart(empresa),
        "chart_evolucao": DashboardSelector.get_evolucao_economia(empresa),
    }
    return render(request, "compras/dashboard.html", contexto)
