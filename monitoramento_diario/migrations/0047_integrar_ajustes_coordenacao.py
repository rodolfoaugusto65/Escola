# GerEdu: integração dos lançamentos da coordenação ao fechamento do professor.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0046_registro_lancamento_coordenacao'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='registroaulasbimestre',
            name='aulas_ajuste_coordenacao',
            field=models.PositiveIntegerField(default=0, help_text='Aulas adicionais verificadas e incorporadas pela coordenação.'),
        ),
        migrations.AddField(
            model_name='registrolancamentocoordenacao',
            name='status_verificacao',
            field=models.CharField(choices=[('PENDENTE', 'Aguardando conferência'), ('CONFIRMADO', 'Conferido e incorporado'), ('REJEITADO', 'Não confirmado')], db_index=True, default='PENDENTE', max_length=12),
        ),
        migrations.AddField(
            model_name='registrolancamentocoordenacao',
            name='verificado_em',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='registrolancamentocoordenacao',
            name='registro_bimestre',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ajustes_coordenacao', to='monitoramento_diario.registroaulasbimestre'),
        ),
        migrations.AddField(
            model_name='registrolancamentocoordenacao',
            name='verificado_por',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ajustes_aulas_verificados', to=settings.AUTH_USER_MODEL),
        ),
    ]
