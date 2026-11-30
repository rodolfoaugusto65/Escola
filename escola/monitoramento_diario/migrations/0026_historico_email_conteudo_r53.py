from django.db import migrations, models

VERSAO='2026.11.26-r53'
TITULO='Histórico, diagnóstico e reenvio de e-mails'
TEXTO='GerEdu R53: adiciona histórico acessível de e-mails, registro do conteúdo para reenvio, diagnóstico técnico de falhas SMTP, teste de envio para o remetente e reenvio controlado de tentativas falhas. A senha SMTP continua criptografada e nunca é exibida no histórico.'

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo,obj.texto,obj.ativo=TITULO,TEXTO,True
        obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0025_publicar_atualizacao_r52'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.AddField(model_name='emailnotificacaomonitoramento',name='mensagem',field=models.TextField(blank=True)), migrations.RunPython(publicar,retirar)]
