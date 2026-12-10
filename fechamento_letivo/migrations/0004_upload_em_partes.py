import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('fechamento_letivo', '0003_processamento_em_lotes'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='SessaoUploadFechamento', fields=[
            ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ('nome_arquivo', models.CharField(max_length=255)),
            ('tamanho_bytes', models.PositiveBigIntegerField(default=0)),
            ('total_partes', models.PositiveIntegerField(default=0)),
            ('partes_recebidas', models.JSONField(blank=True, default=list)),
            ('ano_letivo', models.PositiveIntegerField()),
            ('turmas_ids', models.JSONField(blank=True, default=list)),
            ('status', models.CharField(choices=[('RECEBENDO','Recebendo arquivo'),('CONCLUIDO','Arquivo montado'),('ERRO','Erro')], default='RECEBENDO', max_length=15)),
            ('criado_em', models.DateTimeField(auto_now_add=True)),
            ('criado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name='ParteUploadFechamento', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('indice', models.PositiveIntegerField()),
            ('arquivo', models.FileField(upload_to='fechamento_letivo/temporarios/%Y/%m/')),
            ('criado_em', models.DateTimeField(auto_now_add=True)),
            ('sessao', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='partes', to='fechamento_letivo.sessaouploadfechamento')),
        ]),
        migrations.AddConstraint(model_name='parteuploadfechamento', constraint=models.UniqueConstraint(fields=('sessao','indice'), name='uniq_parte_upload_fechamento')),
    ]
