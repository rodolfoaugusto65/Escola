from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0041_disciplinas_por_etapa'),
        ('turmas', '0002_initial'),
    ]
    operations = [
        migrations.AddField(
            model_name='precadastroprofessor',
            name='atuacao_solicitada',
            field=models.JSONField(blank=True, default=list, help_text='Relação individual entre cada disciplina e as turmas em que o professor atua.'),
        ),
        migrations.CreateModel(
            name='AtuacaoDisciplinaTurma',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ativa', models.BooleanField(default=True)),
                ('origem', models.CharField(default='PROFESSOR', max_length=20)),
                ('atualizada_em', models.DateTimeField(auto_now=True)),
                ('disciplina', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='atuacoes_docentes', to='monitoramento_diario.disciplinacatalogo')),
                ('professor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='atuacoes_disciplina_turma', to='monitoramento_diario.professormonitorado')),
                ('turma', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='atuacoes_docentes', to='turmas.turma')),
            ],
            options={'ordering': ['disciplina__nome', 'turma__ano_letivo', 'turma__ano_escolar', 'turma__nome'], 'verbose_name': 'Atuação docente por disciplina e turma', 'verbose_name_plural': 'Atuações docentes por disciplina e turma'},
        ),
        migrations.AddConstraint(
            model_name='atuacaodisciplinaturma',
            constraint=models.UniqueConstraint(fields=('professor', 'disciplina', 'turma'), name='atuacao_prof_disc_turma_unq'),
        ),
    ]
