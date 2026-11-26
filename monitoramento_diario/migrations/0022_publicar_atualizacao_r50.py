from django.db import migrations

VERSAO='2026.11.26-r50'
TITULO='Confirmação e auditoria de e-mails de ativação'
TEXTO=('GerEdu R50: o fluxo de aprovação do pré-cadastro envia confirmação de ativação ao e-mail cadastrado. '
       'Tentativas de envio agora são registradas com destinatário, evento, resultado e erro técnico, quando houver, para auditoria administrativa. '
       'A coordenação pode reenviar o e-mail de ativação de cadastros aprovados. SMTP requer EMAIL_HOST_USER e EMAIL_HOST_PASSWORD configurados no ambiente. '
       'O sistema não presume que o e-mail foi entregue: apresenta confirmação apenas quando o backend de e-mail retorna sucesso. Faça backup antes de atualizar.')

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo,obj.texto,obj.ativo=TITULO,TEXTO,True
        obj.save()

def retirar(apps,schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0021_email_notificacao_monitoramento'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
