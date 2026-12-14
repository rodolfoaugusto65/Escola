# Controles separados para conferência do diário e exclusão auditável de ajustes.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0047_integrar_ajustes_coordenacao'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.AddField(model_name='registroaulasbimestre', name='diario_conferido', field=models.BooleanField(default=False)),
        migrations.AddField(model_name='registroaulasbimestre', name='diario_conferido_por', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='diarios_monitoramento_conferidos', to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name='registroaulasbimestre', name='diario_conferido_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='registroaulasbimestre', name='observacao_diario', field=models.TextField(blank=True)),
        migrations.AddField(model_name='registrolancamentocoordenacao', name='excluido_por', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='registros_aulas_coordenacao_excluidos', to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name='registrolancamentocoordenacao', name='excluido_em', field=models.DateTimeField(blank=True, null=True)),
        migrations.AlterField(model_name='registrolancamentocoordenacao', name='status_verificacao', field=models.CharField(choices=[('PENDENTE','Aguardando conferência'),('CONFIRMADO','Conferido e incorporado'),('REJEITADO','Não confirmado'),('EXCLUIDO','Excluído')], db_index=True, default='PENDENTE', max_length=12)),
    ]
