# Generated repair migration for the R59.4 monitoramento Diário CSV feature.
# This migration intentionally contains only monitoramento_diario schema changes.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0033_reparacao_importacao_csv_e_processamento'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='ImportacaoAlertasDiario',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('arquivo_nome', models.CharField(max_length=255)),
                ('importado_em', models.DateTimeField(auto_now_add=True)),
                ('total_linhas', models.PositiveIntegerField(default=0)),
                ('linhas_vinculadas', models.PositiveIntegerField(default=0)),
                ('linhas_sem_cadastro', models.PositiveIntegerField(default=0)),
                ('linhas_ambiguas', models.PositiveIntegerField(default=0)),
                ('alertas_novos', models.PositiveIntegerField(default=0)),
                ('alertas_atualizados', models.PositiveIntegerField(default=0)),
                ('observacao', models.TextField(blank=True)),
                ('importado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='importacoes_alertas_diario', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-importado_em'], 'verbose_name': 'Importação de alertas do diário', 'verbose_name_plural': 'Importações de alertas do diário'},
        ),
        migrations.CreateModel(
            name='ProfessorDiarioNaoVinculado',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('professor_nome', models.CharField(db_index=True, max_length=220)),
                ('escola', models.CharField(blank=True, max_length=255)),
                ('etapa', models.CharField(blank=True, max_length=255)),
                ('turno', models.CharField(blank=True, db_index=True, max_length=80)),
                ('turma', models.CharField(blank=True, db_index=True, max_length=100)),
                ('componente', models.CharField(blank=True, max_length=180)),
                ('ultimo_lancamento', models.CharField(blank=True, max_length=80)),
                ('dias_sem_lancamento', models.IntegerField(blank=True, null=True)),
                ('pe_de_meia', models.CharField(blank=True, max_length=30)),
                ('motivo', models.CharField(choices=[('SEM_CADASTRO','Professor sem cadastro no monitoramento'),('NOME_AMBIGUO','Nome duplicado/ambíguo no monitoramento')], default='SEM_CADASTRO', max_length=20)),
                ('assinatura', models.CharField(db_index=True, max_length=64)),
                ('importacao', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='nao_vinculados', to='monitoramento_diario.importacaoalertasdiario')),
            ],
            options={'ordering': ['professor_nome','turno','turma','componente']},
        ),
        migrations.CreateModel(
            name='ProfessorDiarioCSVRegistro',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('escola', models.CharField(blank=True, max_length=255)),
                ('etapa', models.CharField(blank=True, max_length=255)),
                ('turno', models.CharField(blank=True, db_index=True, max_length=80)),
                ('turma', models.CharField(blank=True, db_index=True, max_length=100)),
                ('componente', models.CharField(blank=True, max_length=180)),
                ('ultimo_lancamento', models.CharField(blank=True, max_length=80)),
                ('dias_sem_lancamento', models.IntegerField(blank=True, null=True)),
                ('pe_de_meia', models.CharField(blank=True, max_length=30)),
                ('alertas_gerados', models.PositiveIntegerField(default=0)),
                ('assinatura', models.CharField(db_index=True, max_length=64)),
                ('importacao', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='registros_vinculados', to='monitoramento_diario.importacaoalertasdiario')),
                ('professor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='registros_csv_diario', to='monitoramento_diario.professormonitorado')),
            ],
            options={'ordering': ['professor__nome','turno','turma','componente']},
        ),
        migrations.AddConstraint(model_name='professordiariocsvregistro', constraint=models.UniqueConstraint(fields=('importacao','assinatura'), name='monitor_csv_vinc_assinatura_unica')),
        migrations.AddConstraint(model_name='professordiarionaovinculado', constraint=models.UniqueConstraint(fields=('importacao','assinatura'), name='monitor_csv_naovinc_assinatura_unica')),
        migrations.AddField(model_name='alertacampodiario', name='escola', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='alertacampodiario', name='etapa', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='alertacampodiario', name='turno', field=models.CharField(blank=True, db_index=True, max_length=80)),
        migrations.AddField(model_name='alertacampodiario', name='turma', field=models.CharField(blank=True, db_index=True, max_length=100)),
        migrations.AddField(model_name='alertacampodiario', name='componente', field=models.CharField(blank=True, max_length=180)),
        migrations.AddField(model_name='alertacampodiario', name='ultimo_lancamento', field=models.CharField(blank=True, max_length=80)),
        migrations.AddField(model_name='alertacampodiario', name='dias_sem_lancamento', field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name='alertacampodiario', name='pe_de_meia', field=models.CharField(blank=True, max_length=30)),
    ]
