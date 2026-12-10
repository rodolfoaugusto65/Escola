from django.urls import path
from . import views

app_name = 'fechamento_letivo'
urlpatterns = [
    path('', views.painel, name='painel'),
    path('importar/', views.importar, name='importar'),
    path('turma/<int:turma_id>/', views.detalhe_turma, name='turma'),
    path('ficha/<int:ficha_id>/', views.detalhe_ficha, name='ficha'),
    path('ficha/<int:ficha_id>/corrigir/', views.corrigir_ficha, name='corrigir_ficha'),
    path('correcoes/', views.relatorio_correcao, name='correcoes'),
    path('correcoes/exportar.csv', views.relatorio_correcao_csv, name='correcoes_csv'),
    path('turma/<int:turma_id>/conselho-final/', views.conselho_final, name='conselho_final'),
    path('turma/<int:turma_id>/conselho-final/finalizar/', views.finalizar_conselho, name='finalizar_conselho'),
    path('ata/<int:conselho_id>/', views.ata, name='ata'),
    path('ata/<int:conselho_id>/pdf/', views.ata_pdf, name='ata_pdf'),
]
