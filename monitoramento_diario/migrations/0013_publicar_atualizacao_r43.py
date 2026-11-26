from django.db import migrations

VERSAO='2026.11.26-r43'
TITULO='Correção do monitoramento individual do professor'
TEXTO='GerEdu R43: corrigida a sintaxe do template do monitoramento individual dos professores, que causava TemplateSyntaxError ao abrir a tela. Mantidas as funções de resumo, orientações, atribuições e acompanhamento. Faça backup antes de atualizar.'

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo=TITULO; obj.texto=TEXTO; obj.ativo=True; obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0012_publicar_atualizacao_r42'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
