# Generated for GerEdu R60.61
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0045_validacao_fechamento_professor'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='RegistroLancamentoCoordenacao',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ano', models.PositiveIntegerField(db_index=True)),
                ('bimestre', models.PositiveSmallIntegerField(choices=[(1, '1º'), (2, '2º'), (3, '3º'), (4, '4º')])),
                ('quantidade_aulas', models.PositiveIntegerField()),
                ('data_lancamento_sigeduca', models.DateField()),
                ('observacao', models.TextField(blank=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('atribuicao', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='registros_coordenacao', to='monitoramento_diario.atribuicaodisciplinaturma')),
                ('registrado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='registros_lancamento_coordenacao', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-data_lancamento_sigeduca', '-criado_em'], 'verbose_name': 'Registro de aulas lançado pela coordenação', 'verbose_name_plural': 'Registros de aulas lançados pela coordenação'},
        ),
    ]
