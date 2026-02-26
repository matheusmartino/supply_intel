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
    path("dashboard/", views.dashboard_view, name="dashboard"),
]
