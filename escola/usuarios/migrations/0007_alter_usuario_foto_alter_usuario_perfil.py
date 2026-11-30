# GerEdu R60: aligns migration state with current Usuario model.
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('usuarios', '0006_merge_20261130_1245')]
    operations = [
        migrations.AlterField(
            model_name='usuario',
            name='perfil',
            field=models.CharField(
                choices=[
                    ('DIRECAO', 'Direção'),
                    ('COORD', 'Coordenador(a)'),
                    ('SECRETARIA', 'Secretária(o)'),
                    ('TEC_ADM', 'Técnico Administrativo'),
                    ('PROF', 'Professor(a)'),
                    ('MONITORAMENTO', 'Professor(a) — Monitoramento'),
                ],
                default='PROF',
                max_length=20,
                verbose_name='Perfil do Usuário',
            ),
        ),
        migrations.AlterField(
            model_name='usuario',
            name='foto',
            field=models.ImageField(
                blank=True,
                null=True,
                upload_to='usuarios/fotos/%Y/%m/',
                verbose_name='Foto de perfil',
            ),
        ),
    ]
