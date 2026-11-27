from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0028_publicar_atualizacao_r55')]
    operations=[
        migrations.CreateModel(name='AlertaCampoDiario',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('titulo',models.CharField(max_length=220)),
            ('mensagem',models.TextField()),
            ('nivel',models.CharField(choices=[('INFO','Informativo'),('ATENCAO','Atenção'),('URGENTE','Urgente')],default='ATENCAO',max_length=12)),
            ('assinatura',models.CharField(db_index=True,max_length=64)),
            ('importado_em',models.DateTimeField(auto_now_add=True)),
            ('lida_em',models.DateTimeField(blank=True,null=True)),
            ('professor',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='alertas_campos_diario',to='monitoramento_diario.professormonitorado')),
        ],options={'verbose_name':'Alerta de campos do diário','verbose_name_plural':'Alertas de campos do diário','ordering':['-importado_em']}),
        migrations.AddConstraint(model_name='alertacampodiario',constraint=models.UniqueConstraint(fields=('professor','assinatura'),name='monitor_alerta_campos_assinatura_unica')),
    ]
