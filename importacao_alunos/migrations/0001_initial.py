from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial = True
    dependencies = [('usuarios', '0008_email_opcional_unico'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name='LoteImportacaoAlunos', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('pdf_fichas', models.FileField(upload_to='importacao_alunos/fichas/%Y/%m/')),
        ('pdf_responsaveis', models.FileField(upload_to='importacao_alunos/responsaveis/%Y/%m/')),
        ('status', models.CharField(choices=[('ANALISADO','Analisado'),('IMPORTADO','Importado'),('ERRO','Erro')], default='ANALISADO', max_length=15)),
        ('dados', models.JSONField(blank=True, default=list)),
        ('resumo', models.JSONField(blank=True, default=dict)),
        ('log', models.TextField(blank=True)),
        ('total_extraidos', models.PositiveIntegerField(default=0)),
        ('total_novos', models.PositiveIntegerField(default=0)),
        ('total_atualizados', models.PositiveIntegerField(default=0)),
        ('total_ignorados', models.PositiveIntegerField(default=0)),
        ('criado_em', models.DateTimeField(auto_now_add=True)),
        ('processado_em', models.DateTimeField(blank=True, null=True)),
        ('criado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
    ], options={'ordering':['-criado_em']})]
