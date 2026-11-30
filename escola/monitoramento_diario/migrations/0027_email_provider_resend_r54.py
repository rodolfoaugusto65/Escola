from django.db import migrations, models

VERSAO='2026.11.26-r54'
TITULO='Correção do envio de e-mails no Railway Hobby — API HTTPS'
TEXTO=('GerEdu R54: o SMTP não é utilizado no Railway Hobby, pois a saída SMTP é bloqueada pelo plano. '
       'Adiciona provedor Resend API HTTPS configurável, chave API criptografada, diagnóstico de resposta HTTP e teste do provedor. '
       'O remetente deve pertencer a domínio verificado no serviço. SMTP continua disponível para ambientes/plano que permitam SMTP. Configure a chave API antes de testar envios.')

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete(); obj.titulo,obj.texto,obj.ativo=TITULO,TEXTO,True; obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0026_historico_email_conteudo_r53')]
    operations=[
        migrations.AddField(model_name='configemailmonitoramento',name='provedor',field=models.CharField(choices=[('SMTP','SMTP'),('RESEND_API','Resend API (HTTPS)')],default='SMTP',max_length=20)),
        migrations.AddField(model_name='configemailmonitoramento',name='chave_api_criptografada',field=models.TextField(blank=True)),
        migrations.RunPython(publicar,retirar),
    ]
