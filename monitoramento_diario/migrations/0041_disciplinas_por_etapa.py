from django.db import migrations, models


FUNDAMENTAL = [
    "Arte", "Educação Física", "Língua Estrangeira (Inglês)", "Língua Portuguesa",
    "Matemática", "Geografia", "História", "Ciências da Natureza",
]
MEDIO = [
    "Filosofia", "Geografia", "História", "Sociologia", "Arte", "Educação Física",
    "Língua Estrangeira (Inglês)", "Língua Portuguesa", "Biologia", "Física",
    "Química", "Matemática",
]


def popular_disciplinas_por_etapa(apps, schema_editor):
    Disciplina = apps.get_model("monitoramento_diario", "DisciplinaCatalogo")
    for nome in FUNDAMENTAL:
        obj, _ = Disciplina.objects.get_or_create(nome=nome, defaults={"etapas": ["EF"]})
        etapas = list(obj.etapas or [])
        if "EF" not in etapas:
            etapas.append("EF")
            obj.etapas = etapas
            obj.save(update_fields=["etapas"])
    for nome in MEDIO:
        obj, _ = Disciplina.objects.get_or_create(nome=nome, defaults={"etapas": ["EM"]})
        etapas = list(obj.etapas or [])
        if "EM" not in etapas:
            etapas.append("EM")
            obj.etapas = etapas
            obj.save(update_fields=["etapas"])


class Migration(migrations.Migration):
    dependencies = [("monitoramento_diario", "0040_catalogo_disciplinas_atuacao_professor")]
    operations = [
        migrations.AddField(
            model_name="disciplinacatalogo",
            name="etapas",
            field=models.JSONField(blank=True, default=list, help_text="Etapas em que a disciplina é utilizada: EF e/ou EM."),
        ),
        migrations.RunPython(popular_disciplinas_por_etapa, migrations.RunPython.noop),
    ]
