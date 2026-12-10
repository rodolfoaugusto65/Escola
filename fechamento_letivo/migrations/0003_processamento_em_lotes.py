import uuid
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('fechamento_letivo', '0002_conselhofinal_ata_docentes')]
    operations = [
        migrations.AddField(model_name='lotefechamento', name='processo_id', field=models.UUIDField(blank=True, db_index=True, null=True)),
        migrations.AddField(model_name='lotefechamento', name='turmas_selecionadas', field=models.JSONField(blank=True, default=list)),
        migrations.AddField(model_name='lotefechamento', name='paginas_processadas', field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name='lotefechamento', name='etapa_processamento', field=models.CharField(blank=True, max_length=80)),
        migrations.AddField(model_name='lotefechamento', name='erro_processamento', field=models.TextField(blank=True)),
        migrations.AlterField(model_name='lotefechamento', name='status', field=models.CharField(choices=[('RECEBIDO','Recebido'),('PROCESSANDO','Processando'),('EM_CONFERENCIA','Em conferência'),('ERRO','Erro na leitura'),('IMPORTADO','Importado'),('CONCLUIDO','Concluído')], default='IMPORTADO', max_length=20)),
    ]
