from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("monitoramento_diario", "0036_vinculo_manual_monitoramento_csv")]
    operations = [
        migrations.CreateModel(
            name="PlanejamentoAulasProfessor",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ano", models.PositiveIntegerField(default=2026)),
                ("turma", models.CharField(max_length=60)),
                ("componente", models.CharField(max_length=160)),
                ("aulas_semanais", models.PositiveSmallIntegerField(choices=[(i, f"{i} aula(s) por semana") for i in range(1, 7)])),
                ("criado_em", models.DateTimeField(auto_now_add=True)),
                ("atualizado_em", models.DateTimeField(auto_now=True)),
                ("professor", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="planejamentos_aulas", to="monitoramento_diario.professormonitorado")),
            ],
            options={"ordering": ["professor__nome", "turma", "componente"]},
        ),
        migrations.AddConstraint(model_name="planejamentoaulasprofessor", constraint=models.UniqueConstraint(fields=("professor", "ano", "turma", "componente"), name="planej_aula_prof_ano_turma_comp_unico")),
        migrations.CreateModel(
            name="RegistroAulasBimestre",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("bimestre", models.PositiveSmallIntegerField(choices=[(1, "1º"), (2, "2º"), (3, "3º"), (4, "4º")])),
                ("aulas_lancadas", models.PositiveIntegerField(default=0)),
                ("atualizado_em", models.DateTimeField(auto_now=True)),
                ("planejamento", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bimestres", to="monitoramento_diario.planejamentoaulasprofessor")),
            ],
            options={"ordering": ["bimestre"]},
        ),
        migrations.AddConstraint(model_name="registroaulasbimestre", constraint=models.UniqueConstraint(fields=("planejamento", "bimestre"), name="registro_aulas_planej_bim_unico")),
        migrations.CreateModel(
            name="PeriodoBimestreMonitoramento",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ano", models.PositiveIntegerField(default=2026)),
                ("bimestre", models.PositiveSmallIntegerField(choices=[(1, "1º"), (2, "2º"), (3, "3º"), (4, "4º")])),
                ("inicio", models.DateField(blank=True, null=True)),
                ("fim", models.DateField(blank=True, null=True)),
            ],
            options={"ordering": ["ano", "bimestre"]},
        ),
        migrations.AddConstraint(model_name="periodobimestremonitoramento", constraint=models.UniqueConstraint(fields=("ano", "bimestre"), name="periodo_monitoramento_ano_bim_unico")),
    ]
