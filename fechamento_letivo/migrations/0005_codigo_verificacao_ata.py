# Generated for GerEdu R60.62
import uuid
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('fechamento_letivo', '0004_upload_em_partes')]
    operations = [
        migrations.AddField(
            model_name='conselhofinal',
            name='codigo_verificacao',
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
