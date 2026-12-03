from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0037_planejamento_aulas_fechamento'),
        ('turmas', '0002_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='AtribuicaoDisciplinaTurma',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('componente', models.CharField(max_length=160)),
                ('aulas_semanais', models.PositiveSmallIntegerField(choices=[(i, f'{i} aula(s) por semana') for i in range(1, 7)])),
                ('ativa', models.BooleanField(default=True)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('criado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='atribuicoes_componentes_criadas', to=settings.AUTH_USER_MODEL)),
                ('professor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='atribuicoes_componentes', to='monitoramento_diario.professormonitorado')),
                ('turma', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='atribuicoes_componentes', to='turmas.turma')),
            ],
            options={'ordering': ['turma__ano_letivo', 'turma__ano_escolar', 'turma__nome', 'componente']},
        ),
        migrations.AddConstraint(model_name='atribuicaodisciplinaturma', constraint=models.UniqueConstraint(fields=('turma','professor','componente'), name='atrib_disc_turma_prof_comp_unq')),
        migrations.AddField(model_name='registroaulasbimestre', name='status_conferencia', field=models.CharField(choices=[('RASCUNHO','Rascunho'),('ENVIADO','Enviado para conferência'),('AJUSTE','Devolvido para ajuste'),('APROVADO','Conferido/aprovado')], default='RASCUNHO', max_length=12)),
        migrations.AddField(model_name='registroaulasbimestre', name='justificativa', field=models.TextField(blank=True)),
        migrations.AddField(model_name='registroaulasbimestre', name='observacao_coordenacao', field=models.TextField(blank=True)),
        migrations.AddField(model_name='registroaulasbimestre', name='conferido_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='registroaulasbimestre', name='conferido_por', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='registros_aulas_conferidos', to=settings.AUTH_USER_MODEL)),
    ]
