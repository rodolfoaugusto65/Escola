from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0022_publicar_atualizacao_r50')]
    operations=[migrations.CreateModel(name='ConfigEmailMonitoramento',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('email_remetente',models.EmailField(blank=True,max_length=254)),('usuario_smtp',models.EmailField(blank=True,max_length=254)),('senha_smtp_criptografada',models.TextField(blank=True)),('host',models.CharField(default='smtp.gmail.com',max_length=200)),('porta',models.PositiveIntegerField(default=587)),('usar_tls',models.BooleanField(default=True)),('atualizado_em',models.DateTimeField(auto_now=True))],options={'verbose_name':'Configuração de e-mail do monitoramento','verbose_name_plural':'Configuração de e-mail do monitoramento'})]
