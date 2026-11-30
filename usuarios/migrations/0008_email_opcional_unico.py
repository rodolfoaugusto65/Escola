# GerEdu R60.1: e-mail opcional com unicidade para endereços preenchidos.
from django.db import migrations, models

def normalizar_emails_vazios(apps, schema_editor):
    Usuario = apps.get_model('usuarios', 'Usuario')
    # Converte strings vazias/compostas por espaços para NULL antes de alterar
    # a coluna; PostgreSQL permite múltiplos NULL em uma coluna UNIQUE.
    for usuario in Usuario.objects.only('pk', 'email').all():
        email = (usuario.email or '').strip()
        if not email:
            Usuario.objects.filter(pk=usuario.pk).update(email=None)
        elif email != usuario.email:
            Usuario.objects.filter(pk=usuario.pk).update(email=email)

def restaurar_emails_vazios(apps, schema_editor):
    Usuario = apps.get_model('usuarios', 'Usuario')
    Usuario.objects.filter(email__isnull=True).update(email='')

class Migration(migrations.Migration):
    dependencies = [('usuarios', '0007_alter_usuario_foto_alter_usuario_perfil')]
    operations = [
        migrations.RunPython(normalizar_emails_vazios, restaurar_emails_vazios),
        migrations.AlterField(
            model_name='usuario', name='email',
            field=models.EmailField(blank=True, null=True, unique=True),
        ),
    ]
