from django.db import migrations
VERSAO='2026.11.26-r42'
TITULO='Turmas com série, notificações do chat e monitoramento refinado'
TEXTO='GerEdu R42: monitoramento passa a exibir série + turma (ex.: 7ºA), utilizando a etapa educacenso disponível na importação; painel individual com navegação rápida por resumo, orientações e atribuições, melhorias de hierarquia visual e cartões; chat com notificações de mensagens recebidas via notificações do navegador quando autorizadas e confirmação visual estilo WhatsApp (duas marcas cinzas para entregue, azuis para lida); e-mails de evento para professores no pré-cadastro recebido, encaminhamento para análise, rejeição, aprovação/ativação, suspensão e correção de matrícula. O envio de e-mail depende da configuração SMTP; notificações de navegador dependem da permissão concedida pelo usuário. Faça backup e execute as migrações.'
def publicar(apps,schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema'); Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete(); obj.titulo=TITULO; obj.texto=TEXTO; obj.ativo=True; obj.save()
def retirar(apps,schema_editor): apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()
class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0011_publicar_atualizacao_r41'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
