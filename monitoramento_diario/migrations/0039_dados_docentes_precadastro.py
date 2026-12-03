from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0038_atribuicoes_e_conferencia_bimestral'),
    ]

    operations = [
        migrations.AddField(
            model_name='precadastroprofessor',
            name='disciplinas_solicitadas',
            field=models.TextField(blank=True, help_text='Disciplinas que o professor informa lecionar.'),
        ),
        migrations.AddField(
            model_name='precadastroprofessor',
            name='turmas_solicitadas',
            field=models.JSONField(blank=True, default=list, help_text='IDs das turmas selecionadas no pré-cadastro.'),
        ),
    ]
