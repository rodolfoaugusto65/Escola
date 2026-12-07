# Permite registrar a carga semanal real da disciplina, sem o limite incorreto de 6 aulas.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0043_professor_opcional_atribuicao'),
    ]

    operations = [
        migrations.AlterField(
            model_name='planejamentoaulasprofessor',
            name='aulas_semanais',
            field=models.PositiveSmallIntegerField(
                choices=[(i, f'{i} aula(s) por semana') for i in range(1, 41)]
            ),
        ),
        migrations.AlterField(
            model_name='atribuicaodisciplinaturma',
            name='aulas_semanais',
            field=models.PositiveSmallIntegerField(
                choices=[(i, f'{i} aula(s) por semana') for i in range(1, 41)]
            ),
        ),
    ]
