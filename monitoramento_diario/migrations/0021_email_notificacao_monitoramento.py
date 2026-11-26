from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('monitoramento_diario', '0020_publicar_atualizacao_r49')]
    operations = [
        migrations.CreateModel(
            name='EmailNotificacaoMonitoramento',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('destinatario', models.EmailField(max_length=254)),
                ('assunto', models.CharField(max_length=250)),
                ('evento', models.CharField(default='NOTIFICACAO', max_length=60)),
                ('enviado', models.BooleanField(default=False)),
                ('erro', models.TextField(blank=True)),
                ('tentado_em', models.DateTimeField(auto_now_add=True)),
                ('cadastro', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='emails_notificacao', to='monitoramento_diario.precadastroprofessor')),
            ],
            options={'ordering': ['-tentado_em'], 'verbose_name': 'Registro de envio de e-mail do monitoramento', 'verbose_name_plural': 'Registros de envio de e-mail do monitoramento'},
        ),
    ]
