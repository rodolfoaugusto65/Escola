from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('fechamento_letivo', '0001_initial')]
    operations = [
        migrations.AddField(model_name='conselhofinal', name='coordenador_nome', field=models.CharField(blank=True, max_length=180)),
        migrations.AddField(model_name='conselhofinal', name='disciplinas_selecionadas', field=models.JSONField(blank=True, default=list)),
    ]
