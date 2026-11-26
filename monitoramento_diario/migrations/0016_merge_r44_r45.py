# Merge migration: R44 and R45 both branched from 0014.
from django.db import migrations

class Migration(migrations.Migration):
    dependencies = [
        ('monitoramento_diario', '0015_publicar_atualizacao_r44'),
        ('monitoramento_diario', '0015_publicar_atualizacao_r45'),
    ]
    operations = []
