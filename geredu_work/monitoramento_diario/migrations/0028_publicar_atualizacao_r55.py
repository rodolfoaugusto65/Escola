from django.db import migrations

VERSAO='2026.11.26-r55'
TITULO='Correção do bloqueio 403/1010 no envio Resend API'
TEXTO=(
    'GerEdu R55: ajusta o cliente Resend API HTTPS para enviar User-Agent identificável do GerEdu, '
    'Accept application/json e timeout atualizado. Melhora o diagnóstico de bloqueios HTTP 403/1010. '
    'Não repete automaticamente requisições de envio para evitar e-mails duplicados em situações de resultado ambíguo. '
    'Após atualizar, faça um teste e consulte o histórico de e-mails. A chave API exposta em captura de tela deve ser revogada e substituída.'
)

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
    dependencies=[('monitoramento_diario','0027_email_provider_resend_r54'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
