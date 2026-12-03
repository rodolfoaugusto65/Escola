from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def popular_catalogo(apps, schema_editor):
    Disciplina = apps.get_model('monitoramento_diario', 'DisciplinaCatalogo')
    Atribuicao = apps.get_model('monitoramento_diario', 'AtribuicaoDisciplinaTurma')
    PreCadastro = apps.get_model('monitoramento_diario', 'PreCadastroProfessor')
    nomes = set(Atribuicao.objects.values_list('componente', flat=True))
    for texto in PreCadastro.objects.values_list('disciplinas_solicitadas', flat=True):
        nomes.update(x.strip() for x in (texto or '').split(',') if x.strip())
    for nome in sorted({(n or '').strip() for n in nomes if (n or '').strip()}):
        Disciplina.objects.get_or_create(nome=nome)


class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0039_dados_docentes_precadastro'),
        ('turmas', '0002_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='DisciplinaCatalogo',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nome', models.CharField(max_length=160, unique=True)),
                ('ativa', models.BooleanField(default=True)),
                ('criada_em', models.DateTimeField(auto_now_add=True)),
                ('criada_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='disciplinas_monitoramento_criadas', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['nome'], 'verbose_name': 'Disciplina do catálogo', 'verbose_name_plural': 'Disciplinas do catálogo'},
        ),
        migrations.RunPython(popular_catalogo, migrations.RunPython.noop),
        migrations.CreateModel(
            name='AtuacaoProfessor',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('revisada_em', models.DateTimeField(auto_now=True)),
                ('disciplinas', models.ManyToManyField(blank=True, related_name='professores_declarados', to='monitoramento_diario.disciplinacatalogo')),
                ('professor', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='atuacao_declarada', to='monitoramento_diario.professormonitorado')),
                ('turmas', models.ManyToManyField(blank=True, related_name='professores_declarados', to='turmas.turma')),
            ],
            options={'verbose_name': 'Atuação declarada do professor', 'verbose_name_plural': 'Atuações declaradas dos professores'},
        ),
    ]
