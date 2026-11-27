from django.db import migrations

VERSAO = '2026.11.26-r49'
TITULO = 'Monitoramento de matrícula validada e chat otimizado'
TEXTO = (
    'GerEdu R49: professores aprovados e com matrícula funcional validada permanecem visíveis no monitoramento mesmo quando não aparecem na importação atual. '
    'Nesses casos, o sistema informa que não há registros e que não existem alertas registrados, sem confundir ausência de dados com análise de lançamentos. '
    'Chat corrigido para carregar mensagens por contato, descartar respostas antigas ao trocar de conversa, atualizar mensagens incrementalmente e enviar com exibição imediata. '
    'O painel de monitoramento também reduz consultas repetidas por professor.'
)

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
        ('monitoramento_diario', '0019_publicar_atualizacao_r48'),
        ('busca_ativa', '0022_comunicado_fila_ultimos_lancamentos_r25'),
    ]
    operations = [migrations.RunPython(publicar, retirar)]
