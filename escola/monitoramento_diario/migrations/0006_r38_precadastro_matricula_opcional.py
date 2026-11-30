from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0005_r38_matricula_opcional')]
    operations=[
        migrations.AlterField(model_name='precadastroprofessor',name='matricula',field=models.CharField(max_length=30,db_index=True,blank=True)),
        migrations.RemoveConstraint(model_name='precadastroprofessor',name='monitor_pre_cadastro_matricula_pendente_unico'),
        migrations.AddConstraint(model_name='precadastroprofessor',constraint=models.UniqueConstraint(condition=models.Q(status__in=['PENDENTE','EM_ANALISE'],matricula__gt=''),fields=('matricula',),name='monitor_pre_cadastro_matricula_pendente_unico')),
    ]
