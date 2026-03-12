from django.urls import path

from . import views

app_name = "compras"

urlpatterns = [
    path("cotacoes/", views.cotacao_lista, name="cotacao_lista"),
    path("cotacoes/nova/", views.cotacao_nova, name="cotacao_nova"),
    path("cotacoes/<int:pk>/", views.cotacao_detalhe, name="cotacao_detalhe"),
    path("cotacoes/<int:pk>/processar/", views.cotacao_processar, name="cotacao_processar"),
    path("cotacoes/<int:cotacao_pk>/item/novo/", views.item_novo, name="item_novo"),
    path("cotacoes/upload/", views.upload_cotacao, name="upload_cotacao"),
    path("fornecedores/<int:pk>/", views.fornecedor_detalhe, name="fornecedor_detalhe"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    # ── Inteligência Tributária ──────────────────────────────────────────────
    path("parametrizacao/iet/", views.parametrizacao_iet, name="parametrizacao_iet"),
    path("ncm/", views.ncm_lista, name="ncm_lista"),
    path("ncm/novo/", views.ncm_form, name="ncm_novo"),
    path("ncm/importar/", views.ncm_importar, name="ncm_importar"),
    path("ncm/importar/preview/", views.ncm_importar_preview, name="ncm_importar_preview"),
    path("ncm/importar/confirmar/", views.ncm_importar_confirmar, name="ncm_importar_confirmar"),
    path("ncm/modelo/download/", views.ncm_modelo_download, name="ncm_modelo_download"),
    path("ncm/<int:pk>/editar/", views.ncm_form, name="ncm_editar"),
    path("ncm/<int:pk>/inativar/", views.ncm_inativar, name="ncm_inativar"),
]
