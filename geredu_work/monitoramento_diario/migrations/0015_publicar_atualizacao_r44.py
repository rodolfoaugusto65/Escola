from django.db import migrations

VERSAO='2026.11.26-r44'
TITULO='Chat mais rápido, presença automática e contatos prioritários'
TEXTO='GerEdu R44: otimizado o monitoramento de presença do chat com criação de registros em lote e consultas reduzidas; usuários ativos reativam automaticamente a presença Disponível quando estavam Offline; contatos disponíveis aparecem primeiro e conversas recentes/não lidas ganham prioridade; polling do chat e comunicado reduzido para diminuir carga; criado índice adicional para consultas de mensagens recebidas. Faça backup e execute as migrações.'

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
    dependencies=[('monitoramento_diario','0014_chat_recipient_date_index'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
