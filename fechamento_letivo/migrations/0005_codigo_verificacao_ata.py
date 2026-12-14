# Safe UUID population for existing and future final council records.
import uuid
from django.db import migrations, models


def preencher_codigos(apps, schema_editor):
    ConselhoFinal = apps.get_model('fechamento_letivo', 'ConselhoFinal')
    db_alias = schema_editor.connection.alias
    for registro in ConselhoFinal.objects.using(db_alias).filter(codigo_verificacao__isnull=True).iterator():
        ConselhoFinal.objects.using(db_alias).filter(pk=registro.pk).update(
            codigo_verificacao=uuid.uuid4()
        )


class Migration(migrations.Migration):
    dependencies = [('fechamento_letivo', '0004_upload_em_partes')]

    operations = [
        migrations.AddField(
            model_name='conselhofinal',
            name='codigo_verificacao',
            field=models.UUIDField(null=True, editable=False),
        ),
        migrations.RunPython(preencher_codigos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='conselhofinal',
            name='codigo_verificacao',
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
