from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0049_validacao_excepcional_turma'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='ValidacaoExcepcionalBimestre',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('bimestre', models.PositiveSmallIntegerField(choices=[(1,'1º'),(2,'2º'),(3,'3º'),(4,'4º')])),
                ('ano', models.PositiveIntegerField(db_index=True)),
                ('percentual_validado', models.DecimalField(decimal_places=1, max_digits=5)),
                ('aulas_previstas', models.PositiveIntegerField(default=0)),
                ('aulas_lancadas', models.PositiveIntegerField(default=0)),
                ('validado_em', models.DateTimeField(auto_now=True)),
                ('observacao', models.TextField(blank=True)),
                ('ativo', models.BooleanField(db_index=True, default=True)),
                ('planejamento', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='validacoes_excepcionais', to='monitoramento_diario.planejamentoaulasprofessor')),
                ('validado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='validacoes_excepcionais_bimestres', to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name':'Aceite excepcional de bimestre','verbose_name_plural':'Aceites excepcionais de bimestres','ordering':['planejamento__turma','planejamento__componente','bimestre']},
        ),
        migrations.AddConstraint(model_name='validacaoexcepcionalbimestre', constraint=models.UniqueConstraint(fields=('planejamento','bimestre','ano'), name='validacao_excepc_bim_unq')),
    ]
