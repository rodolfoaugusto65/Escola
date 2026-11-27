from django.db import migrations

VERSAO = '2026.11.26-r48'
TITULO = 'Monitoramento sem alertas e correção de conversas no chat'
TEXTO = (
    'GerEdu R48: professores com matrícula informada e sem inconsistências na importação atual recebem uma mensagem de parabéns e confirmação de monitoramento sem alertas. '
    'Pré-cadastros aprovados com matrícula ausente ou divergente da importação são destacados para conferência. '
    'Chat corrigido para impedir que mensagens de uma conversa anterior apareçam ao trocar de contato; respostas assíncronas antigas são ignoradas.'
)

def publicar(apps, schema_editor):
    Comunicado = apps.get_model('busca_ativa', 'ComunicadoSistema')
    Leituras = apps.get_model('busca_ativa', 'LeituraComunicado')
    obj, created = Comunicado.objects.get_or_create(
        versao=VERSAO,
        defaults={'titulo': TITULO, 'texto': TEXTO, 'ativo': True},
    )
    if not created and (obj.titulo != TITULO or obj.texto != TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo, obj.texto, obj.ativo = TITULO, TEXTO, True
        obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa', 'ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0018_publicar_atualizacao_r47'),
        ('busca_ativa', '0022_comunicado_fila_ultimos_lancamentos_r25'),
    ]
    operations = [migrations.RunPython(publicar, retirar)]
