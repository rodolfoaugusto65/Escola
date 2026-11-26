from django.db import migrations

VERSAO = '2026.11.26-r46'
TITULO = 'Correção da cadeia de migrações R44/R45'
TEXTO = ('GerEdu R46: corrigido conflito de migrações entre R44 e R45. A migração de união '
         'reconcilia os dois ramos de atualização sem alterar dados ou estrutura do banco. '
         'Faça backup antes de atualizar e reinicie o serviço após as migrações.')

def publicar(apps, schema_editor):
    Comunicado = apps.get_model('busca_ativa', 'ComunicadoSistema')
    Leituras = apps.get_model('busca_ativa', 'LeituraComunicado')
    obj, created = Comunicado.objects.get_or_create(
        versao=VERSAO, defaults={'titulo': TITULO, 'texto': TEXTO, 'ativo': True})
    if not created and (obj.titulo != TITULO or obj.texto != TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo = TITULO
        obj.texto = TEXTO
        obj.ativo = True
        obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa', 'ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0016_merge_r44_r45'),
        ('busca_ativa', '0022_comunicado_fila_ultimos_lancamentos_r25'),
    ]
    operations = [migrations.RunPython(publicar, retirar)]
