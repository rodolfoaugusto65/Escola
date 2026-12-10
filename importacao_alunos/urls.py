from django.urls import path
from . import views
app_name = 'importacao_alunos'
urlpatterns = [
    path('', views.painel, name='painel'),
    path('analisar/', views.analisar, name='analisar'),
    path('lote/<int:lote_id>/', views.revisao, name='revisao'),
    path('lote/<int:lote_id>/confirmar/', views.confirmar, name='confirmar'),
]
