from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='ArquivoHorario', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('turno', models.CharField(choices=[('VESPERTINO','Vespertino'),('NOTURNO','Noturno')], max_length=20, unique=True)),
            ('arquivo', models.FileField(upload_to='horarios/arquivos/')),
            ('versao', models.PositiveIntegerField(default=1)),
            ('publicado', models.BooleanField(default=False)),
            ('atualizado_em', models.DateTimeField(auto_now=True)),
            ('observacao', models.TextField(blank=True)),
            ('atualizado_por', models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,related_name='horarios_atualizados',to=settings.AUTH_USER_MODEL)),
        ], options={'ordering':['turno']}),
        migrations.CreateModel(name='PaginaProfessor', fields=[
            ('id', models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('pagina_pdf', models.PositiveIntegerField(help_text='Número da página no PDF, começando em 1')),
            ('ativo', models.BooleanField(default=True)),
            ('arquivo_horario', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='paginas_professores',to='horarios.arquivohorario')),
            ('professor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='paginas_horario',to=settings.AUTH_USER_MODEL)),
        ], options={'ordering':['professor__first_name','professor__last_name'],'unique_together':{('professor','arquivo_horario')}}),
    ]
