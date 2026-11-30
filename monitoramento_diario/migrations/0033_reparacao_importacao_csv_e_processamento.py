from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0032_publicar_atualizacao_r59'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.AddField(
            model_name='alertacampodiario', name='importacao_csv',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='alertas_campos', to='monitoramento_diario.importacaoalertacsv'),
        ),
        migrations.AddField(model_name='importacaoalertacsv', name='status', field=models.CharField(choices=[('PENDENTE','Aguardando processamento'),('PROCESSANDO','Processando'),('CONCLUIDA','Concluída'),('ERRO','Erro')], db_index=True, default='CONCLUIDA', max_length=20)),
        migrations.AddField(model_name='importacaoalertacsv', name='csv_bruto', field=models.TextField(blank=True)),
        migrations.AddField(model_name='importacaoalertacsv', name='cursor_processamento', field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name='importacaoalertacsv', name='processado_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='importacaoalertacsv', name='erro_processamento', field=models.TextField(blank=True)),
    ]
