from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('monitoramento_diario','0009_publicar_atualizacao_r40')]
    operations = [migrations.AddField(model_name='precadastroprofessor',name='foto',field=models.ImageField(blank=True,null=True,upload_to='monitoramento_professores/%Y/%m/'))]
