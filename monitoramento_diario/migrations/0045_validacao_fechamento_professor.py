from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0044_ampliar_aulas_semanais_ate_40'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='ValidacaoFechamentoProfessor',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ano', models.PositiveIntegerField(db_index=True)),
                ('validado_em', models.DateTimeField(auto_now_add=True)),
                ('ativo', models.BooleanField(db_index=True, default=True)),
                ('total_diarios', models.PositiveIntegerField(default=0)),
                ('diarios_conferidos', models.PositiveIntegerField(default=0)),
                ('total_bimestres_conferidos', models.PositiveIntegerField(default=0)),
                ('aulas_lancadas', models.PositiveIntegerField(default=0)),
                ('aulas_conferidas', models.PositiveIntegerField(default=0)),
                ('resumo', models.JSONField(blank=True, default=dict)),
                ('observacao', models.TextField(blank=True)),
                ('professor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='validacoes_fechamento', to='monitoramento_diario.professormonitorado')),
                ('validado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='validacoes_fechamento_professor', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-ano', '-validado_em']},
        ),
        migrations.AddConstraint(
            model_name='validacaofechamentoprofessor',
            constraint=models.UniqueConstraint(fields=('professor', 'ano'), name='monitor_validacao_prof_ano_unica'),
        ),
    ]
