from django.db import migrations

VERSAO = '2026.11.30-R60.1'
TITULO = 'GerEdu R60.1 — Correções finais e estabilização'
TEXTO = (
    'GerEdu R60.1: consolidação e correções finais.\n\n'
    '• E-mail de usuário é opcional; e-mails vazios são normalizados para NULL, mantendo unicidade dos endereços preenchidos.\n'
    '• Criação de usuário permite sobrenome omitido.\n'
    '• Migration de usuários normaliza e-mails existentes e atualiza o campo.\n'
    '• Testes corrigidos para estado de importação, staticfiles, SMTP e Resend.\n'
    '• Mantidas as correções R60 do Monitoramento CSV, processamento em lotes de 50 linhas e logging.\n\n'
    'Esta atualização requer backup e aplicação das migrations. A validação completa deve ser realizada no ambiente de homologação.'
)


def publicar(apps, schema_editor):
    Comunicado = apps.get_model('busca_ativa', 'ComunicadoSistema')
    Leitura = apps.get_model('busca_ativa', 'LeituraComunicado')
    comunicado, criado = Comunicado.objects.get_or_create(
        versao=VERSAO,
        defaults={'titulo': TITULO, 'texto': TEXTO, 'ativo': True},
    )
    if not criado and (
        comunicado.titulo != TITULO
        or comunicado.texto != TEXTO
        or not comunicado.ativo
    ):
        Leitura.objects.filter(comunicado_id=comunicado.pk).delete()
        comunicado.titulo = TITULO
        comunicado.texto = TEXTO
        comunicado.ativo = True
        comunicado.save(update_fields=['titulo', 'texto', 'ativo'])


def retirar(apps, schema_editor):
    apps.get_model('busca_ativa', 'ComunicadoSistema').objects.filter(versao=VERSAO).delete()


class Migration(migrations.Migration):
    dependencies = [('busca_ativa', '0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations = [migrations.RunPython(publicar, retirar)]
