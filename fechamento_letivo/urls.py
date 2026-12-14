from django.urls import path
from . import views

app_name = 'fechamento_letivo'
urlpatterns = [
    path('', views.painel, name='painel'),
    path('importar/', views.importar, name='importar'),
    path('upload/iniciar/', views.iniciar_upload, name='iniciar_upload'),
    path('upload/<uuid:sessao_id>/parte/', views.enviar_parte, name='enviar_parte'),
    path('upload/<uuid:sessao_id>/finalizar/', views.finalizar_upload, name='finalizar_upload'),
    path('lote/<int:lote_id>/processar/', views.processar_lote, name='processar_lote'),
    path('turma/<int:turma_id>/', views.detalhe_turma, name='turma'),
    path('lote/<int:lote_id>/excluir/', views.excluir_lote, name='excluir_lote'),
    path('lote/<int:lote_id>/verificar-novamente/', views.verificar_lote, name='verificar_lote'),
    path('ficha/<int:ficha_id>/historico/', views.historico_ficha, name='historico_ficha'),
    path('turma/<int:turma_id>/imprimir/', views.imprimir_turma, name='imprimir_turma'),
    path('ficha/<int:ficha_id>/', views.detalhe_ficha, name='ficha'),
    path('ficha/<int:ficha_id>/corrigir/', views.corrigir_ficha, name='corrigir_ficha'),
    path('correcoes/', views.relatorio_correcao, name='correcoes'),
    path('correcoes/exportar.csv', views.relatorio_correcao_csv, name='correcoes_csv'),
    path('turma/<int:turma_id>/conselho-final/', views.conselho_final, name='conselho_final'),
    path('turma/<int:turma_id>/conselho-final/finalizar/', views.finalizar_conselho, name='finalizar_conselho'),
    path('ata/validar/<uuid:codigo>/', views.validar_ata, name='validar_ata'),
    path('ata/<int:conselho_id>/', views.ata, name='ata'),
    path('ata/<int:conselho_id>/pdf/', views.ata_pdf, name='ata_pdf'),
]
