from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0030_publicar_atualizacao_r57'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='ImportacaoAlertaCSV',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('arquivo_nome', models.CharField(max_length=255)),
                ('importado_em', models.DateTimeField(auto_now_add=True)),
                ('total_linhas', models.PositiveIntegerField(default=0)),
                ('total_vinculados', models.PositiveIntegerField(default=0)),
                ('total_nao_vinculados', models.PositiveIntegerField(default=0)),
                ('total_ambiguos', models.PositiveIntegerField(default=0)),
                ('total_alertas_novos', models.PositiveIntegerField(default=0)),
                ('importado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='monitoramento_csv_importacoes', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-importado_em'], 'verbose_name': 'Importação de monitoramento do CSV', 'verbose_name_plural': 'Importações de monitoramento do CSV'},
        ),
        migrations.CreateModel(
            name='LinhaMonitoramentoCSV',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('linha_origem', models.PositiveIntegerField(default=0)),
                ('escola', models.CharField(blank=True, max_length=255)),
                ('etapa', models.CharField(blank=True, max_length=255)),
                ('turno', models.CharField(blank=True, db_index=True, max_length=80)),
                ('turma', models.CharField(blank=True, db_index=True, max_length=80)),
                ('componente', models.CharField(blank=True, max_length=180)),
                ('professor_nome', models.CharField(db_index=True, max_length=220)),
                ('data_ultimo_lancamento', models.CharField(blank=True, max_length=80)),
                ('dias_sem_lancamento', models.IntegerField(blank=True, null=True)),
                ('pe_de_meia', models.CharField(blank=True, max_length=30)),
                ('status_vinculo', models.CharField(choices=[('VINCULADO', 'Professor vinculado'), ('NAO_VINCULADO', 'Sem cadastro/vínculo'), ('AMBIGUO', 'Nome duplicado/ambíguo')], db_index=True, max_length=20)),
                ('status_notificacao', models.CharField(choices=[('CRIADA', 'Notificação interna criada'), ('ATUALIZADA', 'Notificação interna já existente/atualizada'), ('SEM_VINCULO', 'Não enviada: professor sem vínculo'), ('AMBIGUO', 'Não enviada: correspondência ambígua'), ('SEM_ALERTA', 'Sem alerta gerado')], db_index=True, default='SEM_ALERTA', max_length=20)),
                ('alertas_gerados', models.PositiveIntegerField(default=0)),
                ('nivel_alerta', models.CharField(blank=True, db_index=True, max_length=12)),
                ('detalhe_vinculo', models.CharField(blank=True, max_length=255)),
                ('analisado_em', models.DateTimeField(auto_now_add=True)),
                ('importacao', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='linhas', to='monitoramento_diario.importacaoalertacsv')),
                ('professor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='linhas_monitoramento_csv', to='monitoramento_diario.professormonitorado')),
            ],
            options={'ordering': ['-importacao__importado_em', 'professor_nome', 'turma'], 'verbose_name': 'Linha monitorada do CSV', 'verbose_name_plural': 'Linhas monitoradas do CSV'},
        ),
        migrations.AddIndex(model_name='linhamonitoramentocsv', index=models.Index(fields=['importacao', 'turno', 'turma'], name='monitor_csv_import_turn_turma_idx')),
        migrations.AddIndex(model_name='linhamonitoramentocsv', index=models.Index(fields=['importacao', 'status_vinculo'], name='monitor_csv_import_vinc_idx')),
    ]
