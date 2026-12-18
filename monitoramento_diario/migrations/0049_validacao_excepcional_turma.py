from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0048_edicao_exclusao_e_conferencia_diario'),
        ('turmas', '0002_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='ValidacaoExcepcionalTurma',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ano', models.PositiveIntegerField(db_index=True)),
                ('percentual_validado', models.DecimalField(decimal_places=1, max_digits=5)),
                ('aulas_previstas', models.PositiveIntegerField(default=0)),
                ('aulas_lancadas', models.PositiveIntegerField(default=0)),
                ('validado_em', models.DateTimeField(auto_now=True)),
                ('observacao', models.TextField(blank=True)),
                ('ativo', models.BooleanField(db_index=True, default=True)),
                ('turma', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='validacoes_excepcionais_fechamento', to='turmas.turma')),
                ('validado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='validacoes_excepcionais_turmas', to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name':'Validação excepcional de turma','verbose_name_plural':'Validações excepcionais de turmas','ordering':['turma__nome']},
        ),
        migrations.AddConstraint(model_name='validacaoexcepcionalturma', constraint=models.UniqueConstraint(fields=('turma','ano'), name='validacao_excepc_turma_ano_unq')),
    ]
