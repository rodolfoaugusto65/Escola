from django.db import migrations

VERSAO = '2026.11.26-r47'
TITULO = 'Matrícula unificada e melhorias de desempenho'
TEXTO = ('GerEdu R47: matrícula funcional editável a qualquer momento, com unificação segura de registros; '
         'chat com envio otimista e atualização incremental; mascote limitado a aproximadamente 15 FPS e pausado quando a aba fica oculta. '
         'Preserve o histórico e faça backup antes de atualizar.')

def publicar(apps, schema_editor):
    Comunicado = apps.get_model('busca_ativa', 'ComunicadoSistema')
    Leituras = apps.get_model('busca_ativa', 'LeituraComunicado')
    obj, created = Comunicado.objects.get_or_create(versao=VERSAO, defaults={'titulo': TITULO, 'texto': TEXTO, 'ativo': True})
    if not created and (obj.titulo != TITULO or obj.texto != TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo, obj.texto, obj.ativo = TITULO, TEXTO, True
        obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa', 'ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0017_publicar_atualizacao_r46'),
        ('busca_ativa', '0022_comunicado_fila_ultimos_lancamentos_r25'),
    ]
    operations = [migrations.RunPython(publicar, retirar)]
