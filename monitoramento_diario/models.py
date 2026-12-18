from django.conf import settings
from django.db import models
from django.db.models import Q


class ImportacaoMonitoramento(models.Model):
    arquivo_nome = models.CharField(max_length=255)
    importado_em = models.DateTimeField(auto_now_add=True)
    importado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='monitoramento_importacoes')
    ano = models.PositiveIntegerField(default=2026)
    total_registros = models.PositiveIntegerField(default=0)
    total_professores = models.PositiveIntegerField(default=0)
    atual = models.BooleanField(default=False)
    observacao = models.TextField(blank=True)
    class Meta:
        ordering = ['-importado_em']
        verbose_name = 'Importação de monitoramento'
        verbose_name_plural = 'Importações de monitoramento'
    def __str__(self):
        return f'{self.arquivo_nome} — {self.importado_em:%d/%m/%Y %H:%M}'


class ProfessorMonitorado(models.Model):
    matricula = models.CharField(max_length=30, unique=True, null=True, blank=True)
    nome = models.CharField(max_length=200, db_index=True)
    importacao_atual = models.ForeignKey(ImportacaoMonitoramento, null=True, blank=True, on_delete=models.SET_NULL, related_name='professores')
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='monitoramento_professor')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['nome']
        verbose_name = 'Professor monitorado'
        verbose_name_plural = 'Professores monitorados'
    @property
    def matricula_pendente(self):
        return not bool((self.matricula or '').strip())
    def __str__(self):
        return f'{self.nome} ({self.matricula or "Matrícula pendente"})'


class RegistroAtribuicaoMonitoramento(models.Model):
    importacao = models.ForeignKey(ImportacaoMonitoramento, on_delete=models.CASCADE, related_name='registros')
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='atribuicoes')
    ano = models.PositiveIntegerField(default=2026)
    dre = models.CharField(max_length=120, blank=True)
    municipio = models.CharField(max_length=120, blank=True)
    codigo_lotacao = models.CharField(max_length=30, blank=True)
    lotacao = models.CharField(max_length=255, blank=True)
    etapa_educacenso = models.CharField(max_length=255, blank=True)
    codigo_matriz = models.CharField(max_length=30, blank=True)
    matriz = models.CharField(max_length=255, blank=True)
    tipo_curso = models.CharField(max_length=80, blank=True)
    turma = models.CharField(max_length=30, blank=True)
    turno = models.CharField(max_length=80, blank=True)
    componente = models.CharField(max_length=150, blank=True)
    inicio_atribuicao = models.DateField(null=True, blank=True)
    final_atribuicao = models.DateField(null=True, blank=True)
    atribuicao_vigente = models.BooleanField(default=False)
    teve_lancamento = models.BooleanField(default=False)
    data_ultima_aula = models.DateField(null=True, blank=True)
    data_ultimo_lancamento = models.DateTimeField(null=True, blank=True)
    quantidade_aulas = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    carga_horaria_prevista = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    linha_origem = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ['professor__nome', 'turma', 'componente']
        indexes = [models.Index(fields=['importacao', 'professor'], name='monitor_reg_import_prof_idx'), models.Index(fields=['importacao', 'atribuicao_vigente'], name='monitor_reg_import_vig_idx')]
        verbose_name = 'Registro de atribuição monitorada'
        verbose_name_plural = 'Registros de atribuições monitoradas'
    @property
    def turma_completa(self):
        import re
        etapa=(self.etapa_educacenso or '').replace('\t',' ').strip()
        serie_match=re.search(r'(\d{1,2}\s*[º°]\s*ANO|\d{1,2}\s*[º°]\s*(?:SERIE|SÉRIE)|\d{1,2}\s*[º°])', etapa, re.I)
        serie=serie_match.group(1).upper().replace('°','º').replace('ANO','').replace('SERIE','').replace('SÉRIE','').strip() if serie_match else ''
        turma=(self.turma or '').strip()
        if serie and turma:
            return f'{serie}{turma}'
        return turma or etapa or 'Turma não identificada'
    def __str__(self):
        return f'{self.professor} — {self.turma_completa} — {self.componente}'
    @property
    def inconsistencias(self):
        flags = []
        if self.atribuicao_vigente and not self.teve_lancamento:
            flags.append('Atribuição vigente sem lançamento registrado')
        if self.data_ultima_aula and self.data_ultimo_lancamento and self.data_ultimo_lancamento.date() < self.data_ultima_aula:
            flags.append('Último lançamento anterior à última aula')
        if self.atribuicao_vigente and self.data_ultima_aula and self.final_atribuicao and self.data_ultima_aula > self.final_atribuicao:
            flags.append('Data da última aula posterior ao fim da atribuição')
        if self.teve_lancamento and not self.data_ultimo_lancamento:
            flags.append('Lançamento indicado como SIM sem data do último lançamento')
        if self.teve_lancamento and not self.data_ultima_aula:
            flags.append('Lançamento indicado como SIM sem data da última aula')
        if self.atribuicao_vigente and not self.data_ultima_aula:
            flags.append('Atribuição vigente sem data da última aula')
        if not self.teve_lancamento and self.quantidade_aulas > 0:
            flags.append('Quantidade de aulas positiva, mas TeveLancamento está como NÃO')
        if self.quantidade_aulas < 0 or self.carga_horaria_prevista < 0:
            flags.append('Quantidade/carga horária com valor negativo')
        return flags


class PreCadastroProfessor(models.Model):
    STATUS = [('PENDENTE','Aguardando análise'),('EM_ANALISE','Em análise'),('APROVADO','Aprovado'),('REJEITADO','Rejeitado'),('SUSPENSO','Suspenso')]
    matricula = models.CharField(max_length=30, db_index=True, blank=True)
    cpf = models.CharField(max_length=11, db_index=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField()
    telefone = models.CharField(max_length=15, blank=True)
    # Preferências declaradas pelo professor no pré-cadastro.
    # As turmas guardam IDs do cadastro oficial de turmas, sem duplicá-las.
    disciplinas_solicitadas = models.TextField(blank=True, help_text='Disciplinas que o professor informa lecionar.')
    turmas_solicitadas = models.JSONField(default=list, blank=True, help_text='IDs das turmas selecionadas no pré-cadastro.')
    atuacao_solicitada = models.JSONField(default=list, blank=True, help_text='Relação individual entre cada disciplina e as turmas em que o professor atua.')
    foto = models.ImageField(upload_to='monitoramento_professores/%Y/%m/', null=True, blank=True)
    senha_hash = models.CharField(max_length=256)
    status = models.CharField(max_length=20, choices=STATUS, default='PENDENTE', db_index=True)
    professor = models.ForeignKey(ProfessorMonitorado, null=True, blank=True, on_delete=models.SET_NULL, related_name='pre_cadastros')
    analisado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='pre_cadastros_analisados')
    analisado_em = models.DateTimeField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-criado_em']
        verbose_name = 'Pré-cadastro de professor'
        verbose_name_plural = 'Pré-cadastros de professores'
        constraints = [models.UniqueConstraint(fields=['cpf'], condition=models.Q(status__in=['PENDENTE','EM_ANALISE']), name='monitor_pre_cadastro_cpf_pendente_unico'), models.UniqueConstraint(fields=['matricula'], condition=models.Q(status__in=['PENDENTE','EM_ANALISE'], matricula__gt=''), name='monitor_pre_cadastro_matricula_pendente_unico'), models.UniqueConstraint(fields=['email'], condition=models.Q(status__in=['PENDENTE','EM_ANALISE']), name='monitor_pre_cadastro_email_pendente_unico')]
    @property
    def turmas_solicitadas_nomes(self):
        ids = [int(v) for v in (self.turmas_solicitadas or []) if str(v).isdigit()]
        if not ids:
            return []
        from turmas.models import Turma
        return [str(t) for t in Turma.objects.filter(pk__in=ids).order_by('-ano_letivo', 'etapa', 'ano_escolar', 'nome')]

    def __str__(self):
        return f'{self.first_name} {self.last_name} — {self.matricula} ({self.get_status_display()})'


class AcompanhamentoInconsistencia(models.Model):
    STATUS = [('PENDENTE','Pendente'),('COMUNICADO','Professor comunicado'),('EM_CORRECAO','Em correção'),('RESOLVIDO','Resolvido'),('JUSTIFICADO','Justificado')]
    registro = models.ForeignKey(RegistroAtribuicaoMonitoramento, on_delete=models.CASCADE, related_name='acompanhamentos')
    tipo = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=STATUS, default='PENDENTE')
    observacao = models.TextField(blank=True)
    atualizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-atualizado_em']
        verbose_name = 'Acompanhamento de inconsistência'
        verbose_name_plural = 'Acompanhamentos de inconsistências'
        constraints = [models.UniqueConstraint(fields=['registro','tipo'], name='monitor_acompanhamento_registro_tipo_unico')]


class HistoricoAcompanhamento(models.Model):
    acompanhamento = models.ForeignKey(AcompanhamentoInconsistencia, on_delete=models.CASCADE, related_name='historico')
    status_anterior = models.CharField(max_length=20, blank=True)
    status_novo = models.CharField(max_length=20)
    observacao = models.TextField(blank=True)
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    registrado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-registrado_em']
        verbose_name = 'Histórico de acompanhamento'
        verbose_name_plural = 'Históricos de acompanhamento'


class HistoricoAcessoProfessor(models.Model):
    cadastro = models.ForeignKey(PreCadastroProfessor, on_delete=models.CASCADE, related_name='historico_acesso')
    status_anterior = models.CharField(max_length=20, blank=True)
    status_novo = models.CharField(max_length=20)
    observacao = models.TextField(blank=True)
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    registrado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-registrado_em']
        verbose_name = 'Histórico de acesso do professor'
        verbose_name_plural = 'Históricos de acesso dos professores'


class EmailNotificacaoMonitoramento(models.Model):
    cadastro = models.ForeignKey(PreCadastroProfessor, null=True, blank=True, on_delete=models.SET_NULL, related_name='emails_notificacao')
    destinatario = models.EmailField()
    assunto = models.CharField(max_length=250)
    evento = models.CharField(max_length=60, default='NOTIFICACAO')
    enviado = models.BooleanField(default=False)
    erro = models.TextField(blank=True)
    mensagem = models.TextField(blank=True)
    tentado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-tentado_em']
        verbose_name = 'Registro de envio de e-mail do monitoramento'
        verbose_name_plural = 'Registros de envio de e-mail do monitoramento'
    def __str__(self):
        return f'{self.destinatario} — {self.assunto} — {"enviado" if self.enviado else "falha"}'

class NotaProfessor(models.Model):
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='notas_coord')
    titulo = models.CharField(max_length=160)
    mensagem = models.TextField()
    registro = models.ForeignKey(RegistroAtribuicaoMonitoramento, null=True, blank=True, on_delete=models.SET_NULL, related_name='notas_coord')
    enviada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    criada_em = models.DateTimeField(auto_now_add=True)
    lida_em = models.DateTimeField(null=True, blank=True)
    email_enviado = models.BooleanField(default=False)
    class Meta:
        ordering = ['-criada_em']
        verbose_name = 'Nota ao professor'
        verbose_name_plural = 'Notas aos professores'
    def __str__(self):
        return f'{self.professor.nome}: {self.titulo}'


class ConferenciaAnoLetivo(models.Model):
    BIMESTRE_CHOICES = [('NAO_CONFERIDO','Não conferido'),('OK','Conferido / regular'),('PENDENTE','Pendência'),('NAO_APLICA','Não se aplica')]
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='conferencias_ano')
    ano = models.PositiveIntegerField(default=2026)
    turma = models.CharField(max_length=30)
    componente = models.CharField(max_length=150)
    bimestre_1 = models.CharField(max_length=20,choices=BIMESTRE_CHOICES,default='NAO_CONFERIDO')
    bimestre_2 = models.CharField(max_length=20,choices=BIMESTRE_CHOICES,default='NAO_CONFERIDO')
    bimestre_3 = models.CharField(max_length=20,choices=BIMESTRE_CHOICES,default='NAO_CONFERIDO')
    bimestre_4 = models.CharField(max_length=20,choices=BIMESTRE_CHOICES,default='NAO_CONFERIDO')
    observacao = models.TextField(blank=True)
    conferido_por = models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['professor__nome','turma','componente']
        constraints=[models.UniqueConstraint(fields=['professor','ano','turma','componente'],name='monitor_conferencia_prof_ano_turma_comp_unico')]
        verbose_name='Conferência do ano letivo'
        verbose_name_plural='Conferências do ano letivo'
    @property
    def situacao(self):
        vals=[self.bimestre_1,self.bimestre_2,self.bimestre_3,self.bimestre_4]
        if 'PENDENTE' in vals:return 'PENDENTE'
        if all(v in ('OK','NAO_APLICA') for v in vals):return 'CONCLUIDO'
        return 'EM_CONFERENCIA'

class ChatPresenca(models.Model):
    STATUS=[('DISPONIVEL','Disponível'),('AUSENTE','Ausente'),('OFFLINE','Offline')]
    usuario=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='chat_presenca')
    status=models.CharField(max_length=20,choices=STATUS,default='OFFLINE')
    ultima_atividade=models.DateTimeField(null=True,blank=True)
    atualizado_em=models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name='Status no chat'
        verbose_name_plural='Status no chat'
    def __str__(self):return f'{self.usuario}: {self.get_status_display()}'

class ChatMensagem(models.Model):
    remetente=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='chat_enviadas')
    destinatario=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='chat_recebidas')
    texto=models.TextField(max_length=4000)
    enviada_em=models.DateTimeField(auto_now_add=True)
    lida_em=models.DateTimeField(null=True,blank=True)
    class Meta:
        ordering=['enviada_em']
        indexes=[
            models.Index(fields=['remetente','destinatario','enviada_em'],name='chat_msg_pair_date_idx'),
            models.Index(fields=['destinatario','remetente','enviada_em'],name='chat_msg_rec_date_idx'),
        ]
        verbose_name='Mensagem de chat'
        verbose_name_plural='Mensagens de chat'


class ConfigEmailMonitoramento(models.Model):
    """Configuração de e-mail. Segredos SMTP/API são armazenados criptografados."""
    PROVIDER_CHOICES = [('SMTP','SMTP'), ('RESEND_API','Resend API (HTTPS)')]
    provedor = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default='SMTP')
    email_remetente = models.EmailField(blank=True)
    usuario_smtp = models.EmailField(blank=True)
    senha_smtp_criptografada = models.TextField(blank=True)
    chave_api_criptografada = models.TextField(blank=True)
    host = models.CharField(max_length=200, default='smtp.gmail.com')
    porta = models.PositiveIntegerField(default=587)
    usar_tls = models.BooleanField(default=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuração de e-mail do monitoramento'
        verbose_name_plural = 'Configuração de e-mail do monitoramento'

    @classmethod
    def atual(cls):
        return cls.objects.order_by('-pk').first()

    def definir_senha(self, senha):
        if not senha:
            return
        from cryptography.fernet import Fernet
        import hashlib, base64
        chave=base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
        self.senha_smtp_criptografada=Fernet(chave).encrypt(senha.encode()).decode()

    def obter_senha(self):
        if not self.senha_smtp_criptografada: return ''
        from cryptography.fernet import Fernet
        import hashlib, base64
        chave=base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
        try: return Fernet(chave).decrypt(self.senha_smtp_criptografada.encode()).decode()
        except Exception: return ''

    def definir_chave_api(self, segredo):
        if not segredo: return
        from cryptography.fernet import Fernet
        import hashlib, base64
        chave=base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
        self.chave_api_criptografada=Fernet(chave).encrypt(segredo.encode()).decode()

    def obter_chave_api(self):
        if not self.chave_api_criptografada: return ''
        from cryptography.fernet import Fernet
        import hashlib, base64
        chave=base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
        try: return Fernet(chave).decrypt(self.chave_api_criptografada.encode()).decode()
        except Exception: return ''

class AlertaCampoDiario(models.Model):
    NIVEL=[('INFO','Informativo'),('ATENCAO','Atenção'),('URGENTE','Urgente')]
    professor=models.ForeignKey(ProfessorMonitorado,on_delete=models.CASCADE,related_name='alertas_campos_diario')
    importacao_csv=models.ForeignKey('ImportacaoAlertaCSV',null=True,blank=True,on_delete=models.SET_NULL,related_name='alertas_campos')
    escola=models.CharField(max_length=255,blank=True)
    etapa=models.CharField(max_length=255,blank=True)
    turno=models.CharField(max_length=80,blank=True,db_index=True)
    turma=models.CharField(max_length=100,blank=True,db_index=True)
    componente=models.CharField(max_length=180,blank=True)
    ultimo_lancamento=models.CharField(max_length=80,blank=True)
    dias_sem_lancamento=models.IntegerField(null=True,blank=True)
    pe_de_meia=models.CharField(max_length=30,blank=True)
    titulo=models.CharField(max_length=220)
    mensagem=models.TextField()
    nivel=models.CharField(max_length=12,choices=NIVEL,default='ATENCAO')
    assinatura=models.CharField(max_length=64,db_index=True)
    importado_em=models.DateTimeField(auto_now_add=True)
    lida_em=models.DateTimeField(null=True,blank=True)
    class Meta:
        ordering=['-importado_em']
        verbose_name='Alerta de campos do diário'
        verbose_name_plural='Alertas de campos do diário'
        constraints=[models.UniqueConstraint(fields=['professor','assinatura'],name='monitor_alerta_campos_assinatura_unica')]
    def __str__(self): return f'{self.professor} — {self.titulo}'


class ImportacaoAlertasDiario(models.Model):
    arquivo_nome=models.CharField(max_length=255)
    importado_em=models.DateTimeField(auto_now_add=True)
    importado_por=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name='importacoes_alertas_diario')
    total_linhas=models.PositiveIntegerField(default=0)
    linhas_vinculadas=models.PositiveIntegerField(default=0)
    linhas_sem_cadastro=models.PositiveIntegerField(default=0)
    linhas_ambiguas=models.PositiveIntegerField(default=0)
    alertas_novos=models.PositiveIntegerField(default=0)
    alertas_atualizados=models.PositiveIntegerField(default=0)
    observacao=models.TextField(blank=True)
    class Meta:
        ordering=['-importado_em']
        verbose_name='Importação de alertas do diário'
        verbose_name_plural='Importações de alertas do diário'
    def __str__(self): return f'{self.arquivo_nome} — {self.importado_em:%d/%m/%Y %H:%M}'

class ProfessorDiarioNaoVinculado(models.Model):
    MOTIVO=[('SEM_CADASTRO','Professor sem cadastro no monitoramento'),('NOME_AMBIGUO','Nome duplicado/ambíguo no monitoramento')]
    importacao=models.ForeignKey(ImportacaoAlertasDiario,on_delete=models.CASCADE,related_name='nao_vinculados')
    professor_nome=models.CharField(max_length=220,db_index=True)
    escola=models.CharField(max_length=255,blank=True)
    etapa=models.CharField(max_length=255,blank=True)
    turno=models.CharField(max_length=80,blank=True,db_index=True)
    turma=models.CharField(max_length=100,blank=True,db_index=True)
    componente=models.CharField(max_length=180,blank=True)
    ultimo_lancamento=models.CharField(max_length=80,blank=True)
    dias_sem_lancamento=models.IntegerField(null=True,blank=True)
    pe_de_meia=models.CharField(max_length=30,blank=True)
    motivo=models.CharField(max_length=20,choices=MOTIVO,default='SEM_CADASTRO')
    assinatura=models.CharField(max_length=64,db_index=True)
    class Meta:
        ordering=['professor_nome','turno','turma','componente']
        constraints=[models.UniqueConstraint(fields=['importacao','assinatura'],name='monitor_csv_naovinc_assinatura_unica')]
    def __str__(self): return f'{self.professor_nome} — {self.turma} — {self.componente}'


class ProfessorDiarioCSVRegistro(models.Model):
    importacao=models.ForeignKey(ImportacaoAlertasDiario,on_delete=models.CASCADE,related_name='registros_vinculados')
    professor=models.ForeignKey(ProfessorMonitorado,on_delete=models.CASCADE,related_name='registros_csv_diario')
    escola=models.CharField(max_length=255,blank=True)
    etapa=models.CharField(max_length=255,blank=True)
    turno=models.CharField(max_length=80,blank=True,db_index=True)
    turma=models.CharField(max_length=100,blank=True,db_index=True)
    componente=models.CharField(max_length=180,blank=True)
    ultimo_lancamento=models.CharField(max_length=80,blank=True)
    dias_sem_lancamento=models.IntegerField(null=True,blank=True)
    pe_de_meia=models.CharField(max_length=30,blank=True)
    alertas_gerados=models.PositiveIntegerField(default=0)
    assinatura=models.CharField(max_length=64,db_index=True)
    class Meta:
        ordering=['professor__nome','turno','turma','componente']
        constraints=[models.UniqueConstraint(fields=['importacao','assinatura'],name='monitor_csv_vinc_assinatura_unica')]
    def __str__(self): return f'{self.professor.nome} — {self.turma} — {self.componente}'


# R59: histórico e auditoria das importações do segundo CSV de monitoramento.
class ImportacaoAlertaCSV(models.Model):
    STATUS=[('PENDENTE','Aguardando processamento'),('PROCESSANDO','Processando'),('CONCLUIDA','Concluída'),('ERRO','Erro')]
    arquivo_nome=models.CharField(max_length=255)
    status=models.CharField(max_length=20,choices=STATUS,default='CONCLUIDA',db_index=True)
    csv_bruto=models.TextField(blank=True)
    cursor_processamento=models.PositiveIntegerField(default=0)
    processado_em=models.DateTimeField(null=True,blank=True)
    erro_processamento=models.TextField(blank=True)
    importado_em=models.DateTimeField(auto_now_add=True)
    total_linhas=models.PositiveIntegerField(default=0)
    total_vinculados=models.PositiveIntegerField(default=0)
    total_nao_vinculados=models.PositiveIntegerField(default=0)
    total_ambiguos=models.PositiveIntegerField(default=0)
    total_alertas_novos=models.PositiveIntegerField(default=0)
    importado_por=models.ForeignKey(settings.AUTH_USER_MODEL,blank=True,null=True,on_delete=models.SET_NULL,related_name='monitoramento_csv_importacoes')
    class Meta:
        ordering=['-importado_em']
        verbose_name='Importação de monitoramento do CSV'
        verbose_name_plural='Importações de monitoramento do CSV'
    def __str__(self): return f'{self.arquivo_nome} — {self.importado_em:%d/%m/%Y %H:%M}'

class LinhaMonitoramentoCSV(models.Model):
    STATUS_VINCULO=[('VINCULADO','Professor vinculado'),('NAO_VINCULADO','Sem cadastro/vínculo'),('AMBIGUO','Nome duplicado/ambíguo')]
    STATUS_NOTIFICACAO=[('CRIADA','Notificação interna criada'),('ATUALIZADA','Notificação interna já existente/atualizada'),('SEM_VINCULO','Não enviada: professor sem vínculo'),('AMBIGUO','Não enviada: correspondência ambígua'),('SEM_ALERTA','Sem alerta gerado')]
    linha_origem=models.PositiveIntegerField(default=0)
    escola=models.CharField(max_length=255,blank=True)
    etapa=models.CharField(max_length=255,blank=True)
    turno=models.CharField(max_length=80,blank=True,db_index=True)
    turma=models.CharField(max_length=80,blank=True,db_index=True)
    componente=models.CharField(max_length=180,blank=True)
    professor_nome=models.CharField(max_length=220,db_index=True)
    data_ultimo_lancamento=models.CharField(max_length=80,blank=True)
    dias_sem_lancamento=models.IntegerField(blank=True,null=True)
    pe_de_meia=models.CharField(max_length=30,blank=True)
    status_vinculo=models.CharField(max_length=20,choices=STATUS_VINCULO,db_index=True)
    status_notificacao=models.CharField(max_length=20,choices=STATUS_NOTIFICACAO,default='SEM_ALERTA',db_index=True)
    alertas_gerados=models.PositiveIntegerField(default=0)
    nivel_alerta=models.CharField(max_length=12,blank=True,db_index=True)
    detalhe_vinculo=models.CharField(max_length=255,blank=True)
    analisado_em=models.DateTimeField(auto_now_add=True)
    importacao=models.ForeignKey(ImportacaoAlertaCSV,on_delete=models.CASCADE,related_name='linhas')
    professor=models.ForeignKey(ProfessorMonitorado,blank=True,null=True,on_delete=models.SET_NULL,related_name='linhas_monitoramento_csv')
    class Meta:
        ordering=['-importacao__importado_em','professor_nome','turma']
        verbose_name='Linha monitorada do CSV'
        verbose_name_plural='Linhas monitoradas do CSV'
        indexes=[models.Index(fields=['importacao','turno','turma'],name='mon_csv_imp_turn_turma_idx'),models.Index(fields=['importacao','status_vinculo'],name='mon_csv_imp_vinc_idx')]
    def __str__(self): return f'{self.professor_nome} — {self.turma} — {self.componente}'


class RegistroRelatorioMonitoramento(models.Model):
    """Rastreabilidade de relatórios emitidos pela coordenação."""
    codigo = models.CharField(max_length=40, unique=True, db_index=True)
    tipo = models.CharField(max_length=60, db_index=True)
    gerado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='relatorios_monitoramento_gerados')
    gerado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    importacao_atribuicoes = models.ForeignKey(ImportacaoMonitoramento, null=True, blank=True, on_delete=models.SET_NULL, related_name='relatorios_emitidos')
    importacao_alertas = models.ForeignKey(ImportacaoAlertaCSV, null=True, blank=True, on_delete=models.SET_NULL, related_name='relatorios_emitidos')
    total_registros = models.PositiveIntegerField(default=0)
    filtros = models.JSONField(default=dict, blank=True)
    class Meta:
        ordering = ['-gerado_em']
        verbose_name = 'Relatório de monitoramento emitido'
        verbose_name_plural = 'Relatórios de monitoramento emitidos'
    def __str__(self):
        return f'{self.codigo} — {self.tipo} — {self.gerado_em:%d/%m/%Y %H:%M}'


class VinculoManualMonitoramentoCSV(models.Model):
    nome_origem_normalizado = models.CharField(max_length=220, unique=True)
    nome_origem = models.CharField(max_length=220)
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='vinculos_csv_manuais')
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='vinculos_csv_criados')
    atualizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='vinculos_csv_atualizados')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['nome_origem']
        verbose_name = 'Vínculo manual de nome CSV'
        verbose_name_plural = 'Vínculos manuais de nomes CSV'
    def __str__(self):
        return f'{self.nome_origem} → {self.professor.nome}'

# R60.22: modelos de planejamento e fechamento quantitativo de aulas
class PlanejamentoAulasProfessor(models.Model):
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='planejamentos_aulas')
    ano = models.PositiveIntegerField(default=2026)
    turma = models.CharField(max_length=60)
    componente = models.CharField(max_length=160)
    aulas_semanais = models.PositiveSmallIntegerField(choices=[(i, f'{i} aula(s) por semana') for i in range(1,41)])
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['professor__nome','turma','componente']
        constraints=[models.UniqueConstraint(fields=['professor','ano','turma','componente'], name='planej_aula_prof_ano_turma_comp_unico')]
    def __str__(self): return f'{self.professor.nome} — {self.turma} — {self.componente}'
    @property
    def aulas_previstas_bimestre(self): return int(self.aulas_semanais) * 10
    @property
    def aulas_previstas_ano(self): return int(self.aulas_semanais) * 40
    @property
    def aulas_lancadas_ano(self):
        # Total operacional: lançamento informado pelo professor + ajuste
        # conferido pela coordenação, sem sobrescrever o valor original.
        return sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in self.bimestres.all())
    @property
    def percentual_ano(self):
        previsto=self.aulas_previstas_ano
        return round(self.aulas_lancadas_ano*100/previsto,1) if previsto else 0
    @property
    def fechamento_ok(self): return self.percentual_ano >= 85

class RegistroAulasBimestre(models.Model):
    STATUS_CONFERENCIA = [('RASCUNHO','Rascunho'),('ENVIADO','Enviado para conferência'),('AJUSTE','Devolvido para ajuste'),('APROVADO','Conferido/aprovado')]
    planejamento = models.ForeignKey(PlanejamentoAulasProfessor, on_delete=models.CASCADE, related_name='bimestres')
    bimestre = models.PositiveSmallIntegerField(choices=[(1,'1º'),(2,'2º'),(3,'3º'),(4,'4º')])
    aulas_lancadas = models.PositiveIntegerField(default=0)
    aulas_ajuste_coordenacao = models.PositiveIntegerField(default=0, help_text='Aulas adicionais verificadas e incorporadas pela coordenação.')
    status_conferencia = models.CharField(max_length=12, choices=STATUS_CONFERENCIA, default='RASCUNHO')
    justificativa = models.TextField(blank=True)
    observacao_coordenacao = models.TextField(blank=True)
    conferido_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='registros_aulas_conferidos')
    conferido_em = models.DateTimeField(null=True, blank=True)
    # Segunda etapa: conferência material do diário no SIGEDUCA, separada
    # da aprovação da quantidade informada pelo professor.
    diario_conferido = models.BooleanField(default=False)
    diario_conferido_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='diarios_monitoramento_conferidos')
    diario_conferido_em = models.DateTimeField(null=True, blank=True)
    observacao_diario = models.TextField(blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['bimestre']
        constraints=[models.UniqueConstraint(fields=['planejamento','bimestre'], name='registro_aulas_planej_bim_unico')]
    @property
    def aulas_previstas(self): return self.planejamento.aulas_previstas_bimestre
    @property
    def percentual(self):
        total = self.aulas_lancadas + self.aulas_ajuste_coordenacao
        return round(total*100/self.aulas_previstas,1) if self.aulas_previstas else 0
    @property
    def dentro_variacao(self): return self.percentual >= 85

class PeriodoBimestreMonitoramento(models.Model):
    ano = models.PositiveIntegerField(default=2026)
    bimestre = models.PositiveSmallIntegerField(choices=[(1,'1º'),(2,'2º'),(3,'3º'),(4,'4º')])
    inicio = models.DateField(null=True, blank=True)
    fim = models.DateField(null=True, blank=True)
    class Meta:
        ordering=['ano','bimestre']
        constraints=[models.UniqueConstraint(fields=['ano','bimestre'], name='periodo_monitoramento_ano_bim_unico')]
    def __str__(self): return f'{self.bimestre}º bimestre / {self.ano}'


class DisciplinaCatalogo(models.Model):
    """Catálogo único de componentes curriculares utilizado no pré-cadastro e nas atribuições."""
    nome = models.CharField(max_length=160, unique=True)
    etapas = models.JSONField(default=list, blank=True, help_text='Etapas em que a disciplina é utilizada: EF e/ou EM.')
    ativa = models.BooleanField(default=True)
    criada_em = models.DateTimeField(auto_now_add=True)
    criada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='disciplinas_monitoramento_criadas')
    class Meta:
        ordering = ['nome']
        verbose_name = 'Disciplina do catálogo'
        verbose_name_plural = 'Disciplinas do catálogo'
    def __str__(self):
        return self.nome


class AtuacaoProfessor(models.Model):
    """Declaração revisável de disciplinas e turmas do professor já cadastrado."""
    professor = models.OneToOneField(ProfessorMonitorado, on_delete=models.CASCADE, related_name='atuacao_declarada')
    disciplinas = models.ManyToManyField(DisciplinaCatalogo, blank=True, related_name='professores_declarados')
    turmas = models.ManyToManyField('turmas.Turma', blank=True, related_name='professores_declarados')
    revisada_em = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'Atuação declarada do professor'
        verbose_name_plural = 'Atuações declaradas dos professores'
    def __str__(self):
        return f'Atuação declarada — {self.professor.nome}'


class AtuacaoDisciplinaTurma(models.Model):
    """Declaração individual: uma disciplina associada somente às turmas correspondentes."""
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='atuacoes_disciplina_turma')
    disciplina = models.ForeignKey(DisciplinaCatalogo, on_delete=models.PROTECT, related_name='atuacoes_docentes')
    turma = models.ForeignKey('turmas.Turma', on_delete=models.PROTECT, related_name='atuacoes_docentes')
    ativa = models.BooleanField(default=True)
    origem = models.CharField(max_length=20, default='PROFESSOR')
    atualizada_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['disciplina__nome', 'turma__ano_letivo', 'turma__ano_escolar', 'turma__nome']
        constraints = [models.UniqueConstraint(fields=['professor', 'disciplina', 'turma'], name='atuacao_prof_disc_turma_unq')]
        verbose_name = 'Atuação docente por disciplina e turma'
        verbose_name_plural = 'Atuações docentes por disciplina e turma'
    def __str__(self):
        return f'{self.professor.nome} — {self.disciplina.nome} — {self.turma}'


class AtribuicaoDisciplinaTurma(models.Model):
    """Vínculo oficial entre turma, componente curricular e professor."""
    turma = models.ForeignKey('turmas.Turma', on_delete=models.PROTECT, related_name='atribuicoes_componentes')
    professor = models.ForeignKey(ProfessorMonitorado, null=True, blank=True, on_delete=models.PROTECT, related_name='atribuicoes_componentes')
    componente = models.CharField(max_length=160)
    aulas_semanais = models.PositiveSmallIntegerField(choices=[(i, f'{i} aula(s) por semana') for i in range(1, 41)])
    ativa = models.BooleanField(default=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='atribuicoes_componentes_criadas')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['turma__ano_letivo', 'turma__ano_escolar', 'turma__nome', 'componente']
        constraints = [models.UniqueConstraint(fields=['turma', 'professor', 'componente'], name='atrib_disc_turma_prof_comp_unq')]
    @property
    def aulas_bimestre(self):
        return self.aulas_semanais * 10

    @property
    def aulas_ano(self):
        return self.aulas_semanais * 40

    def __str__(self):
        docente = self.professor.nome if self.professor_id else 'Sem professor'
        return f'{self.turma} — {self.componente} — {docente}'


class ValidacaoFechamentoProfessor(models.Model):
    professor = models.ForeignKey(ProfessorMonitorado, on_delete=models.CASCADE, related_name='validacoes_fechamento')
    ano = models.PositiveIntegerField(db_index=True)
    validado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='validacoes_fechamento_professor')
    validado_em = models.DateTimeField(auto_now_add=True)
    ativo = models.BooleanField(default=True, db_index=True)
    total_diarios = models.PositiveIntegerField(default=0)
    diarios_conferidos = models.PositiveIntegerField(default=0)
    total_bimestres_conferidos = models.PositiveIntegerField(default=0)
    aulas_lancadas = models.PositiveIntegerField(default=0)
    aulas_conferidas = models.PositiveIntegerField(default=0)
    resumo = models.JSONField(default=dict, blank=True)
    observacao = models.TextField(blank=True)
    class Meta:
        ordering = ['-ano', '-validado_em']
        constraints = [models.UniqueConstraint(fields=['professor', 'ano'], name='monitor_validacao_prof_ano_unica')]
    def __str__(self):
        return f'Recibo {self.professor.nome} — {self.ano}'


class RegistroLancamentoCoordenacao(models.Model):
    """Controle administrativo de aulas lançadas manualmente no SIGEDUCA pela coordenação.

    Este registro NÃO cria nem altera aulas no diário oficial do professor.
    """
    atribuicao = models.ForeignKey(AtribuicaoDisciplinaTurma, on_delete=models.PROTECT, related_name='registros_coordenacao')
    ano = models.PositiveIntegerField(db_index=True)
    bimestre = models.PositiveSmallIntegerField(choices=[(1, '1º'), (2, '2º'), (3, '3º'), (4, '4º')])
    quantidade_aulas = models.PositiveIntegerField()
    data_lancamento_sigeduca = models.DateField()
    observacao = models.TextField(blank=True)
    STATUS_VERIFICACAO = [('PENDENTE', 'Aguardando conferência'), ('CONFIRMADO', 'Conferido e incorporado'), ('REJEITADO', 'Não confirmado'), ('EXCLUIDO', 'Excluído')]
    status_verificacao = models.CharField(max_length=12, choices=STATUS_VERIFICACAO, default='PENDENTE', db_index=True)
    registro_bimestre = models.ForeignKey('RegistroAulasBimestre', null=True, blank=True, on_delete=models.SET_NULL, related_name='ajustes_coordenacao')
    verificado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='ajustes_aulas_verificados')
    verificado_em = models.DateTimeField(null=True, blank=True)
    excluido_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='registros_aulas_coordenacao_excluidos')
    excluido_em = models.DateTimeField(null=True, blank=True)
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='registros_lancamento_coordenacao')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_lancamento_sigeduca', '-criado_em']
        verbose_name = 'Registro de aulas lançado pela coordenação'
        verbose_name_plural = 'Registros de aulas lançados pela coordenação'

    def __str__(self):
        return f'{self.atribuicao} — {self.quantidade_aulas} aula(s) — {self.bimestre}º bim./{self.ano}'


class ValidacaoExcepcionalTurma(models.Model):
    """Aceite excepcional da coordenação para turmas entre 80% e 90% de cobertura."""
    turma = models.ForeignKey('turmas.Turma', on_delete=models.PROTECT, related_name='validacoes_excepcionais_fechamento')
    ano = models.PositiveIntegerField(db_index=True)
    percentual_validado = models.DecimalField(max_digits=5, decimal_places=1)
    aulas_previstas = models.PositiveIntegerField(default=0)
    aulas_lancadas = models.PositiveIntegerField(default=0)
    validado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='validacoes_excepcionais_turmas')
    validado_em = models.DateTimeField(auto_now=True)
    observacao = models.TextField(blank=True)
    ativo = models.BooleanField(default=True, db_index=True)
    class Meta:
        ordering = ['turma__nome']
        constraints = [models.UniqueConstraint(fields=['turma', 'ano'], name='validacao_excepc_turma_ano_unq')]
        verbose_name = 'Validação excepcional de turma'
        verbose_name_plural = 'Validações excepcionais de turmas'
    def __str__(self):
        return f'{self.turma} — {self.percentual_validado}% — {self.ano}'


class ValidacaoExcepcionalBimestre(models.Model):
    """Aceite da coordenação para disciplina/turma/bimestre com cobertura de 80% a 89,9%."""
    planejamento = models.ForeignKey(PlanejamentoAulasProfessor, on_delete=models.PROTECT, related_name='validacoes_excepcionais')
    bimestre = models.PositiveSmallIntegerField(choices=[(1, '1º'), (2, '2º'), (3, '3º'), (4, '4º')])
    ano = models.PositiveIntegerField(db_index=True)
    percentual_validado = models.DecimalField(max_digits=5, decimal_places=1)
    aulas_previstas = models.PositiveIntegerField(default=0)
    aulas_lancadas = models.PositiveIntegerField(default=0)
    validado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='validacoes_excepcionais_bimestres')
    validado_em = models.DateTimeField(auto_now=True)
    observacao = models.TextField(blank=True)
    ativo = models.BooleanField(default=True, db_index=True)
    class Meta:
        ordering = ['planejamento__turma', 'planejamento__componente', 'bimestre']
        constraints = [models.UniqueConstraint(fields=['planejamento', 'bimestre', 'ano'], name='validacao_excepc_bim_unq')]
        verbose_name = 'Aceite excepcional de bimestre'
        verbose_name_plural = 'Aceites excepcionais de bimestres'
    def __str__(self):
        return f'{self.planejamento} — {self.bimestre}º bimestre — {self.percentual_validado}%'
