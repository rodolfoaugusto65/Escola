# Generated for R60.1.6 — relatório rastreável
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0034_monitoramento_csv_diario_completo'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='RegistroRelatorioMonitoramento',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(db_index=True, max_length=40, unique=True)),
                ('tipo', models.CharField(db_index=True, max_length=60)),
                ('gerado_em', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('total_registros', models.PositiveIntegerField(default=0)),
                ('filtros', models.JSONField(blank=True, default=dict)),
                ('gerado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='relatorios_monitoramento_gerados', to=settings.AUTH_USER_MODEL)),
                ('importacao_atribuicoes', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='relatorios_emitidos', to='monitoramento_diario.importacaomonitoramento')),
                ('importacao_alertas', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='relatorios_emitidos', to='monitoramento_diario.importacaoalertacsv')),
            ],
            options={'ordering': ['-gerado_em'], 'verbose_name': 'Relatório de monitoramento emitido', 'verbose_name_plural': 'Relatórios de monitoramento emitidos'},
        ),
    ]
