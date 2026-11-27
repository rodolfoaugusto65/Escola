from django.db import migrations, models

def converter_matriculas_vazias(apps,schema_editor):
    Professor=apps.get_model('monitoramento_diario','ProfessorMonitorado')
    Professor.objects.filter(matricula='').update(matricula=None)

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0004_publicar_atualizacao_r37')]
    operations=[migrations.RunPython(converter_matriculas_vazias,migrations.RunPython.noop),migrations.AlterField(model_name='professormonitorado',name='matricula',field=models.CharField(max_length=30,unique=True,null=True,blank=True))]
