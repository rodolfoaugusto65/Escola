from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('monitoramento_diario', '0042_atuacao_por_disciplina_turma')]
    operations = [
        migrations.AlterField(
            model_name='atribuicaodisciplinaturma',
            name='professor',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='atribuicoes_componentes', to='monitoramento_diario.professormonitorado'),
        ),
    ]
