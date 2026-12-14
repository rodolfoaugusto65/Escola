import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class LoteFechamento(models.Model):
    STATUS = [('RECEBIDO','Recebido'),('PROCESSANDO','Processando'),('EM_CONFERENCIA','Em conferência'),('ERRO','Erro na leitura'),('IMPORTADO','Importado'),('CONCLUIDO','Concluído')]
    ano_letivo = models.PositiveIntegerField(default=timezone.localdate().year, db_index=True)
    turma = models.ForeignKey('turmas.Turma', on_delete=models.PROTECT, related_name='lotes_fechamento')
    arquivo = models.FileField(upload_to='fechamento_letivo/%Y/%m/')
    nome_original = models.CharField(max_length=255)
    enviado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    enviado_em = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS, default='IMPORTADO')
    total_paginas = models.PositiveIntegerField(default=0)
    total_vinculados = models.PositiveIntegerField(default=0)
    total_divergencias = models.PositiveIntegerField(default=0)
    observacoes = models.TextField(blank=True)
    processo_id = models.UUIDField(null=True, blank=True, db_index=True)
    turmas_selecionadas = models.JSONField(default=list, blank=True)
    paginas_processadas = models.PositiveIntegerField(default=0)
    etapa_processamento = models.CharField(max_length=80, blank=True)
    erro_processamento = models.TextField(blank=True)
    processo_id = models.UUIDField(null=True, blank=True, db_index=True)
    turmas_selecionadas = models.JSONField(default=list, blank=True)
    paginas_processadas = models.PositiveIntegerField(default=0)
    etapa_processamento = models.CharField(max_length=80, blank=True)
    erro_processamento = models.TextField(blank=True)

    class Meta:
        ordering = ['-enviado_em']

    def __str__(self):
        return f'{self.turma} - {self.ano_letivo} - {self.nome_original}'


class FichaEstudanteFechamento(models.Model):
    STATUS_PRELIMINAR = [
        ('APROVACAO','Apto pelos critérios'),
        ('PENDENCIA_NOTA','Abaixo da média mínima'),
        ('PENDENCIA_FREQUENCIA','Abaixo da frequência mínima'),
        ('DEPENDENCIA','Dependência — até quatro disciplinas'),
        ('PENDENCIA_AMBOS','Abaixo dos dois critérios'),
        ('TRANSFERIDO','Transferido'),
        ('RECLASSIFICADO','Reclassificado'),
        ('SEM_DADOS','Dados insuficientes'),
    ]
    lote = models.ForeignKey(LoteFechamento, on_delete=models.CASCADE, related_name='fichas')
    aluno = models.ForeignKey('alunos.Aluno', null=True, blank=True, on_delete=models.SET_NULL, related_name='fichas_fechamento')
    matricula_extraida = models.CharField(max_length=30, blank=True, db_index=True)
    nome_extraido = models.CharField(max_length=180, blank=True, db_index=True)
    turma_extraida = models.CharField(max_length=100, blank=True)
    resultado_origem = models.CharField(max_length=100, blank=True)
    media_anual = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    faltas_total = models.PositiveIntegerField(null=True, blank=True)
    carga_horaria_prevista = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    carga_horaria_cursada = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    frequencia_percentual = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    situacao_preliminar = models.CharField(max_length=30, choices=STATUS_PRELIMINAR, default='SEM_DADOS')
    dados_extraidos = models.JSONField(default=dict, blank=True)
    texto_original = models.TextField(blank=True)
    divergencias = models.JSONField(default=list, blank=True)
    revisado = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nome_extraido']
        constraints = [models.UniqueConstraint(fields=['lote','matricula_extraida'], condition=~models.Q(matricula_extraida=''), name='uniq_ficha_lote_matricula')]

    def calcular_situacao(self):
        resultado = (self.resultado_origem or '').upper()
        if 'TRANSFERID' in resultado:
            self.situacao_preliminar = 'TRANSFERIDO'
            return self.situacao_preliminar
        if 'RECLASSIFIC' in resultado:
            self.situacao_preliminar = 'RECLASSIFICADO'
            return self.situacao_preliminar
        disciplinas = list(self.disciplinas.all()) if self.pk else []
        abaixo = sum(1 for d in disciplinas if d.media_anual is not None and d.media_anual < 6)
        sem_nota = any(d.media_anual is None for d in disciplinas)
        etapa = (getattr(self.lote.turma, 'etapa', '') or '').upper()
        if self.media_anual is None or self.frequencia_percentual is None or sem_nota:
            self.situacao_preliminar = 'SEM_DADOS'
        elif self.frequencia_percentual < 75:
            self.situacao_preliminar = 'PENDENCIA_FREQUENCIA'
        elif etapa == 'EM' and 1 <= abaixo <= 4:
            self.situacao_preliminar = 'DEPENDENCIA'
        elif abaixo > 0:
            self.situacao_preliminar = 'PENDENCIA_NOTA'
        else:
            self.situacao_preliminar = 'APROVACAO'
        return self.situacao_preliminar

    def __str__(self):
        return f'{self.nome_extraido} - {self.get_situacao_preliminar_display()}'


class DisciplinaFechamento(models.Model):
    ficha = models.ForeignKey(FichaEstudanteFechamento, on_delete=models.CASCADE, related_name='disciplinas')
    nome = models.CharField(max_length=160)
    media_anual = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    faltas = models.PositiveIntegerField(null=True, blank=True)
    carga_prevista = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    carga_cursada = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    dados_bimestres = models.JSONField(default=dict, blank=True)
    linha_original = models.TextField(blank=True)

    class Meta:
        ordering = ['nome']


class ConselhoFinal(models.Model):
    STATUS = [('RASCUNHO','Em preparação'),('FINALIZADO','Finalizado')]
    turma = models.ForeignKey('turmas.Turma', on_delete=models.PROTECT, related_name='conselhos_finais')
    ano_letivo = models.PositiveIntegerField(db_index=True)
    data_conselho = models.DateField(default=timezone.localdate)
    local = models.CharField(max_length=180, blank=True)
    participantes = models.TextField(blank=True)
    resumo = models.TextField(blank=True)
    coordenador_nome = models.CharField(max_length=180, blank=True)
    disciplinas_selecionadas = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=15, choices=STATUS, default='RASCUNHO')
    codigo_verificacao = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='conselhos_finais_criados')
    finalizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='conselhos_finais_finalizados')
    finalizado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-ano_letivo','turma__ano_escolar','turma__nome']
        constraints = [models.UniqueConstraint(fields=['turma','ano_letivo'], name='uniq_conselho_final_turma_ano')]

    def __str__(self):
        return f'Conselho final - {self.turma} - {self.ano_letivo}'


class DecisaoConselhoFinal(models.Model):
    SITUACOES = [
        ('APROVADO','Aprovado'),
        ('APROVADO_CONSELHO','Aprovado pelo Conselho'),
        ('RETIDO_NOTA','Retido por aproveitamento'),
        ('DEPENDENCIA','Dependência (até quatro disciplinas)'),
        ('RETIDO_FREQUENCIA','Retido por frequência'),
        ('RETIDO_AMBOS','Retido por aproveitamento e frequência'),
        ('TRANSFERIDO','Transferido'),
        ('RECLASSIFICADO','Reclassificado'),
        ('SEM_RESULTADO','Sem resultado definido'),
    ]
    conselho = models.ForeignKey(ConselhoFinal, on_delete=models.CASCADE, related_name='decisoes')
    ficha = models.ForeignKey(FichaEstudanteFechamento, on_delete=models.PROTECT, related_name='decisoes')
    situacao_calculada = models.CharField(max_length=30, choices=FichaEstudanteFechamento.STATUS_PRELIMINAR)
    situacao_final = models.CharField(max_length=30, choices=SITUACOES)
    justificativa = models.TextField(blank=True)
    decidido_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    decidido_em = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['conselho','ficha'], name='uniq_decisao_conselho_ficha')]
        ordering = ['ficha__nome_extraido']

    def __str__(self):
        return f'{self.ficha.nome_extraido}: {self.get_situacao_final_display()}'


class HistoricoDecisaoConselhoFinal(models.Model):
    decisao = models.ForeignKey(DecisaoConselhoFinal, on_delete=models.CASCADE, related_name='historico')
    situacao_anterior = models.CharField(max_length=30, blank=True)
    situacao_nova = models.CharField(max_length=30)
    justificativa = models.TextField(blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']
        verbose_name = 'Histórico de decisão do Conselho Final'
        verbose_name_plural = 'Históricos de decisões do Conselho Final'


class SessaoUploadFechamento(models.Model):
    STATUS = [('RECEBENDO','Recebendo arquivo'),('CONCLUIDO','Arquivo montado'),('ERRO','Erro')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome_arquivo = models.CharField(max_length=255)
    tamanho_bytes = models.PositiveBigIntegerField(default=0)
    total_partes = models.PositiveIntegerField(default=0)
    partes_recebidas = models.JSONField(default=list, blank=True)
    ano_letivo = models.PositiveIntegerField()
    turmas_ids = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=15, choices=STATUS, default='RECEBENDO')
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    criado_em = models.DateTimeField(auto_now_add=True)


class ParteUploadFechamento(models.Model):
    sessao = models.ForeignKey(SessaoUploadFechamento, on_delete=models.CASCADE, related_name='partes')
    indice = models.PositiveIntegerField()
    arquivo = models.FileField(upload_to='fechamento_letivo/temporarios/%Y/%m/')
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['sessao','indice'], name='uniq_parte_upload_fechamento')]
        ordering = ['indice']
