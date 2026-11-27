from django.urls import path
from . import views
app_name='monitoramento_diario'
urlpatterns=[
    path('pre-cadastro/',views.pre_cadastro,name='pre_cadastro'),
    path('pre-cadastros/alerta-validado/',views.disparar_alerta_professores_validados,name='disparar_alerta_professores_validados'),
    path('configuracao-email/',views.configuracao_email_monitoramento,name='configuracao_email'),
    path('configuracao-email/testar/',views.testar_configuracao_email,name='testar_configuracao_email'),
    path('historico-emails/',views.historico_emails_monitoramento,name='historico_emails'),
    path('historico-emails/<int:pk>/reenviar/',views.reenviar_email_monitoramento,name='reenviar_email_monitoramento'),
    path('',views.painel,name='painel'),
    path('meu-painel/',views.meu_painel,name='meu_painel'),
    path('professor/<int:pk>/',views.professor_detalhe,name='professor_detalhe'),
    path('professor/<int:pk>/corrigir-matricula/',views.corrigir_matricula_professor,name='corrigir_matricula_professor'),
    path('importar/',views.importar,name='importar'),
    path('importar-alertas-csv/',views.importar_alertas_campos_csv,name='importar_alertas_csv'),
    path('pre-cadastros/',views.pre_cadastros,name='pre_cadastros'),
    path('pre-cadastros/<int:pk>/analisar/',views.analisar_pre_cadastro,name='analisar_pre_cadastro'),
    path('inconsistencias/<int:registro_id>/acompanhar/',views.atualizar_inconsistencia,name='atualizar_inconsistencia'),
    path('conferencia-ano/',views.conferencia_ano,name='conferencia_ano'),
    path('conferencia-ano/<int:pk>/salvar/',views.salvar_conferencia_ano,name='salvar_conferencia_ano'),
    path('chat/',views.chat,name='chat'),
    path('chat/status/',views.chat_status,name='chat_status'),
    path('chat/presenca/',views.chat_heartbeat,name='chat_heartbeat'),
    path('chat/status-lista/',views.chat_status_lista,name='chat_status_lista'),
    path('chat/conversa/<int:user_id>/',views.chat_conversa,name='chat_conversa'),
    path('chat/enviar/<int:user_id>/',views.chat_enviar,name='chat_enviar'),
]
