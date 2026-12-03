from django.contrib import admin
from .models import ImportacaoMonitoramento, ProfessorMonitorado, RegistroAtribuicaoMonitoramento, PreCadastroProfessor, AcompanhamentoInconsistencia, HistoricoAcessoProfessor, EmailNotificacaoMonitoramento

@admin.register(ImportacaoMonitoramento)
class ImportacaoAdmin(admin.ModelAdmin):
    list_display=('arquivo_nome','importado_em','importado_por','total_registros','total_professores','atual')
    readonly_fields=('importado_em','total_registros','total_professores')

@admin.register(ProfessorMonitorado)
class ProfessorAdmin(admin.ModelAdmin):
    list_display=('nome','matricula','usuario','importacao_atual')
    search_fields=('nome','matricula')

@admin.register(RegistroAtribuicaoMonitoramento)
class RegistroAdmin(admin.ModelAdmin):
    list_display=('professor','turma','turno','componente','atribuicao_vigente','teve_lancamento','importacao')
    list_filter=('atribuicao_vigente','teve_lancamento','turno','componente')
    search_fields=('professor__nome','professor__matricula','turma')

@admin.register(PreCadastroProfessor)
class PreCadastroAdmin(admin.ModelAdmin):
    list_display=('first_name','last_name','matricula','cpf','status','criado_em')
    list_filter=('status',)
    search_fields=('first_name','last_name','matricula','cpf','email')
    readonly_fields=('senha_hash','criado_em','analisado_em')

@admin.register(AcompanhamentoInconsistencia)
class AcompanhamentoAdmin(admin.ModelAdmin):
    list_display=('registro','tipo','status','atualizado_em','atualizado_por')
    list_filter=('status',)

@admin.register(HistoricoAcessoProfessor)
class HistoricoAcessoProfessorAdmin(admin.ModelAdmin):
    list_display=("cadastro","status_anterior","status_novo","registrado_em","registrado_por")
    readonly_fields=("registrado_em",)

from .models import NotaProfessor, ConferenciaAnoLetivo, ChatPresenca, ChatMensagem, ConfigEmailMonitoramento

@admin.register(NotaProfessor)
class NotaProfessorAdmin(admin.ModelAdmin):
    list_display=('professor','titulo','enviada_por','criada_em','email_enviado','lida_em')
    list_filter=('email_enviado','criada_em')
    search_fields=('professor__nome','titulo','mensagem')

@admin.register(ConferenciaAnoLetivo)
class ConferenciaAnoLetivoAdmin(admin.ModelAdmin):
    list_display=('professor','ano','turma','componente','bimestre_1','bimestre_2','bimestre_3','bimestre_4','atualizado_em')
    list_filter=('ano','bimestre_1','bimestre_2','bimestre_3','bimestre_4')
    search_fields=('professor__nome','professor__matricula','turma','componente')

@admin.register(ChatPresenca)
class ChatPresencaAdmin(admin.ModelAdmin):
    list_display=('usuario','status','ultima_atividade','atualizado_em')
    list_filter=('status',)

@admin.register(ChatMensagem)
class ChatMensagemAdmin(admin.ModelAdmin):
    list_display=('remetente','destinatario','enviada_em','lida_em')
    search_fields=('remetente__username','destinatario__username','texto')
    readonly_fields=('enviada_em','lida_em')


@admin.register(EmailNotificacaoMonitoramento)
class EmailNotificacaoMonitoramentoAdmin(admin.ModelAdmin):
    list_display=('destinatario','assunto','evento','enviado','tentado_em')
    list_filter=('enviado','evento','tentado_em')
    search_fields=('destinatario','assunto','erro')
    readonly_fields=('cadastro','destinatario','assunto','evento','enviado','erro','mensagem','tentado_em')
    ordering=('-tentado_em',)

@admin.register(ConfigEmailMonitoramento)
class ConfigEmailMonitoramentoAdmin(admin.ModelAdmin):
    list_display=('provedor','email_remetente','usuario_smtp','host','porta','usar_tls','atualizado_em')
    readonly_fields=('senha_smtp_criptografada','chave_api_criptografada','atualizado_em')

from .models import AlertaCampoDiario
@admin.register(AlertaCampoDiario)
class AlertaCampoDiarioAdmin(admin.ModelAdmin):
    list_display=('professor','nivel','titulo','importado_em','lida_em')
    list_filter=('nivel','importado_em','lida_em')
    search_fields=('professor__nome','titulo','mensagem')


from .models import DisciplinaCatalogo, AtuacaoProfessor

@admin.register(DisciplinaCatalogo)
class DisciplinaCatalogoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'ativa', 'criada_em')
    list_filter = ('ativa',)
    search_fields = ('nome',)

@admin.register(AtuacaoProfessor)
class AtuacaoProfessorAdmin(admin.ModelAdmin):
    list_display = ('professor', 'revisada_em')
    search_fields = ('professor__nome', 'professor__matricula')
    filter_horizontal = ('disciplinas', 'turmas')


from .models import AtuacaoDisciplinaTurma

@admin.register(AtuacaoDisciplinaTurma)
class AtuacaoDisciplinaTurmaAdmin(admin.ModelAdmin):
    list_display = ('professor', 'disciplina', 'turma', 'ativa', 'origem', 'atualizada_em')
    list_filter = ('ativa', 'disciplina', 'turma__etapa', 'turma__ano_letivo')
    search_fields = ('professor__nome', 'disciplina__nome', 'turma__ano_escolar', 'turma__nome')
