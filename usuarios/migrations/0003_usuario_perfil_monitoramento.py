from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('usuarios','0002_alter_usuario_managers')]
    operations=[migrations.AlterField(model_name='usuario',name='perfil',field=models.CharField(choices=[('DIRECAO','Direção'),('COORD','Coordenador(a)'),('SECRETARIA','Secretária(o)'),('TEC_ADM','Técnico Administrativo'),('PROF','Professor(a)'),('MONITORAMENTO','Professor monitorado')],default='PROF',max_length=20,verbose_name='Perfil do Usuário'))]
