# Generated for GerEdu — fechamento do ano letivo.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ('alunos', '0006_aluno_historico_aluno_reclassificado_aluno_situacao_and_more'),
        ('turmas', '0002_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='LoteFechamento',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ano_letivo', models.PositiveIntegerField(db_index=True, default=django.utils.timezone.localdate().year)),
                ('arquivo', models.FileField(upload_to='fechamento_letivo/%Y/%m/')),
                ('nome_original', models.CharField(max_length=255)),
                ('enviado_em', models.DateTimeField(auto_now_add=True)),
                ('status', models.CharField(choices=[('IMPORTADO','Importado'),('EM_CONFERENCIA','Em conferência'),('CONCLUIDO','Concluído')], default='IMPORTADO', max_length=20)),
                ('total_paginas', models.PositiveIntegerField(default=0)),
                ('total_vinculados', models.PositiveIntegerField(default=0)),
                ('total_divergencias', models.PositiveIntegerField(default=0)),
                ('observacoes', models.TextField(blank=True)),
                ('enviado_por', models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,to=settings.AUTH_USER_MODEL)),
                ('turma', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='lotes_fechamento',to='turmas.turma')),
            ],
            options={'ordering':['-enviado_em']},
        ),
        migrations.CreateModel(
            name='FichaEstudanteFechamento',
            fields=[
                ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
                ('matricula_extraida',models.CharField(blank=True,db_index=True,max_length=30)),
                ('nome_extraido',models.CharField(blank=True,db_index=True,max_length=180)),
                ('turma_extraida',models.CharField(blank=True,max_length=100)),
                ('resultado_origem',models.CharField(blank=True,max_length=100)),
                ('media_anual',models.DecimalField(blank=True,decimal_places=2,max_digits=5,null=True)),
                ('faltas_total',models.PositiveIntegerField(blank=True,null=True)),
                ('carga_horaria_prevista',models.DecimalField(blank=True,decimal_places=2,max_digits=8,null=True)),
                ('carga_horaria_cursada',models.DecimalField(blank=True,decimal_places=2,max_digits=8,null=True)),
                ('frequencia_percentual',models.DecimalField(blank=True,decimal_places=2,max_digits=5,null=True)),
                ('situacao_preliminar',models.CharField(choices=[('APROVACAO','Apto pelos critérios'),('PENDENCIA_NOTA','Abaixo da média mínima'),('PENDENCIA_FREQUENCIA','Abaixo da frequência mínima'),('PENDENCIA_AMBOS','Abaixo dos dois critérios'),('TRANSFERIDO','Transferido'),('RECLASSIFICADO','Reclassificado'),('SEM_DADOS','Dados insuficientes')],default='SEM_DADOS',max_length=30)),
                ('dados_extraidos',models.JSONField(blank=True,default=dict)),
                ('texto_original',models.TextField(blank=True)),
                ('divergencias',models.JSONField(blank=True,default=list)),
                ('revisado',models.BooleanField(default=False)),
                ('criado_em',models.DateTimeField(auto_now_add=True)),
                ('aluno',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,related_name='fichas_fechamento',to='alunos.aluno')),
                ('lote',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='fichas',to='fechamento_letivo.lotefechamento')),
            ],
            options={'ordering':['nome_extraido']},
        ),
        migrations.CreateModel(
            name='DisciplinaFechamento',
            fields=[
                ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
                ('nome',models.CharField(max_length=160)),
                ('media_anual',models.DecimalField(blank=True,decimal_places=2,max_digits=5,null=True)),
                ('faltas',models.PositiveIntegerField(blank=True,null=True)),
                ('carga_prevista',models.DecimalField(blank=True,decimal_places=2,max_digits=8,null=True)),
                ('carga_cursada',models.DecimalField(blank=True,decimal_places=2,max_digits=8,null=True)),
                ('dados_bimestres',models.JSONField(blank=True,default=dict)),
                ('linha_original',models.TextField(blank=True)),
                ('ficha',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='disciplinas',to='fechamento_letivo.fichaestudantefechamento')),
            ],
            options={'ordering':['nome']},
        ),
        migrations.CreateModel(
            name='ConselhoFinal',
            fields=[
                ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
                ('ano_letivo',models.PositiveIntegerField(db_index=True)),
                ('data_conselho',models.DateField(default=django.utils.timezone.localdate().year)),
                ('local',models.CharField(blank=True,max_length=180)),
                ('participantes',models.TextField(blank=True)),
                ('resumo',models.TextField(blank=True)),
                ('status',models.CharField(choices=[('RASCUNHO','Em preparação'),('FINALIZADO','Finalizado')],default='RASCUNHO',max_length=15)),
                ('finalizado_em',models.DateTimeField(blank=True,null=True)),
                ('criado_em',models.DateTimeField(auto_now_add=True)),
                ('criado_por',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,related_name='conselhos_finais_criados',to=settings.AUTH_USER_MODEL)),
                ('finalizado_por',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,related_name='conselhos_finais_finalizados',to=settings.AUTH_USER_MODEL)),
                ('turma',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='conselhos_finais',to='turmas.turma')),
            ],
            options={'ordering':['-ano_letivo','turma__ano_escolar','turma__nome']},
        ),
        migrations.CreateModel(
            name='DecisaoConselhoFinal',
            fields=[
                ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
                ('situacao_calculada',models.CharField(choices=[('APROVACAO','Apto pelos critérios'),('PENDENCIA_NOTA','Abaixo da média mínima'),('PENDENCIA_FREQUENCIA','Abaixo da frequência mínima'),('PENDENCIA_AMBOS','Abaixo dos dois critérios'),('TRANSFERIDO','Transferido'),('RECLASSIFICADO','Reclassificado'),('SEM_DADOS','Dados insuficientes')],max_length=30)),
                ('situacao_final',models.CharField(choices=[('APROVADO','Aprovado'),('APROVADO_CONSELHO','Aprovado pelo Conselho'),('RETIDO_NOTA','Retido por aproveitamento'),('RETIDO_FREQUENCIA','Retido por frequência'),('RETIDO_AMBOS','Retido por aproveitamento e frequência'),('TRANSFERIDO','Transferido'),('RECLASSIFICADO','Reclassificado'),('SEM_RESULTADO','Sem resultado definido')],max_length=30)),
                ('justificativa',models.TextField(blank=True)),
                ('decidido_em',models.DateTimeField(auto_now=True)),
                ('conselho',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='decisoes',to='fechamento_letivo.conselhofinal')),
                ('decidido_por',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,to=settings.AUTH_USER_MODEL)),
                ('ficha',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='decisoes',to='fechamento_letivo.fichaestudantefechamento')),
            ],
            options={'ordering':['ficha__nome_extraido']},
        ),
        migrations.AddConstraint(model_name='fichaestudantefechamento',constraint=models.UniqueConstraint(condition=~models.Q(matricula_extraida=''),fields=('lote','matricula_extraida'),name='uniq_ficha_lote_matricula')),
        migrations.AddConstraint(model_name='conselhofinal',constraint=models.UniqueConstraint(fields=('turma','ano_letivo'),name='uniq_conselho_final_turma_ano')),
        migrations.AddConstraint(model_name='decisaoconselhofinal',constraint=models.UniqueConstraint(fields=('conselho','ficha'),name='uniq_decisao_conselho_ficha')),
        migrations.CreateModel(
            name='HistoricoDecisaoConselhoFinal',
            fields=[
                ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
                ('situacao_anterior',models.CharField(blank=True,max_length=30)),
                ('situacao_nova',models.CharField(max_length=30)),
                ('justificativa',models.TextField(blank=True)),
                ('criado_em',models.DateTimeField(auto_now_add=True)),
                ('decisao',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='historico',to='fechamento_letivo.decisaoconselhofinal')),
                ('usuario',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering':['-criado_em'],'verbose_name':'Histórico de decisão do Conselho Final','verbose_name_plural':'Históricos de decisões do Conselho Final'},
        ),
    ]
