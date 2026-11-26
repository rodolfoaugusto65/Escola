from django.db import migrations
VERSAO='2026.11.26-r52'
TITULO='Correção do disparo de alertas por e-mail'
TEXTO='GerEdu R52: corrigido o erro no disparo de alertas coletivos aos professores validados. A chamada ao serviço de e-mail agora utiliza o argumento evento esperado. A correção não altera dados nem estrutura do banco.'
def publicar(apps,schema_editor):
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
    dependencies=[('monitoramento_diario','0024_publicar_atualizacao_r51'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
