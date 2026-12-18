import tempfile, os
import logging
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction, IntegrityError
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.db.models import Count, Q, F, OuterRef, Subquery, Prefetch
from django.db.models.functions import TruncDate
from django.core.paginator import Paginator
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse
from .models import ValidacaoFechamentoProfessor, ImportacaoMonitoramento, ProfessorMonitorado, RegistroAtribuicaoMonitoramento, PreCadastroProfessor, AcompanhamentoInconsistencia, HistoricoAcompanhamento, HistoricoAcessoProfessor, EmailNotificacaoMonitoramento, NotaProfessor, ConferenciaAnoLetivo, ChatPresenca, ChatMensagem, ConfigEmailMonitoramento, AlertaCampoDiario, ImportacaoAlertaCSV, LinhaMonitoramentoCSV, PlanejamentoAulasProfessor, RegistroAulasBimestre, PeriodoBimestreMonitoramento, AtribuicaoDisciplinaTurma, DisciplinaCatalogo, AtuacaoProfessor, AtuacaoDisciplinaTurma, VinculoManualMonitoramentoCSV, RegistroLancamentoCoordenacao, ValidacaoExcepcionalTurma, ValidacaoExcepcionalBimestre
from .forms import PreCadastroForm, ImportarMonitoramentoForm
from .importacao import importar_planilha
from turmas.models import Turma

User=get_user_model()

def email_professor_evento(email, assunto, mensagem, cadastro=None, evento='NOTIFICACAO'):
    """Envia via provider configurado e registra resultado/diagnóstico."""
    destinatario=(email or '').strip(); sucesso=False; erro=''; cfg=None
    try:
        if not destinatario:
            erro='Cadastro sem endereço de e-mail.'
        else:
            cfg=ConfigEmailMonitoramento.atual()
            provedor=(cfg.provedor if cfg else 'SMTP')
            sender=(cfg.email_remetente if cfg and cfg.email_remetente else settings.DEFAULT_FROM_EMAIL)
            if provedor == 'RESEND_API':
                api_key=cfg.obter_chave_api() if cfg else ''
                if not api_key:
                    erro='Resend API não configurada: informe e salve a chave de API.'
                elif not sender:
                    erro='Resend API: remetente não configurado.'
                else:
                    import json, urllib.request, urllib.error
                    payload=json.dumps({'from':sender,'to':[destinatario],'subject':assunto,'text':mensagem}).encode('utf-8')
                    # User-Agent explícito: requisições Python sem identificação adequada podem
                    # ser bloqueadas pela camada de proteção da API (HTTP 403 / código 1010).
                    headers={
                        'Authorization': f'Bearer {api_key}',
                        'Content-Type': 'application/json',
                        'Accept': 'application/json',
                        'User-Agent': 'GerEdu-Mailer/55.0 (Django; HTTPS API)',
                    }
                    req=urllib.request.Request('https://api.resend.com/emails',data=payload,headers=headers,method='POST')
                    try:
                        with urllib.request.urlopen(req,timeout=25) as resp:
                            body=resp.read().decode('utf-8','replace')
                            sucesso=200 <= resp.status < 300
                            if not sucesso: erro=f'Resend API HTTP {resp.status}: {body[:1200]}'
                    except urllib.error.HTTPError as exc:
                        body=exc.read().decode('utf-8','replace')
                        erro=f'Resend API HTTP {exc.code}: {body[:1200]}'
                        if exc.code == 403 and ('1010' in body or 'cloudflare' in body.lower()):
                            erro += ' | Diagnóstico: bloqueio 403/1010 na camada de proteção; User-Agent GerEdu explícito foi enviado. Verifique também origem/IP e política do provedor.'
                    except Exception as exc:
                        erro=f'{type(exc).__name__}: {str(exc)[:1200]}'
            else:
                host=cfg.host if cfg and cfg.host else settings.EMAIL_HOST
                port=cfg.porta if cfg and cfg.porta else settings.EMAIL_PORT
                user=cfg.usuario_smtp if cfg and cfg.usuario_smtp else settings.EMAIL_HOST_USER
                password=cfg.obter_senha() if cfg and cfg.senha_smtp_criptografada else settings.EMAIL_HOST_PASSWORD
                sender=sender or user
                if settings.EMAIL_BACKEND != 'django.core.mail.backends.smtp.EmailBackend' and not cfg:
                    sucesso=bool(send_mail(assunto,mensagem,sender,[destinatario],fail_silently=False))
                    if not sucesso: erro='Backend de e-mail retornou 0: envio não confirmado.'
                elif not host or not port: erro='Configuração SMTP incompleta: servidor ou porta ausente.'
                elif not user or not password: erro='SMTP não configurado: configure usuário e senha de aplicativo.'
                else:
                    from django.core.mail import EmailMessage
                    from django.core.mail.backends.smtp import EmailBackend
                    backend=EmailBackend(host=host,port=port,username=user,password=password,use_tls=cfg.usar_tls if cfg else settings.EMAIL_USE_TLS,timeout=20,fail_silently=False)
                    sucesso=bool(EmailMessage(assunto,mensagem,sender,[destinatario],connection=backend).send())
                    if not sucesso: erro='SMTP retornou 0: envio não confirmado.'
    except Exception as exc:
        erro=f'{type(exc).__name__}: {str(exc)[:1500]}'
    try:
        EmailNotificacaoMonitoramento.objects.create(cadastro=cadastro, destinatario=destinatario or '(vazio)', assunto=assunto[:250], evento=evento[:60], enviado=sucesso, erro=erro, mensagem=mensagem)
    except Exception: pass
    return sucesso

def coordenacao(user):
    return user.is_authenticated and user.pode_gerenciar_monitoramento_diario



def professor_monitorado_usuario(user):
    """Resolve vínculo por vínculo explícito ou nome exato único, sem ambiguidade."""
    try:
        return user.monitoramento_professor
    except (AttributeError, ProfessorMonitorado.DoesNotExist):
        pass
    nome=(user.get_full_name() or '').strip()
    if not nome: return None
    candidatos=list(ProfessorMonitorado.objects.filter(nome__iexact=nome)[:2])
    return candidatos[0] if len(candidatos)==1 else None

def score_consistencia(registros):
    """Índice de consistência operacional, não percentual oficial de lançamentos."""
    registros=list(registros)
    if not registros: return {'score':None,'nivel':'Sem dados','explicacao':'Ainda não há registros para calcular o indicador.'}
    scores=[]
    for r in registros:
        score_linha=100
        flags=r.inconsistencias
        if r.atribuicao_vigente and not r.teve_lancamento: score_linha-=30
        outras=[f for f in flags if not (r.atribuicao_vigente and not r.teve_lancamento and f=='Atribuição vigente sem lançamento registrado')]
        score_linha-=10*len(outras)
        scores.append(max(0,score_linha))
    pontos=round(sum(scores)/len(scores))
    nivel='Excelente' if pontos>=90 else 'Bom' if pontos>=75 else 'Atenção' if pontos>=50 else 'Crítico'
    return {'score':pontos,'nivel':nivel,'explicacao':'Média por atribuição: base 100; -30 por atribuição vigente sem lançamento; -10 por inconsistência adicional. Índice de consistência dos dados, não percentual oficial de aulas lançadas.'}


def _ler_atuacoes_post(request):
    """Valida payload disciplina -> turmas sem criar combinações cruzadas."""
    import json
    from turmas.models import Turma
    try:
        payload = json.loads(request.POST.get('atuacoes_json', '[]') or '[]')
    except (TypeError, ValueError):
        return None, 'Não foi possível ler a seleção de disciplinas e turmas.'
    if not isinstance(payload, list):
        return None, 'Formato da seleção de atuação inválido.'
    resultado = []
    vistos = set()
    for item in payload:
        if not isinstance(item, dict):
            continue
        try:
            disciplina_id = int(item.get('disciplina'))
        except (TypeError, ValueError):
            continue
        disciplina = DisciplinaCatalogo.objects.filter(pk=disciplina_id, ativa=True).first()
        if not disciplina:
            return None, 'Uma das disciplinas selecionadas não está mais disponível. Atualize a página.'
        turma_ids = item.get('turmas') or []
        if not isinstance(turma_ids, list):
            return None, 'A seleção de turmas está inválida.'
        turmas_ids_validos = []
        for raw_id in turma_ids:
            try:
                turma_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            turma = Turma.objects.filter(pk=turma_id).first()
            if not turma:
                return None, 'Uma das turmas selecionadas não foi encontrada.'
            if turma.etapa in ('EF', 'EM') and turma.etapa not in (disciplina.etapas or []):
                return None, f'A disciplina {disciplina.nome} não está habilitada para a etapa da turma {turma}.'
            if turma_id not in turmas_ids_validos:
                turmas_ids_validos.append(turma_id)
        if turmas_ids_validos:
            chave = (disciplina_id, tuple(sorted(turmas_ids_validos)))
            if chave not in vistos:
                vistos.add(chave)
                resultado.append({'disciplina': disciplina_id, 'turmas': turmas_ids_validos})
    if not resultado:
        return None, 'Selecione pelo menos uma disciplina e as respectivas turmas.'
    return resultado, ''


def _salvar_atuacoes_disciplina_turma(professor, atuacoes, origem='PROFESSOR'):
    """Atualiza relações específicas e desativa as removidas, preservando histórico."""
    from turmas.models import Turma
    selecionadas = set()
    for item in atuacoes:
        disciplina_id = int(item['disciplina'])
        for turma_id in item['turmas']:
            selecionadas.add((disciplina_id, int(turma_id)))
    existentes = AtuacaoDisciplinaTurma.objects.filter(professor=professor)
    for existente in existentes:
        if (existente.disciplina_id, existente.turma_id) not in selecionadas and existente.ativa:
            existente.ativa = False
            existente.save(update_fields=['ativa', 'atualizada_em'])
    for disciplina_id, turma_id in selecionadas:
        AtuacaoDisciplinaTurma.objects.update_or_create(
            professor=professor, disciplina_id=disciplina_id, turma_id=turma_id,
            defaults={'ativa': True, 'origem': origem},
        )


def pre_cadastro(request):
    from turmas.models import Turma
    if request.method == 'POST':
        form=PreCadastroForm(request.POST,request.FILES)
        atuacoes, erro_atuacao = _ler_atuacoes_post(request)
        form_valido = form.is_valid()
        if erro_atuacao:
            form.add_error(None, erro_atuacao)
        if form_valido and not erro_atuacao:
            if User.objects.filter(cpf=form.cleaned_data['cpf']).exists():
                form.add_error('cpf','Já existe um usuário cadastrado com esse CPF. Procure a coordenação.')
            elif PreCadastroProfessor.objects.filter(cpf=form.cleaned_data['cpf'],status__in=['PENDENTE','EM_ANALISE']).exists():
                form.add_error('cpf','Já existe um pré-cadastro aguardando análise para este CPF.')
            else:
                cadastro=form.save()
                cadastro.atuacao_solicitada=atuacoes
                cadastro.disciplinas_solicitadas=', '.join(
                    DisciplinaCatalogo.objects.filter(pk__in=[x['disciplina'] for x in atuacoes]).values_list('nome',flat=True)
                )
                cadastro.turmas_solicitadas=sorted({tid for x in atuacoes for tid in x['turmas']})
                cadastro.save(update_fields=['atuacao_solicitada','disciplinas_solicitadas','turmas_solicitadas'])
                email_professor_evento(cadastro.email, 'Pré-cadastro recebido — Monitoramento GerEdu', f'''Olá, {cadastro.first_name}.

Recebemos seu cadastro para acesso ao Monitoramento do Diário Eletrônico do GerEdu.

Seu cadastro está pendente de validação pela coordenação. Você receberá outro e-mail quando houver atualização do status.

GerEdu — Monitoramento''')
                return render(request,'monitoramento_diario/pre_cadastro_sucesso.html')
    else:
        form=PreCadastroForm()
    disciplinas = list(DisciplinaCatalogo.objects.filter(ativa=True).order_by('nome').values('id','nome','etapas'))
    turmas = list(Turma.objects.order_by('-ano_letivo','etapa','ano_escolar','nome').values('id','etapa','ano_escolar','nome','turno','ano_letivo'))
    return render(request,'monitoramento_diario/pre_cadastro.html',{'form':form,'disciplinas_json':disciplinas,'turmas_json':turmas})

@login_required
def meu_painel(request):
    if coordenacao(request.user):
        return redirect('monitoramento_diario:painel')
    if request.user.perfil not in ('MONITORAMENTO','PROF'):
        return HttpResponseForbidden('Acesso restrito ao professor.')
    professor=professor_monitorado_usuario(request.user)
    if not professor:
        return render(request,'monitoramento_diario/sem_vinculo.html')
    batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
    registros=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,professor=professor) if batch else RegistroAtribuicaoMonitoramento.objects.none()
    inconsistencias=[(r, r.inconsistencias) for r in registros if r.inconsistencias]
    cadastro_vinculado=PreCadastroProfessor.objects.filter(professor=professor,status='APROVADO').order_by('-analisado_em','-criado_em').first()
    if request.method == 'POST' and request.POST.get('acao') == 'atualizar_foto':
        arquivo = request.FILES.get('foto')
        if not cadastro_vinculado:
            messages.error(request, 'O vínculo do seu pré-cadastro ainda não está disponível. Solicite apoio à coordenação.')
        elif not arquivo:
            messages.error(request, 'Selecione uma imagem antes de enviar.')
        elif arquivo.size > 5 * 1024 * 1024:
            messages.error(request, 'A imagem deve ter no máximo 5 MB.')
        elif arquivo.content_type not in ('image/jpeg', 'image/png', 'image/webp'):
            messages.error(request, 'Envie uma imagem JPG, PNG ou WEBP.')
        else:
            cadastro_vinculado.foto = arquivo
            cadastro_vinculado.save(update_fields=['foto'])
            messages.success(request, 'Foto do perfil atualizada. A foto anterior foi substituída.')
        return redirect('monitoramento_diario:meu_painel')
    matricula_cadastro=(cadastro_vinculado.matricula or '').strip() if cadastro_vinculado else ''
    matricula_importacao=(professor.matricula or '').strip()
    matricula_divergente=bool(cadastro_vinculado and matricula_importacao and matricula_cadastro and matricula_cadastro != matricula_importacao)
    matricula_nao_validada=bool(cadastro_vinculado and matricula_importacao and not matricula_cadastro)
    NotaProfessor.objects.filter(professor=professor,lida_em__isnull=True).update(lida_em=timezone.now())
    alertas_campos_qs=AlertaCampoDiario.objects.filter(professor=professor).order_by('-importado_em')
    alertas_campos_nao_lidos=alertas_campos_qs.filter(lida_em__isnull=True).count()
    # Agrega os totais no banco sem carregar todos os alertas para a memória.
    alertas_nivel={'URGENTE':0,'ATENCAO':0,'INFO':0}
    for item in alertas_campos_qs.values('nivel').annotate(total=Count('id')):
        alertas_nivel[item['nivel']]=item['total']
    flags_resumo={}
    for registro,flags in inconsistencias:
        for flag in flags:
            flags_resumo[flag]=flags_resumo.get(flag,0)+1
    total=registros.count()
    com_lancamento=registros.filter(teve_lancamento=True).count()
    sem_lancamento=registros.filter(teve_lancamento=False).count()
    vigentes_count=registros.filter(atribuicao_vigente=True).count()
    vigentes_sem_lancamento=registros.filter(atribuicao_vigente=True,teve_lancamento=False).count()
    importacao_csv_atual=ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
    linhas_csv_prof= LinhaMonitoramentoCSV.objects.filter(importacao=importacao_csv_atual,professor=professor) if importacao_csv_atual else LinhaMonitoramentoCSV.objects.none()
    total_alertas_csv=linhas_csv_prof.count()
    sem_registros_monitoramento=bool(batch and total==0)
    sem_alertas_csv=bool(importacao_csv_atual and total_alertas_csv==0)
    ano_atual=timezone.localdate().year
    atribuicoes_aulas=AtribuicaoDisciplinaTurma.objects.filter(
        professor=professor, ativa=True, turma__ano_letivo=ano_atual
    ).select_related('turma')
    for atribuicao in atribuicoes_aulas:
        PlanejamentoAulasProfessor.objects.update_or_create(
            professor=professor, ano=ano_atual, turma=str(atribuicao.turma),
            componente=atribuicao.componente,
            defaults={'aulas_semanais': atribuicao.aulas_semanais}
        )
    planos_aulas=list(PlanejamentoAulasProfessor.objects.filter(professor=professor,ano=ano_atual).prefetch_related('bimestres'))
    aulas_previstas_ano=sum(p.aulas_previstas_ano for p in planos_aulas)
    aulas_lancadas_ano=sum(p.aulas_lancadas_ano for p in planos_aulas)
    aulas_confirmadas_ano=sum(sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in p.bimestres.all() if r.status_conferencia=='APROVADO') for p in planos_aulas)
    pendencias_conferencia=sum(1 for p in planos_aulas for r in p.bimestres.all() if r.status_conferencia in ('ENVIADO','AJUSTE'))
    return render(request,'monitoramento_diario/meu_painel.html',{
        'professor':professor,'cadastro_vinculado':cadastro_vinculado,'registros':registros,'inconsistencias':inconsistencias,'batch':batch,
        'importacao_csv_atual':importacao_csv_atual,'total_alertas_csv':total_alertas_csv,
        'sem_registros_monitoramento':sem_registros_monitoramento,'sem_alertas_csv':sem_alertas_csv,
        'total_registros':total,'vigentes':vigentes_count,'sem_lancamento':sem_lancamento,
        'vigentes_sem_lancamento_count':vigentes_sem_lancamento,'com_lancamento_count':com_lancamento,
        'percentual_lancamento':round(com_lancamento*100/total) if total else None,
        'matricula_divergente':matricula_divergente,'matricula_nao_validada':matricula_nao_validada,
        'matricula_cadastro':matricula_cadastro,'score':score_consistencia(registros),
        'notas':NotaProfessor.objects.filter(professor=professor).select_related('enviada_por','registro'),
        'alertas_campos':alertas_campos_qs,'alertas_campos_nao_lidos':alertas_campos_nao_lidos,
        'alertas_nivel':alertas_nivel,'flags_resumo':sorted(flags_resumo.items(),key=lambda item:(-item[1],item[0])),
        'total_pontos_atencao':sum(len(flags) for _,flags in inconsistencias),
        'aulas_previstas_ano':aulas_previstas_ano,'aulas_lancadas_ano':aulas_lancadas_ano,
        'aulas_confirmadas_ano':aulas_confirmadas_ano,'pendencias_conferencia':pendencias_conferencia,
        'percentual_aulas_lancadas':round(aulas_lancadas_ano*100/aulas_previstas_ano,1) if aulas_previstas_ano else 0,
        'percentual_aulas_confirmadas':round(aulas_confirmadas_ano*100/aulas_previstas_ano,1) if aulas_previstas_ano else 0,
    })

@login_required
def painel_legado(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
    registros=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch) if batch else RegistroAtribuicaoMonitoramento.objects.none()
    # Inclui também professores vinculados a pré-cadastros aprovados cuja
    # matrícula ainda não aparece na importação atual. Esses casos devem ficar
    # visíveis para a coordenação como monitoramento sem registros/sem alertas,
    # e não desaparecer da lista por terem recebido uma matrícula válida.
    vinculados_aprovados=Q(pre_cadastros__status='APROVADO')
    if batch:
        professores=ProfessorMonitorado.objects.filter(
            Q(importacao_atual=batch)|Q(matricula__isnull=True)|vinculados_aprovados
        ).annotate(total_atribuicoes=Count('atribuicoes',filter=Q(atribuicoes__importacao=batch),distinct=True)).distinct()
    else:
        professores=ProfessorMonitorado.objects.filter(
            Q(matricula__isnull=True)|vinculados_aprovados
        ).annotate(total_atribuicoes=Count('atribuicoes')).distinct()
    q=request.GET.get('q','').strip()
    turma=request.GET.get('turma','').strip()
    turno=request.GET.get('turno','').strip()
    componente=request.GET.get('componente','').strip()
    status=request.GET.get('status','').strip()
    if q: registros=registros.filter(Q(professor__nome__icontains=q)|Q(professor__matricula__icontains=q))
    if turma: registros=registros.filter(turma__icontains=turma)
    if turno: registros=registros.filter(turno__icontains=turno)
    if componente: registros=registros.filter(componente__icontains=componente)
    if status=='vigente': registros=registros.filter(atribuicao_vigente=True)
    elif status=='sem_lancamento': registros=registros.filter(teve_lancamento=False)
    elif status=='com_alerta':
        registros=registros.annotate(ultima_data_lancamento=TruncDate('data_ultimo_lancamento')).filter(Q(atribuicao_vigente=True,teve_lancamento=False)|Q(teve_lancamento=True,data_ultimo_lancamento__isnull=True)|Q(teve_lancamento=True,data_ultima_aula__isnull=True)|Q(atribuicao_vigente=True,data_ultima_aula__isnull=True)|Q(teve_lancamento=False,quantidade_aulas__gt=0)|Q(ultima_data_lancamento__lt=F('data_ultima_aula'))|Q(quantidade_aulas__lt=0)|Q(carga_horaria_prevista__lt=0))
    professores_filtrados=professores
    if q: professores_filtrados=professores_filtrados.filter(Q(nome__icontains=q)|Q(matricula__icontains=q))
    total_professores=batch.total_professores if batch else 0
    # Evita uma consulta por professor (N+1) no painel: carrega os registros
    # da importação atual em uma consulta e agrupa em memória para calcular scores.
    registros_por_professor={}
    if batch:
        for reg in RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor'):
            registros_por_professor.setdefault(reg.professor_id,[]).append(reg)
    professores_resumo=[]
    for prof in professores_filtrados:
        regs_prof=registros_por_professor.get(prof.id,[])
        professores_resumo.append((prof,score_consistencia(regs_prof)))
    total_atribuicoes=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).count() if batch else 0
    vigente=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,atribuicao_vigente=True).count() if batch else 0
    sem_lancamento=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,teve_lancamento=False).count() if batch else 0
    registros_filtrados=list(registros.select_related('professor'))
    inconsistencias_count=sum(len(r.inconsistencias) for r in registros_filtrados)
    paginator=Paginator(registros_filtrados,25)
    pagina=paginator.get_page(request.GET.get('page'))
    registros_lista=list(pagina.object_list)
    turmas=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).values_list('turma',flat=True).distinct().order_by('turma') if batch else []
    turnos=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).values_list('turno',flat=True).distinct().order_by('turno') if batch else []
    componentes=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).values_list('componente',flat=True).distinct().order_by('componente') if batch else []
    # Classificação de acompanhamento para a coordenação: filtro e ordenação por prioridade.
    situacao_professor=request.GET.get('situacao_professor','').strip()
    resumo_filtrado=[]
    situacao_counts={'critico':0,'atencao':0,'bom':0,'excelente':0,'sem_dados':0}
    for prof,scorep in professores_resumo:
        valor=scorep.get('score')
        categoria='sem_dados' if valor is None else 'critico' if valor<50 else 'atencao' if valor<75 else 'bom' if valor<90 else 'excelente'
        situacao_counts[categoria]+=1
        if not situacao_professor or situacao_professor==categoria:
            resumo_filtrado.append((prof,scorep))
    if situacao_professor in ('critico','atencao'):
        resumo_filtrado.sort(key=lambda item:(item[1].get('score') if item[1].get('score') is not None else 101,item[0].nome.lower()))
    else:
        resumo_filtrado.sort(key=lambda item:item[0].nome.lower())

    # Fila acionável: cada inconsistência individual recebe o status de acompanhamento
    # já existente; itens ainda sem registro são tratados como PENDENTE, sem criar
    # acompanhamento automaticamente durante a visualização.
    fila=[]
    status_fila_counts={status:0 for status,_ in AcompanhamentoInconsistencia.STATUS}
    if batch:
        registros_fila=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor').prefetch_related('acompanhamentos')
        for reg in registros_fila:
            acompanhamentos_por_tipo={a.tipo:a for a in reg.acompanhamentos.all()}
            for flag in reg.inconsistencias:
                acomp=acompanhamentos_por_tipo.get(flag)
                status_acomp=acomp.status if acomp else 'PENDENTE'
                status_fila_counts[status_acomp]=status_fila_counts.get(status_acomp,0)+1
                fila.append({'registro':reg,'tipo':flag,'acompanhamento':acomp,'status':status_acomp})
    fila_status=request.GET.get('fila_status','').strip()
    fila_q=request.GET.get('fila_q','').strip()
    if fila_status and fila_status in status_fila_counts:
        fila=[item for item in fila if item['status']==fila_status]
    if fila_q:
        fila=[item for item in fila if fila_q.lower() in item['registro'].professor.nome.lower() or fila_q.lower() in item['registro'].turma_completa.lower() or fila_q.lower() in item['registro'].componente.lower()]
    ordem_status={'PENDENTE':0,'COMUNICADO':1,'EM_CORRECAO':2,'RESOLVIDO':3,'JUSTIFICADO':4}
    fila.sort(key=lambda item:(ordem_status.get(item['status'],9),item['registro'].professor.nome.lower(),item['registro'].turma_completa,item['registro'].componente))
    fila_pagina=Paginator(fila,30).get_page(request.GET.get('fila_page'))
    return render(request,'monitoramento_diario/painel.html',{
        'batch':batch,'professores':professores_filtrados,'professores_resumo':resumo_filtrado,
        'registros':registros_lista,'pagina':pagina,'total_professores':total_professores,
        'matriculas_pendentes':professores_filtrados.filter(matricula__isnull=True).count(),
        'total_atribuicoes':total_atribuicoes,'vigente':vigente,'sem_lancamento':sem_lancamento,
        'vigentes_sem_lancamento':RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,atribuicao_vigente=True,teve_lancamento=False).count() if batch else 0,
        'com_lancamento':RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,teve_lancamento=True).count() if batch else 0,
        'percentual_com_lancamento':round((RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,teve_lancamento=True).count()*100/total_atribuicoes)) if total_atribuicoes else 0,
        'inconsistencias_count':inconsistencias_count,'q':q,'turma_selecionada':turma,'turno_selecionado':turno,
        'componente_selecionado':componente,'status_selecionado':status,'turmas':turmas,'turnos':turnos,'componentes':componentes,
        'situacao_professor':situacao_professor,'situacao_counts':situacao_counts,
        'fila_acompanhamento':fila_pagina.object_list,'fila_pagina':fila_pagina,
        'fila_status':fila_status,'fila_q':fila_q,'status_fila_counts':status_fila_counts,
        'status_fila_choices':AcompanhamentoInconsistencia.STATUS,
    })

@login_required

def painel(request):
    """
    Painel operacional refeito com consultas diretas e independentes dos templates antigos.
    Mantém a fonte oficial de cada módulo e não altera os registros importados.
    """
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')

    ano_atual = timezone.localdate().year
    try:
        ano = int(request.GET.get('ano') or ano_atual)
    except (TypeError, ValueError):
        ano = ano_atual
    try:
        bimestre = int(request.GET.get('bimestre') or 0)
    except (TypeError, ValueError):
        bimestre = 0
    if bimestre not in (0, 1, 2, 3, 4):
        bimestre = 0

    importacao = ImportacaoMonitoramento.objects.filter(atual=True).order_by('-importado_em').first()
    if importacao is None:
        importacao = ImportacaoMonitoramento.objects.order_by('-importado_em').first()

    registros = RegistroAtribuicaoMonitoramento.objects.none()
    if importacao:
        registros = RegistroAtribuicaoMonitoramento.objects.filter(importacao=importacao)
    q = request.GET.get('q', '').strip()
    filtro_turma = request.GET.get('turma', '').strip()
    filtro_disciplina = request.GET.get('disciplina', '').strip()
    if q:
        registros = registros.filter(Q(professor__nome__icontains=q) | Q(professor__matricula__icontains=q))
    if filtro_turma:
        registros = registros.filter(turma__icontains=filtro_turma)
    if filtro_disciplina:
        registros = registros.filter(componente__icontains=filtro_disciplina)

    csv_importacao = ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
    csv_linhas = LinhaMonitoramentoCSV.objects.filter(importacao=csv_importacao) if csv_importacao else LinhaMonitoramentoCSV.objects.none()
    if q:
        csv_linhas = csv_linhas.filter(Q(professor_nome__icontains=q) | Q(professor__nome__icontains=q) | Q(professor__matricula__icontains=q))
    if filtro_turma:
        csv_linhas = csv_linhas.filter(turma__icontains=filtro_turma)
    if filtro_disciplina:
        csv_linhas = csv_linhas.filter(componente__icontains=filtro_disciplina)

    planejamentos = PlanejamentoAulasProfessor.objects.filter(ano=ano).select_related('professor')
    bimestres_qs = RegistroAulasBimestre.objects.filter(planejamento__ano=ano)
    if bimestre:
        bimestres_qs = bimestres_qs.filter(bimestre=bimestre)
    atribuicoes_oficiais = AtribuicaoDisciplinaTurma.objects.filter(ativa=True, turma__ano_letivo=ano)

    total_professores = ProfessorMonitorado.objects.count()
    total_atribuicoes = registros.count()
    total_vigentes = registros.filter(atribuicao_vigente=True).count()
    total_com_lancamento = registros.filter(teve_lancamento=True).count()
    total_sem_lancamento = registros.filter(atribuicao_vigente=True, teve_lancamento=False).count()
    total_alertas_csv = csv_linhas.filter(Q(nivel_alerta='URGENTE') | Q(nivel_alerta='ATENCAO')).count()
    total_nao_vinculados = csv_linhas.filter(status_vinculo='NAO_VINCULADO').count()
    total_ambiguos = csv_linhas.filter(status_vinculo='AMBIGUO').count()

    total_planejamentos = planejamentos.count()
    total_enviados = bimestres_qs.filter(status_conferencia='ENVIADO').count()
    total_ajustes = bimestres_qs.filter(status_conferencia='AJUSTE').count()
    total_aprovados = bimestres_qs.filter(status_conferencia='APROVADO').count()
    total_rascunhos = bimestres_qs.filter(status_conferencia='RASCUNHO').count()

    pendencias = list(
        registros.filter(atribuicao_vigente=True, teve_lancamento=False)
        .select_related('professor').order_by('professor__nome', 'turma', 'componente')[:30]
    )
    linhas = registros.select_related('professor').order_by('professor__nome', 'turma', 'componente')[:100]

    # Resumo consolidado por professor: atribuições, lançamentos, alertas CSV
    # e conferência bimestral. As fontes permanecem separadas e identificadas.
    resumo_professores = {}
    registros_prof = registros.select_related('professor').order_by('professor__nome', 'turma', 'componente')
    for reg in registros_prof:
        pid = reg.professor_id
        item = resumo_professores.setdefault(pid, {
            'professor': reg.professor, 'atribuicoes': 0, 'vigentes': 0,
            'com_lancamento': 0, 'sem_lancamento': 0, 'inconsistencias': 0,
            'turmas': set(), 'disciplinas': set(), 'ultimo_lancamento': None,
            'aulas_registradas': 0,
        })
        item['atribuicoes'] += 1
        item['vigentes'] += int(reg.atribuicao_vigente)
        item['com_lancamento'] += int(reg.teve_lancamento)
        item['sem_lancamento'] += int(reg.atribuicao_vigente and not reg.teve_lancamento)
        item['inconsistencias'] += len(reg.inconsistencias)
        item['turmas'].add(reg.turma_completa)
        item['disciplinas'].add(reg.componente)
        item['aulas_registradas'] += int(reg.quantidade_aulas or 0)
        if reg.data_ultimo_lancamento and (item['ultimo_lancamento'] is None or reg.data_ultimo_lancamento > item['ultimo_lancamento']):
            item['ultimo_lancamento'] = reg.data_ultimo_lancamento

    csv_por_professor = {}
    for row in csv_linhas.select_related('professor'):
        if not row.professor_id:
            continue
        item = csv_por_professor.setdefault(row.professor_id, {
            'linhas_csv': 0, 'alertas_csv': 0, 'urgentes_csv': 0,
            'atencao_csv': 0, 'dias_sem_lancamento_max': None,
        })
        item['linhas_csv'] += 1
        item['alertas_csv'] += row.alertas_gerados
        item['urgentes_csv'] += int(row.nivel_alerta == 'URGENTE')
        item['atencao_csv'] += int(row.nivel_alerta == 'ATENCAO')
        if row.dias_sem_lancamento is not None:
            atual = item['dias_sem_lancamento_max']
            item['dias_sem_lancamento_max'] = row.dias_sem_lancamento if atual is None else max(atual, row.dias_sem_lancamento)
        if row.professor_id not in resumo_professores:
            resumo_professores[row.professor_id] = {
                'professor': row.professor, 'atribuicoes': 0, 'vigentes': 0,
                'com_lancamento': 0, 'sem_lancamento': 0, 'inconsistencias': 0,
                'turmas': set(), 'disciplinas': set(), 'ultimo_lancamento': None,
                'aulas_registradas': 0,
            }

    planos_prof = PlanejamentoAulasProfessor.objects.filter(ano=ano).select_related('professor').prefetch_related('bimestres')
    if q:
        planos_prof = planos_prof.filter(Q(professor__nome__icontains=q) | Q(professor__matricula__icontains=q))
    planos_por_prof = {}
    for plano in planos_prof:
        info = planos_por_prof.setdefault(plano.professor_id, {'planos': 0, 'previstas': 0, 'lancadas': 0, 'bimestres': {b: {'previstas': 0, 'lancadas': 0, 'status': {}} for b in range(1,5)}})
        info['planos'] += 1
        info['previstas'] += plano.aulas_previstas_ano
        for b in range(1,5):
            info['bimestres'][b]['previstas'] += plano.aulas_previstas_bimestre
        for reg_bim in plano.bimestres.all():
            info['lancadas'] += reg_bim.aulas_lancadas + reg_bim.aulas_ajuste_coordenacao
            info['bimestres'][reg_bim.bimestre]['lancadas'] += reg_bim.aulas_lancadas + reg_bim.aulas_ajuste_coordenacao
            status = reg_bim.status_conferencia
            info['bimestres'][reg_bim.bimestre]['status'][status] = info['bimestres'][reg_bim.bimestre]['status'].get(status, 0) + 1

    professores_monitoramento = []
    for pid, item in resumo_professores.items():
        item.update(csv_por_professor.get(pid, {'linhas_csv': 0, 'alertas_csv': 0, 'urgentes_csv': 0, 'atencao_csv': 0, 'dias_sem_lancamento_max': None}))
        plano = planos_por_prof.get(pid, {'planos': 0, 'previstas': 0, 'lancadas': 0, 'bimestres': {b: {'previstas': 0, 'lancadas': 0, 'status': {}} for b in range(1,5)}})
        item.update(plano)
        item['percentual_lancamento'] = round(item['com_lancamento'] * 100 / item['atribuicoes']) if item['atribuicoes'] else None
        item['percentual_planejamento'] = round(item['lancadas'] * 100 / item['previstas']) if item['previstas'] else None
        item['turmas_lista'] = sorted(item['turmas'])
        item['disciplinas_lista'] = sorted(item['disciplinas'])
        item['status_geral'] = ('Precisa de atenção' if item['sem_lancamento'] or item['inconsistencias'] or item['urgentes_csv'] else 'Em acompanhamento' if item['planos'] and item['percentual_planejamento'] is not None and item['percentual_planejamento'] < 85 else 'Sem pendências identificadas' if item['atribuicoes'] or item['linhas_csv'] else 'Sem dados')
        professores_monitoramento.append(item)
    professores_monitoramento.sort(key=lambda x: (0 if x['status_geral'] == 'Precisa de atenção' else 1, x['professor'].nome.lower()))

    turmas = (RegistroAtribuicaoMonitoramento.objects.filter(importacao=importacao)
              .values_list('turma', flat=True).distinct().order_by('turma')) if importacao else []
    disciplinas = (RegistroAtribuicaoMonitoramento.objects.filter(importacao=importacao)
                   .values_list('componente', flat=True).distinct().order_by('componente')) if importacao else []

    context = {
        'ano_filtro': ano, 'bimestre_filtro': bimestre, 'q': q,
        'turma_filtro': filtro_turma, 'disciplina_filtro': filtro_disciplina,
        'importacao': importacao, 'csv_importacao': csv_importacao,
        'total_professores': total_professores, 'total_atribuicoes': total_atribuicoes,
        'total_vigentes': total_vigentes, 'total_com_lancamento': total_com_lancamento,
        'total_sem_lancamento': total_sem_lancamento, 'total_alertas_csv': total_alertas_csv,
        'total_nao_vinculados': total_nao_vinculados, 'total_ambiguos': total_ambiguos,
        'total_planejamentos': total_planejamentos, 'total_enviados': total_enviados,
        'total_ajustes': total_ajustes, 'total_aprovados': total_aprovados,
        'total_rascunhos': total_rascunhos, 'total_atribuicoes_oficiais': atribuicoes_oficiais.count(),
        'pendencias': pendencias, 'linhas': linhas, 'turmas': turmas, 'disciplinas': disciplinas,
        'professores_monitoramento': professores_monitoramento,
        'total_professores_monitorados': len(professores_monitoramento),
        'percentual_lancamento': round(total_com_lancamento * 100 / total_atribuicoes) if total_atribuicoes else 0,
        'anos_disponiveis': list(range(max(2024, ano_atual - 2), ano_atual + 2)),
    }
    return render(request, 'monitoramento_diario/dashboard_operacional.html', context)


def relatorios_monitoramento(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
    csv_batch=ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
    regs=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor') if batch else RegistroAtribuicaoMonitoramento.objects.none()
    csv_rows=LinhaMonitoramentoCSV.objects.filter(importacao=csv_batch).select_related('professor') if csv_batch else LinhaMonitoramentoCSV.objects.none()
    por_prof={}
    for r in regs:
        data=por_prof.setdefault(r.professor_id,{'professor':r.professor,'atribuicoes':0,'vigentes':0,'com_lancamento':0,'sem_lancamento_vigente':0,'inconsistencias':0,'turmas':set(),'componentes':set()})
        data['atribuicoes']+=1; data['vigentes']+=int(r.atribuicao_vigente); data['com_lancamento']+=int(r.teve_lancamento)
        data['sem_lancamento_vigente']+=int(r.atribuicao_vigente and not r.teve_lancamento); data['inconsistencias']+=len(r.inconsistencias)
        data['turmas'].add(r.turma_completa); data['componentes'].add(r.componente)
    csv_por_prof={}
    for row in csv_rows:
        key=row.professor_id or ('nome:'+row.professor_nome.strip().casefold())
        csv_por_prof.setdefault(key,{'linhas':0,'alertas':0,'urgentes':0,'atencao':0,'nao_vinculados':0,'ambiguos':0})
        d=csv_por_prof[key]; d['linhas']+=1; d['alertas']+=row.alertas_gerados
        d['urgentes']+=int(row.nivel_alerta=='URGENTE'); d['atencao']+=int(row.nivel_alerta=='ATENCAO')
        d['nao_vinculados']+=int(row.status_vinculo=='NAO_VINCULADO'); d['ambiguos']+=int(row.status_vinculo=='AMBIGUO')
    # União das pessoas que aparecem em qualquer fonte; professores vinculados
    # apenas ao CSV também aparecem no cruzamento, com atribuições zeradas.
    for pid,cd in csv_por_prof.items():
        if isinstance(pid,int) and pid not in por_prof:
            prof=ProfessorMonitorado.objects.filter(pk=pid).first()
            if prof:
                por_prof[pid]={'professor':prof,'atribuicoes':0,'vigentes':0,'com_lancamento':0,'sem_lancamento_vigente':0,'inconsistencias':0,'turmas':set(),'componentes':set()}
    cruzamento=[]
    for pid,d in por_prof.items():
        cd=csv_por_prof.get(pid,{'linhas':0,'alertas':0,'urgentes':0,'atencao':0,'nao_vinculados':0,'ambiguos':0})
        d.update(cd)
        d['status_cruzamento']='Com pendências em ambos os relatórios' if d['inconsistencias'] and d['alertas'] else 'Pendências no monitoramento de atribuições' if d['inconsistencias'] else 'Pendências no CSV de alertas' if d['alertas'] else 'Sem pendências listadas nas fontes atuais'
        cruzamento.append(d)
    cruzamento.sort(key=lambda x:(-x['inconsistencias']-x['alertas'],x['professor'].nome.lower()))
    pre_cadastros=PreCadastroProfessor.objects.all()
    cad_counts={status:pre_cadastros.filter(status=status).count() for status,_ in PreCadastroProfessor.STATUS}
    context={'batch':batch,'csv_batch':csv_batch,'cruzamento':cruzamento,'cad_counts':cad_counts,
             'total_professores_cruzados':len(cruzamento),'total_com_pendencias':sum(1 for x in cruzamento if x['inconsistencias'] or x['alertas']),
             'total_sem_pendencias_listadas':sum(1 for x in cruzamento if not x['inconsistencias'] and not x['alertas']),
             'total_inconsistencias':sum(x['inconsistencias'] for x in cruzamento),'total_alertas_csv':sum(x.alertas_gerados for x in csv_rows),
             'total_cadastros':pre_cadastros.count(),'csv_linhas_nao_vinculadas':csv_rows.filter(status_vinculo='NAO_VINCULADO').count(),
             'csv_linhas_ambiguas':csv_rows.filter(status_vinculo='AMBIGUO').count()}
    return render(request,'monitoramento_diario/relatorios_monitoramento.html',context)

@login_required
def exportar_relatorio_monitoramento(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    import csv
    from django.http import HttpResponse
    tipo=request.GET.get('tipo','cruzamento')
    response=HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition']=f'attachment; filename="geredu_relatorio_{tipo}.csv"'
    w=csv.writer(response,delimiter=';')
    if tipo=='cadastros':
        w.writerow(['Nome','Matrícula','CPF','E-mail','Telefone','Status','Professor vinculado','Criado em','Analisado em','Observação'])
        for c in PreCadastroProfessor.objects.select_related('professor','analisado_por'):
            w.writerow([f'{c.first_name} {c.last_name}',c.matricula,c.cpf,c.email,c.telefone,c.get_status_display(),c.professor.nome if c.professor else '',c.criado_em,c.analisado_em,c.observacao])
    elif tipo=='pendencias':
        w.writerow(['Professor','Matrícula','Turma','Turno','Componente','Atribuição vigente','Teve lançamento','Última aula','Último lançamento','Quantidade aulas','Inconsistências'])
        batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
        for r in RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor') if batch else []:
            if r.inconsistencias:
                w.writerow([r.professor.nome,r.professor.matricula,r.turma_completa,r.turno,r.componente,r.atribuicao_vigente,r.teve_lancamento,r.data_ultima_aula,r.data_ultimo_lancamento,r.quantidade_aulas,' | '.join(r.inconsistencias)])
    elif tipo=='atribuicoes':
        w.writerow(['Professor','Matrícula','Turma','Turno','Componente','Início','Fim','Vigente','Teve lançamento','Última aula','Último lançamento','Quantidade aulas','Inconsistências'])
        batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
        for r in RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor') if batch else []:
            w.writerow([r.professor.nome,r.professor.matricula,r.turma_completa,r.turno,r.componente,r.inicio_atribuicao,r.final_atribuicao,r.atribuicao_vigente,r.teve_lancamento,r.data_ultima_aula,r.data_ultimo_lancamento,r.quantidade_aulas,' | '.join(r.inconsistencias)])
    else:
        w.writerow(['Professor','Matrícula','Atribuições','Vigentes','Com lançamento','Vigentes sem lançamento','Inconsistências monitoramento','Linhas CSV pendência','Alertas CSV','Urgentes CSV','Atenção CSV','Status cruzamento'])
        batch=ImportacaoMonitoramento.objects.filter(atual=True).first(); csv_batch=ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
        rows=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor') if batch else []
        agg={}
        for r in rows:
            d=agg.setdefault(r.professor_id,{'p':r.professor,'atr':0,'vig':0,'com':0,'semvig':0,'inc':0})
            d['atr']+=1; d['vig']+=int(r.atribuicao_vigente); d['com']+=int(r.teve_lancamento); d['semvig']+=int(r.atribuicao_vigente and not r.teve_lancamento); d['inc']+=len(r.inconsistencias)
        csvagg={}
        if csv_batch:
            for x in LinhaMonitoramentoCSV.objects.filter(importacao=csv_batch):
                if not x.professor_id: continue
                d=csvagg.setdefault(x.professor_id,{'linhas':0,'alertas':0,'urg':0,'aten':0})
                d['linhas']+=1; d['alertas']+=x.alertas_gerados; d['urg']+=int(x.nivel_alerta=='URGENTE'); d['aten']+=int(x.nivel_alerta=='ATENCAO')
        for pid,c in csvagg.items():
            if pid not in agg:
                p_obj=ProfessorMonitorado.objects.filter(pk=pid).first()
                if p_obj: agg[pid]={'p':p_obj,'atr':0,'vig':0,'com':0,'semvig':0,'inc':0}
        for pid,d in agg.items():
            c=csvagg.get(pid,{'linhas':0,'alertas':0,'urg':0,'aten':0}); inc=d['inc']; al=c['alertas']
            status='Pendências em ambos' if inc and al else 'Monitoramento de atribuições' if inc else 'CSV de alertas' if al else 'Sem pendências listadas nas fontes atuais'
            w.writerow([d['p'].nome,d['p'].matricula,d['atr'],d['vig'],d['com'],d['semvig'],inc,c['linhas'],al,c['urg'],c['aten'],status])
    return response

@login_required
def professor_detalhe(request, pk):
    professor=get_object_or_404(ProfessorMonitorado,pk=pk)
    if request.user.perfil=='MONITORAMENTO':
        if getattr(request.user,'monitoramento_professor',None)!=professor: return HttpResponseForbidden('Você só pode consultar seus próprios registros.')
    elif not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    if request.method=='POST' and coordenacao(request.user):
        titulo=request.POST.get('titulo','Orientação da coordenação').strip() or 'Orientação da coordenação'
        mensagem=request.POST.get('mensagem','').strip()
        if mensagem:
            nota=NotaProfessor.objects.create(professor=professor,titulo=titulo,mensagem=mensagem,enviada_por=request.user)
            registro_id=request.POST.get('registro_id')
            if registro_id:
                nota.registro=RegistroAtribuicaoMonitoramento.objects.filter(pk=registro_id,professor=professor,importacao__atual=True).first(); nota.save(update_fields=['registro'])
            if request.POST.get('enviar_email') and professor.usuario and professor.usuario.email:
                try:
                    login_url=request.build_absolute_uri('/')
                    enviado=send_mail(titulo, f'{mensagem}\n\nAcesse o GerEdu: {login_url}\n\nCoordenação — GerEdu', settings.DEFAULT_FROM_EMAIL or None, [professor.usuario.email], fail_silently=False)
                    nota.email_enviado=bool(enviado); nota.save(update_fields=['email_enviado'])
                    messages.success(request,'Nota registrada no painel do professor e e-mail enviado.' if enviado else 'Nota registrada. O envio do e-mail não foi confirmado.')
                except Exception:
                    messages.warning(request,'Nota registrada no painel do professor, mas o envio de e-mail falhou. Verifique SMTP.')
            else: messages.success(request,'Nota/orientação enviada ao painel do professor.')
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                ano_ajax = request.GET.get('ano') or timezone.localdate().year
                planos_ajax = PlanejamentoAulasProfessor.objects.filter(professor=professor, ano=ano_ajax).select_related('professor').prefetch_related('bimestres').order_by('turma','componente')
                detalhado_ajax = []
                for plano_ajax in planos_ajax:
                    regs_ajax = {r.bimestre: r for r in plano_ajax.bimestres.all()}
                    blocos_ajax = []
                    for numero_ajax in range(1, 5):
                        reg_ajax = regs_ajax.get(numero_ajax)
                        blocos_ajax.append({'numero': numero_ajax, 'status': reg_ajax.get_status_conferencia_display() if reg_ajax else 'Não iniciado'})
                    detalhado_ajax.append({'plano': plano_ajax, 'previstas_ano': plano_ajax.aulas_previstas_ano, 'lancadas_ano': plano_ajax.aulas_lancadas_ano, 'percentual_ano': plano_ajax.percentual_ano, 'bimestres': blocos_ajax})
                contexto_ajax = {
                    'professor': professor, 'ano_consulta': ano_ajax, 'planejamento_detalhado': detalhado_ajax,
                    'total_previstas_prof': sum(x['previstas_ano'] for x in detalhado_ajax),
                    'total_lancadas_prof': sum(x['lancadas_ano'] for x in detalhado_ajax),
                    'score': score_consistencia(RegistroAtribuicaoMonitoramento.objects.filter(importacao=ImportacaoMonitoramento.objects.filter(atual=True).first(), professor=professor)),
                    'notas': NotaProfessor.objects.filter(professor=professor).select_related('enviada_por'),
                }
                return render(request, 'monitoramento_diario/partials/professor_ficha_preview.html', contexto_ajax)
            return redirect('monitoramento_diario:professor_detalhe',pk=professor.pk)
        messages.error(request,'Digite a mensagem da orientação.')
    batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
    registros=RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch,professor=professor) if batch else RegistroAtribuicaoMonitoramento.objects.none()
    cadastro_vinculado=PreCadastroProfessor.objects.filter(professor=professor,status='APROVADO').order_by('-analisado_em','-criado_em').first()
    matricula_cadastro=(cadastro_vinculado.matricula or '').strip() if cadastro_vinculado else ''
    matricula_importacao=(professor.matricula or '').strip()
    matricula_divergente=bool(cadastro_vinculado and matricula_importacao and matricula_cadastro != matricula_importacao)
    matricula_nao_validada=bool(cadastro_vinculado and matricula_importacao and not matricula_cadastro)
    itens=[]
    total_alertas=0
    importacao_csv_atual=ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
    registros_csv_professor=(LinhaMonitoramentoCSV.objects.filter(professor=professor, importacao=importacao_csv_atual).order_by('turno','turma','componente') if importacao_csv_atual else LinhaMonitoramentoCSV.objects.none())
    alertas_csv_professor=AlertaCampoDiario.objects.filter(professor=professor).order_by('-importado_em')
    for r in registros:
        detalhes=[]
        for flag in r.inconsistencias:
            acompanhamento=AcompanhamentoInconsistencia.objects.filter(registro=r,tipo=flag).prefetch_related('historico').first()
            detalhes.append((flag,acompanhamento))
        total_alertas+=len(detalhes)
        itens.append((r,detalhes))
    ano_consulta = int(request.GET.get('ano') or timezone.localdate().year)
    planos_professor = (PlanejamentoAulasProfessor.objects.filter(professor=professor, ano=ano_consulta)
        .select_related('professor').prefetch_related('bimestres').order_by('turma','componente'))
    planejamento_detalhado = []
    totais_bimestres = {b: {'previstas': 0, 'lancadas': 0, 'enviados': 0, 'ajustes': 0, 'aprovados': 0, 'rascunhos': 0} for b in range(1,5)}
    for plano in planos_professor:
        regs_bim = {r.bimestre: r for r in plano.bimestres.all()}
        blocos = []
        for b in range(1,5):
            reg_bim = regs_bim.get(b)
            previsto = plano.aulas_previstas_bimestre
            lancado = (reg_bim.aulas_lancadas + reg_bim.aulas_ajuste_coordenacao) if reg_bim else 0
            status = reg_bim.status_conferencia if reg_bim else 'NAO_INICIADO'
            totais_bimestres[b]['previstas'] += previsto
            totais_bimestres[b]['lancadas'] += lancado
            if status == 'ENVIADO': totais_bimestres[b]['enviados'] += 1
            elif status == 'AJUSTE': totais_bimestres[b]['ajustes'] += 1
            elif status == 'APROVADO': totais_bimestres[b]['aprovados'] += 1
            elif status == 'RASCUNHO': totais_bimestres[b]['rascunhos'] += 1
            blocos.append({'numero': b, 'previstas': previsto, 'lancadas': lancado, 'percentual': round(lancado * 100 / previsto, 1) if previsto else 0, 'status': status, 'registro': reg_bim})
        planejamento_detalhado.append({'plano': plano, 'bimestres': blocos, 'previstas_ano': plano.aulas_previstas_ano, 'lancadas_ano': plano.aulas_lancadas_ano, 'percentual_ano': plano.percentual_ano})
    contexto_professor = {'professor':professor,'registros':registros,'itens':itens,'batch':batch,'modo_professor':request.user.perfil=='MONITORAMENTO','vigentes_count':registros.filter(atribuicao_vigente=True).count(),'sem_lancamento_count':registros.filter(teve_lancamento=False).count(),'vigentes_sem_lancamento_count':registros.filter(atribuicao_vigente=True,teve_lancamento=False).count(),'com_lancamento_count':registros.filter(teve_lancamento=True).count(),'percentual_lancamento':round(registros.filter(teve_lancamento=True).count()*100/registros.count()) if registros.count() else None,'total_alertas':total_alertas,'matricula_divergente':matricula_divergente,'matricula_nao_validada':matricula_nao_validada,'matricula_cadastro':matricula_cadastro,'score':score_consistencia(registros),'notas':NotaProfessor.objects.filter(professor=professor).select_related('enviada_por'),'importacao_csv_atual':importacao_csv_atual,'registros_csv_professor':registros_csv_professor,'alertas_csv_professor':alertas_csv_professor,'planejamento_detalhado':planejamento_detalhado,'totais_bimestres':totais_bimestres,'ano_consulta':ano_consulta}
    contexto_professor['total_previstas_prof'] = sum(x['previstas_ano'] for x in planejamento_detalhado)
    contexto_professor['total_lancadas_prof'] = sum(x['lancadas_ano'] for x in planejamento_detalhado)
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return render(request, 'monitoramento_diario/partials/professor_ficha_preview.html', contexto_professor)
    return render(request, 'monitoramento_diario/professor_detalhe.html', contexto_professor)

@login_required
def importar(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    if request.method=='POST':
        form=ImportarMonitoramentoForm(request.POST,request.FILES)
        if form.is_valid():
            upload=form.cleaned_data['arquivo']
            tmp=None
            try:
                with tempfile.NamedTemporaryFile(delete=False,suffix='.xlsx') as f:
                    for chunk in upload.chunks(): f.write(chunk)
                    tmp=f.name
                batch=importar_planilha(tmp,upload.name,request.user,form.cleaned_data.get('observacao',''))
                messages.success(request,f'Importação concluída: {batch.total_registros} registros e {batch.total_professores} professores. A versão anterior foi preservada no histórico.')
                return redirect('monitoramento_diario:painel')
            except Exception as exc:
                messages.error(request,f'Importação não concluída. Nenhum arquivo anterior foi removido. Detalhe: {exc}')
            finally:
                if tmp and os.path.exists(tmp): os.unlink(tmp)
    else: form=ImportarMonitoramentoForm()
    return render(request,'monitoramento_diario/importar.html',{'form':form,'historico':ImportacaoMonitoramento.objects.all()[:12]})

@login_required
def pre_cadastros(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    # Exibe uma ficha por professor vinculado, mantendo os registros históricos no banco.
    # Pré-cadastros ainda sem vínculo permanecem individualmente visíveis.
    todos=list(PreCadastroProfessor.objects.select_related('professor','professor__usuario').all())
    cadastros=[]; vistos=set()
    for item in todos:
        if item.professor_id:
            if item.professor_id in vistos: continue
            vistos.add(item.professor_id)
        cadastros.append(item)
    from turmas.models import Turma
    disciplinas_map={d.pk:d.nome for d in DisciplinaCatalogo.objects.all()}
    turmas_map={t.pk:str(t) for t in Turma.objects.all()}
    for item in cadastros:
        resumo=[]
        for rel in (item.atuacao_solicitada or []):
            try:
                nome=disciplinas_map.get(int(rel.get('disciplina')))
            except (TypeError,ValueError):
                nome=None
            nomes_turmas=[turmas_map.get(int(tid)) for tid in rel.get('turmas',[]) if str(tid).isdigit()]
            nomes_turmas=[x for x in nomes_turmas if x]
            if nome and nomes_turmas:
                resumo.append({'disciplina':nome,'turmas':nomes_turmas})
        item.atuacao_resumo=resumo
    batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
    sem_acesso=ProfessorMonitorado.objects.filter(importacao_atual=batch,usuario__isnull=True).annotate(total_atribuicoes=Count('atribuicoes',filter=Q(atribuicoes__importacao=batch))).order_by('nome') if batch else ProfessorMonitorado.objects.none()
    return render(request,'monitoramento_diario/pre_cadastros_lista.html',{'cadastros':cadastros,'pendentes':PreCadastroProfessor.objects.filter(status__in=['PENDENTE','EM_ANALISE']).count(),'sem_acesso':sem_acesso})

@login_required
@require_POST
def analisar_pre_cadastro(request, pk):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    cadastro=get_object_or_404(PreCadastroProfessor,pk=pk)
    acao=request.POST.get('acao')
    status_anterior=cadastro.status
    with transaction.atomic():
        cadastro=PreCadastroProfessor.objects.select_for_update().get(pk=pk)
        status_anterior=cadastro.status
        cadastro.analisado_por=request.user
        cadastro.analisado_em=timezone.now()
        cadastro.observacao=request.POST.get('observacao','').strip()
        if acao=='editar':
            first_name=request.POST.get('first_name','').strip()
            last_name=request.POST.get('last_name','').strip()
            email=request.POST.get('email','').strip()
            cpf=''.join(ch for ch in request.POST.get('cpf','') if ch.isdigit())
            telefone=request.POST.get('telefone','').strip()
            matricula=''.join(ch for ch in request.POST.get('matricula','').strip() if ch.isalnum())
            if not first_name or not cpf or len(cpf)!=11 or not email:
                messages.error(request,'Confira nome, CPF (11 dígitos) e e-mail antes de salvar.')
                return redirect('monitoramento_diario:pre_cadastros')
            if PreCadastroProfessor.objects.filter(cpf=cpf,status__in=['PENDENTE','EM_ANALISE']).exclude(pk=cadastro.pk).exists():
                messages.error(request,'CPF já está em outro pré-cadastro pendente.'); return redirect('monitoramento_diario:pre_cadastros')
            if cadastro.status=='APROVADO' and cpf!=cadastro.cpf:
                messages.error(request,'O CPF de uma conta aprovada não pode ser alterado nesta revisão. Procure a coordenação administrativa para o procedimento específico.'); return redirect('monitoramento_diario:pre_cadastros')
            if User.objects.filter(email__iexact=email).exclude(pk=cadastro.professor.usuario_id if cadastro.professor and cadastro.professor.usuario_id else None).exists():
                messages.error(request,'Este e-mail já pertence a outro usuário do sistema.'); return redirect('monitoramento_diario:pre_cadastros')
            if PreCadastroProfessor.objects.filter(email__iexact=email,status__in=['PENDENTE','EM_ANALISE']).exclude(pk=cadastro.pk).exists():
                messages.error(request,'E-mail já está em outro pré-cadastro pendente.'); return redirect('monitoramento_diario:pre_cadastros')
            if matricula and PreCadastroProfessor.objects.filter(matricula=matricula,status__in=['PENDENTE','EM_ANALISE']).exclude(pk=cadastro.pk).exists():
                messages.error(request,'Matrícula já está em outro pré-cadastro pendente.'); return redirect('monitoramento_diario:pre_cadastros')
            cadastro.first_name=first_name; cadastro.last_name=last_name; cadastro.email=email; cadastro.cpf=cpf; cadastro.telefone=telefone
            # Matrícula pode ser corrigida na revisão antes da aprovação.
            # Se o campo aprovado vier vazio, não apaga por acidente um vínculo já consolidado.
            if not matricula and cadastro.status=='APROVADO' and cadastro.professor and cadastro.professor.matricula:
                matricula=cadastro.professor.matricula
            # Matrícula pode ser inserida/corrigida em qualquer momento, inclusive após aprovação.
            if matricula:
                destino=ProfessorMonitorado.objects.select_for_update().filter(matricula=matricula).exclude(pk=cadastro.professor_id).first()
                origem=cadastro.professor
                if destino and origem:
                    if origem.usuario_id and destino.usuario_id and origem.usuario_id != destino.usuario_id:
                        messages.error(request,'A matrícula informada já está vinculada a outra conta. Revise os dois cadastros antes de unificar.')
                        return redirect('monitoramento_diario:pre_cadastros')
                    if destino.usuario_id and not origem.usuario_id and destino.usuario.cpf != cpf:
                        messages.error(request,'A matrícula já está vinculada a uma conta com CPF diferente. A coordenação administrativa deve revisar antes de unificar.')
                        return redirect('monitoramento_diario:pre_cadastros')
                    if origem.usuario_id and not destino.usuario_id:
                        destino.usuario=origem.usuario
                        destino.save(update_fields=['usuario','atualizado_em'])
                    origem.atribuicoes.update(professor=destino)
                    origem.pre_cadastros.update(professor=destino,matricula=matricula)
                    origem.notas_coord.update(professor=destino)
                    for conf in origem.conferencias_ano.all():
                        conf_dest=ConferenciaAnoLetivo.objects.filter(professor=destino,ano=conf.ano,turma=conf.turma,componente=conf.componente).first()
                        if conf_dest:
                            for field in ['bimestre_1','bimestre_2','bimestre_3','bimestre_4']:
                                if getattr(conf_dest,field)=='NAO_CONFERIDO' and getattr(conf,field)!='NAO_CONFERIDO': setattr(conf_dest,field,getattr(conf,field))
                            if conf.observacao: conf_dest.observacao=(conf_dest.observacao+'\n'+conf.observacao).strip()
                            conf_dest.save(); conf.delete()
                        else:
                            conf.professor=destino; conf.save(update_fields=['professor'])
                    origem.delete()
                    cadastro.professor=destino
                elif origem:
                    origem.matricula=matricula
                    origem.save(update_fields=['matricula','atualizado_em'])
                    cadastro.professor=origem
                else:
                    alvo=ProfessorMonitorado.objects.filter(matricula=matricula,importacao_atual__atual=True).first() or ProfessorMonitorado.objects.filter(matricula=matricula).first()
                    if alvo and alvo.usuario_id and (alvo.usuario.cpf != cpf or alvo.usuario.email.lower() != email.lower()):
                        messages.error(request,'A matrícula já está vinculada a uma conta com dados diferentes. A coordenação administrativa deve revisar antes de unificar.')
                        return redirect('monitoramento_diario:pre_cadastros')
                    cadastro.professor=alvo
                    if not cadastro.professor and matricula:
                        cadastro.professor=ProfessorMonitorado.objects.create(matricula=matricula,nome=f'{first_name} {last_name}'.strip(),importacao_atual=ImportacaoMonitoramento.objects.filter(atual=True).first())
                        messages.info(request,'Professor criado com matrícula funcional fora da importação atual; sem atribuições importadas.')
                cadastro.matricula=matricula
            else:
                cadastro.matricula=''
                if cadastro.status in ['PENDENTE','EM_ANALISE']:
                    cadastro.professor=None
            if request.FILES.get('foto'):
                cadastro.foto=request.FILES['foto']
            cadastro.save()
            if cadastro.professor:
                cadastro.professor.nome=f'{cadastro.first_name} {cadastro.last_name}'.strip()
                cadastro.professor.save(update_fields=['nome','atualizado_em'])
            if cadastro.professor and cadastro.professor.usuario_id:
                usuario=cadastro.professor.usuario
                usuario.first_name=cadastro.first_name; usuario.last_name=cadastro.last_name; usuario.email=cadastro.email; usuario.telefone=cadastro.telefone
                if cadastro.foto: usuario.foto=cadastro.foto
                usuario.save()
            HistoricoAcessoProfessor.objects.create(cadastro=cadastro,status_anterior=status_anterior,status_novo=cadastro.status,observacao='Dados corrigidos pela coordenação antes da validação.',registrado_por=request.user)
            messages.success(request,'Dados do pré-cadastro corrigidos e salvos. Revise novamente antes de aprovar.')
            return redirect('monitoramento_diario:pre_cadastros')
        if acao=='aprovar':
            professor=ProfessorMonitorado.objects.select_for_update().filter(matricula=cadastro.matricula).first() if cadastro.matricula else None
            if not cadastro.matricula:
                professor=ProfessorMonitorado.objects.create(matricula=None,nome=f'{cadastro.first_name} {cadastro.last_name}'.strip(),importacao_atual=ImportacaoMonitoramento.objects.filter(atual=True).first())
                messages.warning(request,'Cadastro aprovado sem matrícula. O alerta permanecerá no monitoramento até a coordenação corrigir o código funcional.')
            elif not professor:
                # Matrícula funcional válida pode não constar na importação: cria ficha sem atribuições.
                professor=ProfessorMonitorado.objects.create(matricula=cadastro.matricula,nome=f'{cadastro.first_name} {cadastro.last_name}'.strip(),importacao_atual=ImportacaoMonitoramento.objects.filter(atual=True).first())
                messages.info(request,'Matrícula aceita fora da planilha atual. Professor criado sem atribuições importadas; ficará sem alertas de diário até haver registros para análise.')
            if professor.usuario_id:
                messages.error(request,'Esta matrícula já está vinculada a uma conta. Confira se o cadastro é duplicado.')
                return redirect('monitoramento_diario:pre_cadastros')
            if User.objects.filter(cpf=cadastro.cpf).exists() or User.objects.filter(email__iexact=cadastro.email).exists():
                messages.error(request,'Já existe um usuário com esse CPF ou e-mail. O pré-cadastro não foi aprovado automaticamente.')
                return redirect('monitoramento_diario:pre_cadastros')
            usuario=User(cpf=cadastro.cpf,username=cadastro.cpf,first_name=cadastro.first_name,last_name=cadastro.last_name,email=cadastro.email,telefone=cadastro.telefone,perfil='MONITORAMENTO',is_active=True)
            if cadastro.foto:
                usuario.foto=cadastro.foto
            usuario.password=cadastro.senha_hash
            usuario.save()
            professor.usuario=usuario
            professor.save(update_fields=['usuario'])
            cadastro.professor=professor
            cadastro.senha_hash=''
            cadastro.status='APROVADO'
            if cadastro.atuacao_solicitada:
                _salvar_atuacoes_disciplina_turma(professor, cadastro.atuacao_solicitada, origem='PRE_CADASTRO')
            # Envio simples de confirmação; falha de SMTP não desfaz a ativação.
            login_url=request.build_absolute_uri('/')
            enviado=email_professor_evento(cadastro.email, 'Cadastro aprovado no Monitoramento GerEdu', f'''Olá, {cadastro.first_name}. Seu acesso ao Monitoramento do Diário Eletrônico foi aprovado e ativado.

Acesse: {login_url}
Entre com seu CPF e a senha cadastrada.

Coordenação''', cadastro=cadastro, evento='APROVACAO')
            if enviado: messages.success(request,f'Acesso aprovado e ativado para {professor.nome}. E-mail de confirmação enviado.')
            else: messages.warning(request,f'Acesso aprovado para {professor.nome}, mas o servidor não confirmou o envio do e-mail. Confira a configuração SMTP.')
        elif acao=='rejeitar':
            cadastro.senha_hash=''
            cadastro.status='REJEITADO'
            messages.info(request,'Pré-cadastro rejeitado. O registro foi preservado no histórico.')
        elif acao=='em_analise':
            cadastro.status='EM_ANALISE'
            messages.info(request,'Pré-cadastro marcado como em análise.')
        elif acao=='reenviar_aprovacao':
            if cadastro.status!='APROVADO' or not (cadastro.professor and cadastro.professor.usuario_id):
                messages.error(request,'Somente um cadastro aprovado e vinculado pode receber o e-mail de ativação novamente.')
                return redirect('monitoramento_diario:pre_cadastros')
            login_url=request.build_absolute_uri('/')
            enviado=email_professor_evento(cadastro.email, 'Cadastro aprovado no Monitoramento GerEdu — reenvio', f'''Olá, {cadastro.first_name}.

Seu acesso ao Monitoramento do Diário Eletrônico está aprovado e ativo.

Acesse: {login_url}
Entre com seu CPF e a senha cadastrada.

Coordenação — GerEdu''', cadastro=cadastro, evento='REENVIO_APROVACAO')
            if enviado: messages.success(request, f'E-mail de ativação reenviado para {cadastro.email}.')
            else: messages.error(request, f'Não foi possível confirmar o envio para {cadastro.email}. Verifique SMTP e consulte o registro de e-mails.')
        elif acao=='suspender':
            if cadastro.professor and cadastro.professor.usuario_id:
                cadastro.professor.usuario.is_active=False
                cadastro.professor.usuario.save(update_fields=['is_active'])
                cadastro.status='SUSPENSO'
                messages.warning(request,'Acesso do professor suspenso. O histórico foi preservado.')
            else:
                messages.error(request,'Este pré-cadastro não possui conta vinculada para suspender.')
                return redirect('monitoramento_diario:pre_cadastros')
        elif acao=='reativar':
            if cadastro.professor and cadastro.professor.usuario_id:
                cadastro.professor.usuario.is_active=True
                cadastro.professor.usuario.save(update_fields=['is_active'])
                cadastro.status='APROVADO'
                messages.success(request,'Acesso do professor reativado.')
            else:
                messages.error(request,'Este pré-cadastro não possui conta vinculada para reativar.')
                return redirect('monitoramento_diario:pre_cadastros')
        else:
            messages.error(request,'Ação inválida.')
            return redirect('monitoramento_diario:pre_cadastros')
        cadastro.save()
        HistoricoAcessoProfessor.objects.create(cadastro=cadastro,status_anterior=status_anterior,status_novo=cadastro.status,observacao=cadastro.observacao,registrado_por=request.user)
        if cadastro.status != status_anterior and (cadastro.status in ['EM_ANALISE','REJEITADO','SUSPENSO'] or (cadastro.status=='APROVADO' and status_anterior=='SUSPENSO')):
            status_txt={'EM_ANALISE':'Seu cadastro foi encaminhado para análise pela coordenação.','REJEITADO':'Seu pré-cadastro foi rejeitado pela coordenação. Se precisar de esclarecimentos, procure a escola.','SUSPENSO':'Seu acesso ao Monitoramento GerEdu foi suspenso. Para esclarecimentos, procure a coordenação.','APROVADO':'Seu acesso ao Monitoramento GerEdu foi reativado.'}.get(cadastro.status,cadastro.get_status_display())
            email_professor_evento(cadastro.email, f'Atualização do pré-cadastro — {cadastro.get_status_display()}', f'''Olá, {cadastro.first_name}.

{status_txt}

Observação da coordenação: {cadastro.observacao or 'Nenhuma observação informada.'}

GerEdu — Monitoramento''', cadastro=cadastro, evento=cadastro.status)
    return redirect('monitoramento_diario:pre_cadastros')

@login_required
@require_POST
def atualizar_inconsistencia(request, registro_id):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    registro=get_object_or_404(RegistroAtribuicaoMonitoramento,pk=registro_id)
    tipo=request.POST.get('tipo','').strip()
    if tipo not in registro.inconsistencias:
        messages.warning(request,'Esta inconsistência não está mais presente nos dados atuais. O acompanhamento não foi alterado.')
        return redirect('monitoramento_diario:professor_detalhe',pk=registro.professor_id)
    status=request.POST.get('status','PENDENTE')
    observacao=request.POST.get('observacao','').strip()
    if status not in dict(AcompanhamentoInconsistencia.STATUS):
        status='PENDENTE'
    acompanhamento,created=AcompanhamentoInconsistencia.objects.get_or_create(registro=registro,tipo=tipo,defaults={'status':status,'observacao':observacao,'atualizado_por':request.user})
    status_anterior='' if created else acompanhamento.status
    if not created:
        acompanhamento.status=status; acompanhamento.observacao=observacao; acompanhamento.atualizado_por=request.user; acompanhamento.save()
    HistoricoAcompanhamento.objects.create(acompanhamento=acompanhamento,status_anterior=status_anterior,status_novo=status,observacao=observacao,registrado_por=request.user)
    messages.success(request,'Acompanhamento atualizado.')
    return redirect('monitoramento_diario:professor_detalhe',pk=registro.professor_id)


@login_required
def conferencia_ano(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    batch=ImportacaoMonitoramento.objects.filter(atual=True).first()
    ano=int(request.GET.get('ano') or (batch.ano if batch else timezone.localdate().year))
    q=request.GET.get('q','').strip(); turma=request.GET.get('turma','').strip(); componente=request.GET.get('componente','').strip()
    if batch and ano==batch.ano:
        # Sincroniza checklists em lote, evitando um get_or_create por atribuição
        # em cada abertura da página de fechamento anual.
        atribuicoes=list(RegistroAtribuicaoMonitoramento.objects.filter(importacao=batch).select_related('professor'))
        existentes=set(ConferenciaAnoLetivo.objects.filter(ano=ano).values_list('professor_id','turma','componente'))
        novos=[]
        for r in atribuicoes:
            chave=(r.professor_id,r.turma,r.componente)
            if chave not in existentes:
                novos.append(ConferenciaAnoLetivo(professor_id=r.professor_id,ano=ano,turma=r.turma,componente=r.componente))
                existentes.add(chave)
        if novos:
            ConferenciaAnoLetivo.objects.bulk_create(novos,ignore_conflicts=True,batch_size=500)
    rows=ConferenciaAnoLetivo.objects.filter(ano=ano).select_related('professor').order_by('professor__nome','turma','componente')
    if q: rows=rows.filter(Q(professor__nome__icontains=q)|Q(professor__matricula__icontains=q))
    if turma: rows=rows.filter(turma__icontains=turma)
    if componente: rows=rows.filter(componente__icontains=componente)
    counts={'total':rows.count(),'concluido':rows.filter(bimestre_1__in=['OK','NAO_APLICA'],bimestre_2__in=['OK','NAO_APLICA'],bimestre_3__in=['OK','NAO_APLICA'],bimestre_4__in=['OK','NAO_APLICA']).count(),'pendente':rows.filter(Q(bimestre_1='PENDENTE')|Q(bimestre_2='PENDENTE')|Q(bimestre_3='PENDENTE')|Q(bimestre_4='PENDENTE')).count(),'nao_conferido':rows.filter(Q(bimestre_1='NAO_CONFERIDO')|Q(bimestre_2='NAO_CONFERIDO')|Q(bimestre_3='NAO_CONFERIDO')|Q(bimestre_4='NAO_CONFERIDO')).count()}
    counts['percentual_concluido']=round(counts['concluido']*100/counts['total']) if counts['total'] else 0
    turmas=ConferenciaAnoLetivo.objects.filter(ano=ano).values_list('turma',flat=True).distinct().order_by('turma')
    componentes=ConferenciaAnoLetivo.objects.filter(ano=ano).values_list('componente',flat=True).distinct().order_by('componente')
    pagina=Paginator(rows,40).get_page(request.GET.get('page'))
    professores_ano=ProfessorMonitorado.objects.filter(conferencias_ano__ano=ano).distinct().order_by('nome')
    validacoes=[]
    for prof in professores_ano:
        itens=list(ConferenciaAnoLetivo.objects.filter(professor=prof,ano=ano))
        total=len(itens); concluidos=sum(1 for x in itens if x.situacao=='CONCLUIDO')
        pendencias=sum(1 for x in itens if x.situacao=='PENDENTE')
        planos=list(PlanejamentoAulasProfessor.objects.filter(professor=prof,ano=ano).prefetch_related('bimestres'))
        aulas=sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for plano in planos for r in plano.bimestres.all())
        validacao=ValidacaoFechamentoProfessor.objects.filter(professor=prof,ano=ano,ativo=True).first()
        validacoes.append({'professor':prof,'total':total,'concluidos':concluidos,'pendencias':pendencias,'pronto':bool(total and total==concluidos and not pendencias),'validacao':validacao,'aulas':aulas,'planos':len(planos)})
    return render(request,'monitoramento_diario/conferencia_ano.html',{'rows':pagina.object_list,'page_obj':pagina,'ano':ano,'q':q,'turma':turma,'componente':componente,'turmas':turmas,'componentes':componentes,'counts':counts,'choices':ConferenciaAnoLetivo.BIMESTRE_CHOICES,'validacoes':validacoes})

@login_required
@require_POST
def salvar_conferencia_ano(request, pk):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    row=get_object_or_404(ConferenciaAnoLetivo,pk=pk)
    for field in ['bimestre_1','bimestre_2','bimestre_3','bimestre_4']:
        value=request.POST.get(field,'NAO_CONFERIDO')
        if value in dict(ConferenciaAnoLetivo.BIMESTRE_CHOICES): setattr(row,field,value)
    row.observacao=request.POST.get('observacao','').strip(); row.conferido_por=request.user; row.save()
    ValidacaoFechamentoProfessor.objects.filter(professor=row.professor,ano=row.ano,ativo=True).update(ativo=False)
    messages.success(request,'Conferência atualizada.')
    return redirect(request.META.get('HTTP_REFERER','monitoramento_diario:conferencia_ano'))


@login_required
@require_POST
def validar_fechamento_professor(request, professor_id, ano):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    professor=get_object_or_404(ProfessorMonitorado,pk=professor_id)
    chaves_ativas=set((str(a.turma),a.componente) for a in AtribuicaoDisciplinaTurma.objects.filter(ativa=True,professor=professor,turma__ano_letivo=ano))
    planos=[p for p in PlanejamentoAulasProfessor.objects.filter(professor=professor,ano=ano).prefetch_related('bimestres') if (p.turma,p.componente) in chaves_ativas]
    if not planos:
        messages.error(request,'Não é possível emitir o recibo: o professor não possui planejamentos/diários neste ano.')
        return redirect(f"{reverse('monitoramento_diario:conferencia_ano')}?ano={ano}")
    total_bimestres=len(planos)*4
    registros=[r for plano in planos for r in plano.bimestres.all()]
    aprovados=[r for r in registros if r.status_conferencia=='APROVADO']
    aulas_lancadas=sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for r in registros)
    aulas_conferidas=sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for r in aprovados)
    # A validação final exige as duas etapas: aprovação dos lançamentos e
    # confirmação material do diário no SIGEDUCA, em cada um dos quatro bimestres.
    completo = all(
        len([r for r in plano.bimestres.all() if r.status_conferencia == 'APROVADO' and r.diario_conferido]) == 4
        for plano in planos
    )
    if not completo:
        messages.error(request,'Não é possível emitir o recibo: confirme os lançamentos e marque os quatro diários de cada atribuição como conferidos no SIGEDUCA.')
        return redirect(f"{reverse('monitoramento_diario:conferencia_ano')}?ano={ano}")
    diarios_completos = sum(
        1 for plano in planos
        if len([r for r in plano.bimestres.all() if r.status_conferencia == 'APROVADO' and r.diario_conferido]) == 4
    )
    resumo={'turmas_componentes':[{'turma':p.turma,'componente':p.componente,'bimestres':[{'bimestre':r.bimestre,'aulas':r.aulas_lancadas + r.aulas_ajuste_coordenacao,'ajuste_coordenacao':r.aulas_ajuste_coordenacao,'status':r.get_status_conferencia_display(),'diario_conferido':r.diario_conferido} for r in p.bimestres.all()]} for p in planos],
            'planejamentos':len(planos),'aulas_lancadas':aulas_lancadas,'aulas_conferidas':aulas_conferidas,
            'diarios_conferidos':diarios_completos,'total_diarios':len(planos),'total_bimestres':total_bimestres}
    ValidacaoFechamentoProfessor.objects.update_or_create(professor=professor,ano=ano,defaults={'validado_por':request.user,'validado_em':timezone.now(),'ativo':True,'total_diarios':len(planos),'diarios_conferidos':len(planos),'total_bimestres_conferidos':total_bimestres,'aulas_lancadas':aulas_lancadas,'aulas_conferidas':aulas_conferidas,'resumo':resumo,'observacao':request.POST.get('observacao','').strip()})
    messages.success(request,f'Fechamento de {professor.nome} validado. Recibo disponível para consulta do professor.')
    return redirect(f"{reverse('monitoramento_diario:conferencia_ano')}?ano={ano}")



def consulta_fechamento_professor(request):
    resultado=None; erro=''; cpf=''
    if request.method=='POST':
        from django.core.cache import cache
        import re
        chave='consulta_fechamento_cpf_'+str(request.META.get('REMOTE_ADDR',''))[:64]
        tentativas=cache.get(chave,0)
        if tentativas>=8:
            erro='Muitas tentativas. Aguarde alguns minutos e tente novamente.'
        else:
            cache.set(chave,tentativas+1,600)
            cpf=''.join(re.findall(r'\d',request.POST.get('cpf','')))[:11]
            if len(cpf)!=11:
                erro='Informe um CPF válido com 11 dígitos.'
            else:
                cadastro=PreCadastroProfessor.objects.filter(cpf=cpf).select_related('professor').order_by('-analisado_em','-criado_em').first()
                if not cadastro:
                    resultado={'status':'SEM_CADASTRO'}
                elif cadastro.status!='APROVADO' or not cadastro.professor_id:
                    resultado={'status':'CADASTRO_PENDENTE','nome':f'{cadastro.first_name} {cadastro.last_name}'.strip()}
                else:
                    prof=cadastro.professor; ano=timezone.localdate().year
                    chaves_ativas=set((str(a.turma),a.componente) for a in AtribuicaoDisciplinaTurma.objects.filter(ativa=True,professor=prof,turma__ano_letivo=ano))
                    planos=[p for p in PlanejamentoAulasProfessor.objects.filter(professor=prof,ano=ano).prefetch_related('bimestres').order_by('turma','componente') if (p.turma,p.componente) in chaves_ativas]
                    registros=[r for plano in planos for r in plano.bimestres.all()]
                    aprovados=[r for r in registros if r.status_conferencia=='APROVADO']
                    ajustes=sum(1 for r in registros if r.status_conferencia=='AJUSTE')
                    aguardando=sum(1 for r in registros if r.status_conferencia=='ENVIADO')
                    aulas=sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for r in registros)
                    aulas_conferidas=sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for r in aprovados)
                    validacao=ValidacaoFechamentoProfessor.objects.filter(professor=prof,ano=ano,ativo=True).select_related('validado_por').first()
                    enviados_ou_analisados=len([r for r in registros if r.status_conferencia in ('ENVIADO','APROVADO','AJUSTE')])
                    rascunhos=sum(1 for r in registros if r.status_conferencia=='RASCUNHO')
                    sem_envio=bool(planos) and enviados_ou_analisados==0
                    status='SEM_REGISTROS' if not planos else ('SEM_ENVIO' if sem_envio else ('VALIDADO' if validacao else 'EM_CONFERENCIA'))
                    resultado={'status':status,'nome':prof.nome,'ano':ano,'total':len(planos),
                        'concluidos':sum(1 for p in planos if len([r for r in p.bimestres.all() if r.status_conferencia=='APROVADO'])==4),
                        'pendencias':ajustes,'nao_conferidos':max(0,len(planos)*4-len(aprovados)),
                        'aulas':aulas,'aulas_conferidas':aulas_conferidas,
                        'bimestres_aprovados':len(aprovados),'bimestres_total':len(planos)*4,
                        'aguardando':aguardando,'rascunhos':rascunhos,'enviados_ou_analisados':enviados_ou_analisados,
                        'validacao':validacao,'planos':planos[:30]}
                    if validacao: request.session['consulta_recibo_fechamento_id']=validacao.pk
    return render(request,'monitoramento_diario/consulta_fechamento.html',{'resultado':resultado,'erro':erro,'cpf':cpf})



def recibo_fechamento_professor(request, pk):
    from django.core import signing
    recibo=get_object_or_404(ValidacaoFechamentoProfessor.objects.select_related('professor','validado_por'),pk=pk,ativo=True)
    token=request.GET.get('validacao','')
    acesso_publico=False
    if token:
        try:
            dados=signing.loads(token, salt='geredu-recibo-fechamento')
            acesso_publico=str(dados.get('pk'))==str(recibo.pk)
        except signing.BadSignature:
            acesso_publico=False
    acesso_sessao=request.session.get('consulta_recibo_fechamento_id')==recibo.pk
    acesso_coordenacao=request.user.is_authenticated and coordenacao(request.user)
    if not (acesso_publico or acesso_sessao or acesso_coordenacao):
        return HttpResponseForbidden('Acesso ao recibo não autorizado. Faça a consulta do professor ou utilize o QR Code/link oficial de validação.')
    token_oficial=signing.dumps({'pk':recibo.pk}, salt='geredu-recibo-fechamento')
    url_validacao=request.build_absolute_uri(reverse('monitoramento_diario:recibo_fechamento_professor',args=[recibo.pk]))+'?validacao='+token_oficial
    return render(request,'monitoramento_diario/recibo_fechamento.html',{'recibo':recibo,'url_validacao':url_validacao})


@login_required
@require_POST
def corrigir_matricula_professor(request, pk):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    with transaction.atomic():
        professor=get_object_or_404(ProfessorMonitorado.objects.select_for_update(),pk=pk)
        matricula=''.join(ch for ch in request.POST.get('matricula','').strip() if ch.isalnum())
        if not matricula:
            messages.error(request,'Informe a matrícula funcional para concluir a correção.')
            return redirect('monitoramento_diario:professor_detalhe',pk=pk)
        if PreCadastroProfessor.objects.filter(matricula=matricula,status__in=['PENDENTE','EM_ANALISE']).exclude(professor=professor).exists():
            messages.error(request,'Há outro pré-cadastro em análise com esta matrícula. Revise-o antes de concluir a correção.')
            return redirect('monitoramento_diario:professor_detalhe',pk=pk)
        existente=ProfessorMonitorado.objects.select_for_update().filter(matricula=matricula).exclude(pk=pk).first()
        if existente:
            # Reaproveita o registro importado que já possui a matrícula; preserva vínculo e histórico.
            if professor.usuario_id and not existente.usuario_id:
                usuario_transferir=professor.usuario
                professor.usuario=None; professor.save(update_fields=['usuario','atualizado_em'])
                existente.usuario=usuario_transferir; existente.save(update_fields=['usuario','atualizado_em'])
            elif professor.usuario_id and existente.usuario_id:
                messages.error(request,'A matrícula já pertence a um professor com conta vinculada. A coordenação deve revisar os cadastros antes de mesclar.')
                return redirect('monitoramento_diario:professor_detalhe',pk=pk)
            # Preserva atribuições e respectivos acompanhamentos/históricos.
            professor.atribuicoes.update(professor=existente)
            professor.pre_cadastros.update(professor=existente,matricula=matricula)
            professor.notas_coord.update(professor=existente)
            # Mescla conferências sem sobrescrever validações já feitas no destino.
            for conf in professor.conferencias_ano.all():
                destino=ConferenciaAnoLetivo.objects.filter(professor=existente,ano=conf.ano,turma=conf.turma,componente=conf.componente).first()
                if destino:
                    for field in ['bimestre_1','bimestre_2','bimestre_3','bimestre_4']:
                        if getattr(destino,field)=='NAO_CONFERIDO' and getattr(conf,field)!='NAO_CONFERIDO':
                            setattr(destino,field,getattr(conf,field))
                    if conf.observacao:
                        destino.observacao=(destino.observacao+'\n'+conf.observacao).strip()
                    destino.save()
                    conf.delete()
                else:
                    conf.professor=existente; conf.save(update_fields=['professor'])
            professor.delete()
            alvo=existente
        else:
            professor.matricula=matricula
            professor.save(update_fields=['matricula','atualizado_em'])
            professor.pre_cadastros.update(matricula=matricula)
            alvo=professor
    if alvo.usuario and alvo.usuario.email:
        email_professor_evento(alvo.usuario.email, 'Matrícula funcional atualizada — Monitoramento GerEdu', f'''Olá, {alvo.nome}.

A coordenação atualizou seu vínculo funcional no Monitoramento GerEdu. Matrícula registrada: {alvo.matricula}.

Seus registros e atribuições foram preservados/associados conforme a atualização.

GerEdu''')
    messages.success(request,'Matrícula corrigida e vínculo atualizado. Reimporte a planilha se ainda houver atribuições a associar.')
    return redirect('monitoramento_diario:professor_detalhe',pk=alvo.pk)


@login_required
@require_POST
def disparar_alerta_professores_validados(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    assunto=request.POST.get('assunto','').strip() or 'Comunicado da coordenação — Monitoramento GerEdu'
    mensagem=request.POST.get('mensagem','').strip()
    if not mensagem:
        messages.error(request,'Digite a mensagem do alerta antes de disparar.')
        return redirect('monitoramento_diario:pre_cadastros')
    cadastros=PreCadastroProfessor.objects.filter(status='APROVADO',professor__usuario__isnull=False).select_related('professor__usuario').order_by('first_name','last_name')
    destinatarios=[]
    vistos=set()
    for c in cadastros:
        email=(c.email or c.professor.usuario.email or '').strip()
        if email and email.lower() not in vistos:
            vistos.add(email.lower()); destinatarios.append((c,email))
    enviados=0; falhas=0
    for cadastro,email in destinatarios:
        if email_professor_evento(email,assunto,mensagem+'\n\nCoordenação — GerEdu',cadastro=cadastro,evento='ALERTA_COORDENACAO'):
            enviados+=1
        else:
            falhas+=1
    messages.success(request,f'Alerta processado: {enviados} enviado(s), {falhas} falha(s), de {len(destinatarios)} destinatário(s). Consulte o histórico de e-mails para detalhes.')
    return redirect('monitoramento_diario:pre_cadastros')

@login_required
def configuracao_email_monitoramento(request):
    if not (request.user.is_superuser or request.user.pode_gerenciar_usuarios): return HttpResponseForbidden('Acesso restrito à administração.')
    cfg=ConfigEmailMonitoramento.atual() or ConfigEmailMonitoramento()
    if request.method=='POST':
        cfg.provedor=request.POST.get('provedor','SMTP').strip().upper()
        if cfg.provedor not in ('SMTP','RESEND_API'): cfg.provedor='SMTP'
        cfg.email_remetente=request.POST.get('email_remetente','').strip()
        cfg.usuario_smtp=request.POST.get('usuario_smtp','').strip()
        cfg.host=request.POST.get('host','smtp.gmail.com').strip() or 'smtp.gmail.com'
        try: cfg.porta=int(request.POST.get('porta','587'))
        except ValueError: cfg.porta=587
        cfg.usar_tls=request.POST.get('usar_tls')=='on'
        senha=request.POST.get('senha_smtp','').strip()
        api_key=request.POST.get('chave_api','').strip()
        if senha: cfg.definir_senha(senha)
        if api_key: cfg.definir_chave_api(api_key)
        cfg.save()
        messages.success(request,'Configuração salva. Senhas e chave API são criptografadas; deixe os campos de segredo vazios para manter as credenciais atuais.')
        return redirect('monitoramento_diario:configuracao_email')
    return render(request,'monitoramento_diario/configuracao_email.html',{'cfg':cfg,'senha_configurada':bool(cfg.senha_smtp_criptografada),'api_configurada':bool(cfg.chave_api_criptografada)})

@login_required
def historico_emails_monitoramento(request):
    if not (request.user.is_superuser or request.user.pode_gerenciar_usuarios or coordenacao(request.user)):
        return HttpResponseForbidden('Acesso restrito à administração/coordenação.')
    logs=EmailNotificacaoMonitoramento.objects.select_related('cadastro').all()
    filtro=request.GET.get('status','')
    if filtro=='enviado': logs=logs.filter(enviado=True)
    elif filtro=='falha': logs=logs.filter(enviado=False)
    busca=request.GET.get('q','').strip()
    if busca: logs=logs.filter(Q(destinatario__icontains=busca)|Q(assunto__icontains=busca)|Q(erro__icontains=busca)|Q(evento__icontains=busca))
    page=Paginator(logs,40).get_page(request.GET.get('page'))
    return render(request,'monitoramento_diario/historico_emails.html',{'logs':page,'status':filtro,'q':busca})

@login_required
@require_POST
def reenviar_email_monitoramento(request, pk):
    if not (request.user.is_superuser or request.user.pode_gerenciar_usuarios or coordenacao(request.user)):
        return HttpResponseForbidden('Acesso restrito à administração/coordenação.')
    original=get_object_or_404(EmailNotificacaoMonitoramento,pk=pk)
    if original.enviado:
        messages.warning(request,'Este e-mail já está registrado como enviado. Para evitar duplicidade, não é possível reenviá-lo por este histórico.')
    elif not original.mensagem:
        messages.error(request,'Este registro não possui conteúdo armazenado para reenvio. Faça um novo envio pelo módulo correspondente.')
    else:
        ok=email_professor_evento(original.destinatario, original.assunto, original.mensagem, cadastro=original.cadastro, evento=f'REENVIO_{original.evento}'[:60])
        if ok: messages.success(request,f'Reenvio confirmado para {original.destinatario}.')
        else: messages.error(request,f'Reenvio falhou para {original.destinatario}. Consulte o novo registro de falha.')
    return redirect('monitoramento_diario:historico_emails')

@login_required
@require_POST
def testar_configuracao_email(request):
    if not (request.user.is_superuser or request.user.pode_gerenciar_usuarios): return HttpResponseForbidden('Acesso restrito à administração.')
    cfg=ConfigEmailMonitoramento.atual()
    remetente=(cfg.email_remetente if cfg else '') or settings.DEFAULT_FROM_EMAIL
    if cfg and cfg.provedor=='RESEND_API':
        if not remetente or not cfg.obter_chave_api(): messages.error(request,'Configure o remetente e a chave API Resend antes de testar.')
        else:
            ok=email_professor_evento(remetente,'Teste de configuração Resend API — GerEdu',f'Teste API HTTPS realizado em {timezone.localtime():%d/%m/%Y %H:%M:%S}.',evento='TESTE_RESEND_API')
            if ok: messages.success(request,'Teste da API Resend aceito. Consulte o histórico de envios.')
            else: messages.error(request,'Teste Resend falhou. Consulte o histórico para o diagnóstico.')
    else:
        tem_usuario=(cfg.usuario_smtp if cfg else '') or settings.EMAIL_HOST_USER
        tem_senha=(cfg.obter_senha() if cfg and cfg.senha_smtp_criptografada else '') or settings.EMAIL_HOST_PASSWORD
        if not remetente or not tem_usuario or not tem_senha: messages.error(request,'Preencha remetente, usuário e senha SMTP, ou configure credenciais no ambiente.')
        else:
            ok=email_professor_evento(remetente,'Teste de configuração SMTP — GerEdu',f'Teste SMTP realizado em {timezone.localtime():%d/%m/%Y %H:%M:%S}.',evento='TESTE_SMTP')
            if ok: messages.success(request,f'Teste SMTP enviado para {remetente}. Consulte o histórico.')
            else: messages.error(request,'Teste SMTP falhou. Consulte o histórico para o diagnóstico técnico.')
    return redirect('monitoramento_diario:configuracao_email')

@login_required
def chat(request):
    if request.user.perfil=='MONITORAMENTO' and not getattr(request.user,'monitoramento_professor',None): return HttpResponseForbidden('Conta sem vínculo monitorado.')
    ChatPresenca.objects.get_or_create(usuario=request.user)
    contacts=User.objects.filter(is_active=True).exclude(pk=request.user.pk).order_by('first_name','last_name','username')
    presence={p.usuario_id:p for p in ChatPresenca.objects.filter(usuario__in=contacts)}
    contacts_status=[]
    for u in contacts:
        p=presence.get(u.id) or ChatPresenca.objects.create(usuario=u,status='OFFLINE')
        if p.status=='DISPONIVEL' and p.ultima_atividade and (timezone.now()-p.ultima_atividade).total_seconds()>300:
            p.status='OFFLINE'; p.save(update_fields=['status','atualizado_em'])
        contacts_status.append((u,p))
    return render(request,'monitoramento_diario/chat.html',{'contacts':contacts_status,'my_presence':request.user.chat_presenca})

@login_required
@require_POST
def chat_status(request):
    status=request.POST.get('status')
    if status not in dict(ChatPresenca.STATUS): return JsonResponse({'ok':False,'error':'Status inválido'},status=400)
    presence,_=ChatPresenca.objects.get_or_create(usuario=request.user)
    presence.status=status; presence.ultima_atividade=timezone.now() if status!='OFFLINE' else presence.ultima_atividade; presence.save()
    return JsonResponse({'ok':True,'status':status})

@login_required
@require_POST
def chat_heartbeat(request):
    presence,_=ChatPresenca.objects.get_or_create(usuario=request.user)
    now=timezone.now()
    active=request.POST.get('atividade') in ('1','true','True')
    # Heartbeats passivos não mantêm usuários indefinidamente online.
    # Interação recente reativa Offline/Ausente para Disponível.
    if active:
        presence.status='DISPONIVEL'
        presence.ultima_atividade=now
        presence.save(update_fields=['status','ultima_atividade','atualizado_em'])
    else:
        presence.save(update_fields=['atualizado_em'])
    return JsonResponse({'ok':True,'status':presence.status})

@login_required
def chat_status_lista(request):
    """Lista contatos com presença e ordenação por atividade/conversa recente."""
    now=timezone.now()
    active_users=User.objects.filter(is_active=True).exclude(pk=request.user.pk)

    # Cria presenças ausentes em lote, evitando um get_or_create por usuário.
    existing_ids=set(ChatPresenca.objects.filter(usuario__in=active_users).values_list('usuario_id',flat=True))
    missing=[ChatPresenca(usuario_id=u_id,status='OFFLINE') for u_id in active_users.values_list('id',flat=True) if u_id not in existing_ids]
    if missing:
        ChatPresenca.objects.bulk_create(missing,ignore_conflicts=True)

    presences={p.usuario_id:p for p in ChatPresenca.objects.select_related('usuario').filter(usuario__in=active_users)}
    unread_rows=ChatMensagem.objects.filter(destinatario=request.user,lida_em__isnull=True).values('remetente_id').annotate(total=Count('id'))
    unread_counts={row['remetente_id']:row['total'] for row in unread_rows}

    # Subqueries recuperam a última mensagem de cada contato em uma consulta,
    # evitando consulta individual por usuário.
    latest=ChatMensagem.objects.filter(
        Q(remetente=request.user,destinatario=OuterRef('pk')) |
        Q(remetente=OuterRef('pk'),destinatario=request.user)
    ).order_by('-enviada_em')
    users=active_users.annotate(
        last_message_at=Subquery(latest.values('enviada_em')[:1]),
        last_message_from=Subquery(latest.values('remetente_id')[:1]),
    )
    result=[]
    for u in users:
        p=presences.get(u.id)
        status=p.status if p else 'OFFLINE'
        last_activity=p.ultima_atividade if p else None
        # Qualquer sessão ativa com heartbeat recente aparece como online.
        if status=='DISPONIVEL' and (not last_activity or (now-last_activity).total_seconds()>90):
            status='OFFLINE'
        unread=unread_counts.get(u.id,0)
        last_at=u.last_message_at
        result.append({
            'id':u.id,'status':status,'name':u.get_full_name() or u.username,
            'unread':unread,'last_message_at':last_at.isoformat() if last_at else None,
            'last_message_from':u.last_message_from,
            '_sort_timestamp':last_at.timestamp() if last_at else 0,
        })
    # Disponíveis primeiro; dentro do status, mensagens recentes e não lidas.
    priority={'DISPONIVEL':0,'AUSENTE':1,'OFFLINE':2}
    result.sort(key=lambda x:(priority.get(x['status'],3),-x['_sort_timestamp'],-x['unread']))
    for item in result: item.pop('_sort_timestamp',None)
    mine=ChatPresenca.objects.filter(usuario=request.user).first()
    return JsonResponse({'contacts':result,'my_status':mine.status if mine else 'OFFLINE'})

@login_required
def chat_conversa(request, user_id):
    other=get_object_or_404(User,is_active=True,pk=user_id)
    if other.pk==request.user.pk: return JsonResponse({'ok':False},status=400)
    msgs=ChatMensagem.objects.filter(Q(remetente=request.user,destinatario=other)|Q(remetente=other,destinatario=request.user))
    # Marcar recebidas como lidas antes de construir a resposta.
    msgs.filter(remetente=other,lida_em__isnull=True).update(lida_em=timezone.now())
    since_id=request.GET.get('since_id')
    if since_id and since_id.isdigit():
        recent=list(msgs.filter(pk__gt=int(since_id)).order_by('pk')[:100])
    else:
        recent=list(msgs.order_by('-enviada_em','-pk')[:100]); recent.reverse()
    data=[{'id':m.id,'from':m.remetente_id,'text':m.texto,'time':m.enviada_em.strftime('%H:%M'),'read':bool(m.lida_em)} for m in recent]
    # Recibos de leitura atualizados são enviados incrementalmente, sem recarregar
    # toda a conversa a cada polling.
    read_updates=list(msgs.filter(remetente=request.user,lida_em__isnull=False).order_by('-pk').values_list('pk',flat=True)[:100])
    return JsonResponse({'messages':data,'read_updates':read_updates,'other':other.get_full_name() or other.username})

@login_required
@require_POST
def chat_enviar(request,user_id):
    other=get_object_or_404(User,is_active=True,pk=user_id)
    texto=request.POST.get('texto','').strip()
    if not texto: return JsonResponse({'ok':False,'error':'Mensagem vazia'},status=400)
    if len(texto)>4000: return JsonResponse({'ok':False,'error':'Mensagem muito longa'},status=400)
    msg=ChatMensagem.objects.create(remetente=request.user,destinatario=other,texto=texto)
    return JsonResponse({'ok':True,'id':msg.id})

def _normalizar_nome_monitoramento(nome):
    import unicodedata
    return ' '.join(unicodedata.normalize('NFKD',str(nome or '')).encode('ascii','ignore').decode().lower().split())

@login_required
@require_POST
def importar_alertas_campos_csv(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    arquivo=request.FILES.get('arquivo_csv')
    if not arquivo or not arquivo.name.lower().endswith('.csv'):
        messages.error(request,'Selecione o arquivo CSV de lançamentos do Diário Eletrônico.')
        return redirect('monitoramento_diario:importar')
    import csv, io, logging
    logger=logging.getLogger(__name__)
    try:
        raw=arquivo.read().decode('utf-8-sig')
        reader=csv.DictReader(io.StringIO(raw))
        required={'Professor atribuído','Turma','Componente','Dias Sem Lançamento'}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError('CSV não contém as colunas necessárias: Professor atribuído, Turma, Componente e Dias Sem Lançamento.')
        total=sum(1 for row in reader if any((v or '').strip() for v in row.values()))
        if total==0: raise ValueError('O arquivo não contém linhas de dados.')
        batch=ImportacaoAlertaCSV.objects.create(arquivo_nome=arquivo.name,importado_por=request.user,total_linhas=total,status='PENDENTE',csv_bruto=raw)
        messages.success(request,f'Arquivo recebido e validado: {total} linhas. O processamento foi separado em lotes para evitar timeout do servidor.')
        return redirect('monitoramento_diario:monitoramento_csv')
    except Exception as exc:
        logger.exception('Falha no recebimento do CSV de monitoramento')
        messages.error(request,f'Upload não concluído: {exc}')
        return redirect('monitoramento_diario:importar')

@login_required
@require_POST
def processar_lote_monitoramento_csv(request, pk):
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')

    import csv, io, hashlib, logging
    from django.db import transaction
    logger = logging.getLogger(__name__)

    try:
        # Todo o lote é atômico: se qualquer linha falhar, nenhuma linha/alerta
        # parcial do lote fica gravada e o cursor permanece no início do lote.
        with transaction.atomic():
            batch = get_object_or_404(ImportacaoAlertaCSV.objects.select_for_update(), pk=pk)
            if batch.status == 'CONCLUIDA':
                messages.info(request, 'Esta importação já foi concluída.')
                return redirect('monitoramento_diario:monitoramento_csv')

            reader = csv.DictReader(io.StringIO(batch.csv_bruto or ''))
            data_rows = [r for r in reader if any((v or '').strip() for v in r.values())]
            start = max(0, int(batch.cursor_processamento or 0))
            chunk = data_rows[start:start + 50]

            if not chunk:
                batch.status = 'CONCLUIDA'
                batch.processado_em = timezone.now()
                batch.csv_bruto = ''
                batch.erro_processamento = ''
                batch.save(update_fields=['status', 'processado_em', 'csv_bruto', 'erro_processamento'])
                messages.success(request, 'Importação concluída.')
                return redirect('monitoramento_diario:monitoramento_csv')

            professores = {}
            ambiguos = set()
            for prof in ProfessorMonitorado.objects.all():
                key = _normalizar_nome_monitoramento(prof.nome)
                if key in professores:
                    ambiguos.add(key)
                else:
                    professores[key] = prof

            # Vínculos manuais confirmados pela coordenação prevalecem sobre a
            # correspondência automática e resolvem nomes ambíguos em importações futuras.
            for vinculo_manual in VinculoManualMonitoramentoCSV.objects.select_related('professor').all():
                professores[vinculo_manual.nome_origem_normalizado] = vinculo_manual.professor
                ambiguos.discard(vinculo_manual.nome_origem_normalizado)

            rows_to_create = []
            new_alerts = 0
            linked = no_link = ambiguous_count = 0
            # Recuperação idempotente: linhas já registradas neste lote são ignoradas.
            origin_numbers = [start + i + 2 for i in range(len(chunk))]
            already = set(LinhaMonitoramentoCSV.objects.filter(
                importacao=batch, linha_origem__in=origin_numbers
            ).values_list('linha_origem', flat=True))

            for offset, row in enumerate(chunk, start=start + 1):
                if offset + 1 in already:
                    continue
                nome = (row.get('Professor atribuído') or '').strip()
                key = _normalizar_nome_monitoramento(nome)
                prof = professores.get(key)
                vinc = 'VINCULADO' if prof and key not in ambiguos else ('AMBIGUO' if key in ambiguos else 'NAO_VINCULADO')
                linked += vinc == 'VINCULADO'
                no_link += vinc == 'NAO_VINCULADO'
                ambiguous_count += vinc == 'AMBIGUO'

                escola = (row.get('Escola') or '').strip()
                etapa = (row.get('Etapa') or '').strip()
                turno = (row.get('Turno') or '').strip()
                turma = (row.get('Turma') or '').strip()
                comp = (row.get('Componente') or '').strip()
                last = (row.get('Data do Último Lançamento') or '').strip()
                days_raw = (row.get('Dias Sem Lançamento') or '').strip()
                pe = (row.get('Possui estudante elegível Pé de Meia?') or '').strip().upper()
                try:
                    days = int(float(days_raw.replace(',', '.')))
                except (ValueError, TypeError):
                    days = None

                alerts = []
                missing = []
                for label, value in [('Escola', escola), ('Etapa', etapa), ('Turno', turno),
                                    ('Turma', turma), ('Componente', comp), ('Professor atribuído', nome),
                                    ('Data do Último Lançamento', last), ('Dias Sem Lançamento', days_raw)]:
                    if not value:
                        missing.append(label)
                if missing:
                    alerts.append(('ATENCAO', 'Dados do diário precisam de conferência',
                                  'Campos ausentes: ' + ', '.join(missing) + '. Confira a atribuição no Diário Eletrônico.'))
                if days is not None:
                    if days >= 30:
                        alerts.append(('URGENTE', 'Diário sem lançamento há 30 dias ou mais',
                                      f'{turma} · {comp}: {days} dias sem lançamento. Último lançamento: {last or "não informado"}. Regularize e confira.'))
                    elif days >= 15:
                        alerts.append(('ATENCAO', 'Diário sem lançamento há 15 dias ou mais',
                                      f'{turma} · {comp}: {days} dias sem lançamento. Verifique os lançamentos.'))
                    elif days >= 7:
                        alerts.append(('INFO', 'Acompanhamento de lançamentos',
                                      f'{turma} · {comp}: {days} dias sem lançamento.'))
                if pe in ('SIM', 'S', 'TRUE', '1', 'YES'):
                    alerts.append(('INFO', 'Turma com estudante elegível ao Pé de Meia',
                                  f'{turma} · {comp}: confira e mantenha atualizados os registros necessários.'))

                created = 0
                if prof and vinc == 'VINCULADO':
                    context = f'{escola}|{etapa}|{turno}|{turma}|{comp}|{last}|{pe}'
                    for level, title, msg in alerts:
                        sig = hashlib.sha256((_normalizar_nome_monitoramento(context) + '|' + level + '|' + title + '|' + _normalizar_nome_monitoramento(msg)).encode()).hexdigest()
                        alert, was_created = AlertaCampoDiario.objects.get_or_create(
                            professor=prof, assinatura=sig,
                            defaults={'importacao_csv': batch, 'escola': escola, 'etapa': etapa,
                                     'turno': turno, 'turma': turma, 'componente': comp,
                                     'ultimo_lancamento': last, 'dias_sem_lancamento': days,
                                     'pe_de_meia': pe, 'nivel': level, 'titulo': title, 'mensagem': msg}
                        )
                        if was_created:
                            created += 1
                            new_alerts += 1
                        elif alert.importacao_csv_id is None:
                            alert.importacao_csv = batch
                            alert.save(update_fields=['importacao_csv'])

                notif = 'CRIADA' if created else ('ATUALIZADA' if prof and vinc == 'VINCULADO' and alerts else ('SEM_ALERTA' if prof and vinc == 'VINCULADO' else ('AMBIGUO' if vinc == 'AMBIGUO' else 'SEM_VINCULO')))
                nivel = 'URGENTE' if days is not None and days >= 30 else ('ATENCAO' if (days is not None and days >= 15) or missing else ('INFO' if (days is not None and days >= 7) or pe in ('SIM', 'S', 'TRUE', '1', 'YES') else ''))
                detail = 'Correspondência exata pelo nome normalizado' if vinc == 'VINCULADO' else ('Nome duplicado; vínculo automático bloqueado' if vinc == 'AMBIGUO' else 'Professor não localizado no cadastro')
                rows_to_create.append(LinhaMonitoramentoCSV(
                    importacao=batch, linha_origem=offset + 1, escola=escola, etapa=etapa,
                    turno=turno, turma=turma, componente=comp, professor_nome=nome,
                    professor=prof if vinc == 'VINCULADO' else None,
                    data_ultimo_lancamento=last, dias_sem_lancamento=days, pe_de_meia=pe,
                    status_vinculo=vinc, status_notificacao=notif,
                    alertas_gerados=len(alerts) if vinc == 'VINCULADO' else 0,
                    nivel_alerta=nivel, detalhe_vinculo=detail
                ))

            if rows_to_create:
                LinhaMonitoramentoCSV.objects.bulk_create(rows_to_create, ignore_conflicts=True)
            batch.cursor_processamento = min(start + len(chunk), len(data_rows))
            batch.total_vinculados += linked
            batch.total_nao_vinculados += no_link
            batch.total_ambiguos += ambiguous_count
            batch.total_alertas_novos += new_alerts
            batch.status = 'PROCESSANDO' if batch.cursor_processamento < len(data_rows) else 'CONCLUIDA'
            batch.erro_processamento = ''
            if batch.status == 'CONCLUIDA':
                batch.processado_em = timezone.now()
                batch.csv_bruto = ''
            batch.save(update_fields=['cursor_processamento', 'total_vinculados', 'total_nao_vinculados',
                                    'total_ambiguos', 'total_alertas_novos', 'status',
                                    'processado_em', 'csv_bruto', 'erro_processamento'])
            messages.success(request, f'Lote processado: {batch.cursor_processamento}/{batch.total_linhas} linhas. ' + ('Importação concluída.' if batch.status == 'CONCLUIDA' else 'Clique em Processar próximo lote para continuar.'))

    except Exception as exc:
        logger.exception('Falha no processamento do lote CSV %s', pk)
        # O bloco atômico já reverteu os registros parciais; cursor não avança.
        ImportacaoAlertaCSV.objects.filter(pk=pk).update(status='ERRO', erro_processamento=str(exc))
        messages.error(request, 'Falha ao processar o lote. Nenhuma alteração parcial foi mantida. O lote pode ser tentado novamente; consulte os logs técnicos.')
    return redirect('monitoramento_diario:monitoramento_csv')

@login_required
def monitoramento_csv(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    batch=ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
    rows=LinhaMonitoramentoCSV.objects.select_related('professor','importacao')
    if batch and request.GET.get('historico')!='todos': rows=rows.filter(importacao=batch)
    q=request.GET.get('q','').strip(); professor_id=request.GET.get('professor','').strip(); turno=request.GET.get('turno','').strip(); turma=request.GET.get('turma','').strip(); vinculo=request.GET.get('vinculo','').strip(); notif=request.GET.get('notificacao','').strip(); nivel=request.GET.get('nivel','').strip()
    if professor_id: rows=rows.filter(professor_id=professor_id)
    if q: rows=rows.filter(Q(professor_nome__icontains=q)|Q(professor__nome__icontains=q)|Q(componente__icontains=q)|Q(escola__icontains=q))
    if turno: rows=rows.filter(turno__icontains=turno)
    if turma: rows=rows.filter(turma__icontains=turma)
    if vinculo: rows=rows.filter(status_vinculo=vinculo)
    if notif: rows=rows.filter(status_notificacao=notif)
    if nivel: rows=rows.filter(nivel_alerta=nivel)
    total=rows.count(); linked=rows.filter(status_vinculo='VINCULADO').count(); no_link=rows.filter(status_vinculo='NAO_VINCULADO').count(); ambiguous=rows.filter(status_vinculo='AMBIGUO').count()
    paginator=Paginator(rows,50); page=paginator.get_page(request.GET.get('page') or 1)
    opts= LinhaMonitoramentoCSV.objects.filter(importacao=batch) if batch else LinhaMonitoramentoCSV.objects.none()
    return render(request,'monitoramento_diario/monitoramento_csv.html',{'batch':batch,'rows':page,'page':page,'total':total,'linked':linked,'no_link':no_link,'ambiguous':ambiguous,'new_alerts':rows.aggregate(total=Count('alertas_gerados'))['total'] if False else rows.aggregate(total=Count('id'))['total'],'q':q,'professor_id':professor_id,'turno':turno,'turma':turma,'vinculo':vinculo,'notif':notif,'nivel':nivel,'turnos':opts.values_list('turno',flat=True).distinct().order_by('turno'),'turmas':opts.values_list('turma',flat=True).distinct().order_by('turma'),'imports':ImportacaoAlertaCSV.objects.all()[:12], 'professores_opcoes': ProfessorMonitorado.objects.order_by('nome')})

@login_required
def exportar_monitoramento_csv(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    import csv
    from django.http import HttpResponse
    qs=LinhaMonitoramentoCSV.objects.select_related('professor','importacao')
    for field,param in [('professor_nome','q'),('turno','turno'),('turma','turma'),('status_vinculo','vinculo'),('status_notificacao','notificacao'),('nivel_alerta','nivel')]:
        val=request.GET.get(param,'').strip()
        if val:
            qs=qs.filter(**({f'{field}__icontains':val} if field in ('professor_nome','turno','turma') else {field:val}))
    if request.GET.get('q'):
        q=request.GET.get('q').strip(); qs=qs.filter(Q(professor_nome__icontains=q)|Q(professor__nome__icontains=q)|Q(componente__icontains=q)|Q(escola__icontains=q))
    if request.GET.get('historico')!='todos':
        latest=ImportacaoAlertaCSV.objects.order_by('-importado_em').first()
        qs=qs.filter(importacao=latest) if latest else qs.none()
    response=HttpResponse(content_type='text/csv; charset=utf-8-sig'); response['Content-Disposition']='attachment; filename="geredu_monitoramento_diario_professores.csv"'
    writer=csv.writer(response,delimiter=';'); writer.writerow(['Importação','Linha','Professor na planilha','Professor vinculado','Escola','Etapa','Turno','Turma','Componente','Último lançamento','Dias sem lançamento','Pé de Meia','Vínculo','Status notificação interna','Alertas','Nível','Diagnóstico'])
    for r in qs:
        writer.writerow([r.importacao.arquivo_nome,r.linha_origem,r.professor_nome,r.professor.nome if r.professor else '',r.escola,r.etapa,r.turno,r.turma,r.componente,r.data_ultimo_lancamento,r.dias_sem_lancamento,r.pe_de_meia,r.get_status_vinculo_display(),r.get_status_notificacao_display(),r.alertas_gerados,r.nivel_alerta,r.detalhe_vinculo])
    return response



@login_required
def planejamento_aulas_professor(request):
    """Área do professor: lança somente nas atribuições oficiais da coordenação.

    A carga semanal é sempre obtida de AtribuicaoDisciplinaTurma. O formulário
    não precisa reenviar turma, disciplina ou aulas_semanais: envia apenas o ID
    do planejamento e os valores dos bimestres.
    """
    if request.user.perfil != 'MONITORAMENTO':
        if coordenacao(request.user):
            return redirect('monitoramento_diario:painel_aulas_coord')
        return HttpResponseForbidden('Acesso restrito.')
    professor = getattr(request.user, 'monitoramento_professor', None)
    if not professor:
        return render(request, 'monitoramento_diario/sem_vinculo.html')
    try:
        ano = int(request.GET.get('ano') or timezone.localdate().year)
    except (TypeError, ValueError):
        ano = timezone.localdate().year

    # Atribuição oficial é a fonte de verdade para turma, disciplina e carga semanal.
    atribuicoes = list(AtribuicaoDisciplinaTurma.objects.filter(
        professor=professor, ativa=True, turma__ano_letivo=ano
    ).select_related('turma').order_by('turma__ano_escolar', 'turma__nome', 'componente'))
    chaves_ativas = set()
    planos_existentes = {
        (p.turma, p.componente): p
        for p in PlanejamentoAulasProfessor.objects.filter(professor=professor, ano=ano)
    }
    criar = []
    atualizar = []
    for atribuicao in atribuicoes:
        turma_nome = str(atribuicao.turma)
        chave = (turma_nome, atribuicao.componente)
        chaves_ativas.add(chave)
        plano = planos_existentes.get(chave)
        if plano is None:
            criar.append(PlanejamentoAulasProfessor(
                professor=professor, ano=ano, turma=turma_nome,
                componente=atribuicao.componente,
                aulas_semanais=atribuicao.aulas_semanais,
            ))
        elif plano.aulas_semanais != atribuicao.aulas_semanais:
            plano.aulas_semanais = atribuicao.aulas_semanais
            plano.atualizado_em = timezone.now()
            atualizar.append(plano)
    if criar:
        PlanejamentoAulasProfessor.objects.bulk_create(criar, ignore_conflicts=True, batch_size=300)
    if atualizar:
        PlanejamentoAulasProfessor.objects.bulk_update(atualizar, ['aulas_semanais', 'atualizado_em'], batch_size=300)

    if request.method == 'POST':
        try:
            planejamento_id = request.POST.get('planejamento')
            if not planejamento_id:
                raise ValueError('Não foi identificada a atribuição que será lançada. Atualize a página e tente novamente.')
            with transaction.atomic():
                plan = get_object_or_404(
                    PlanejamentoAulasProfessor.objects.select_for_update(),
                    pk=planejamento_id, professor=professor, ano=ano,
                )
                chave = (plan.turma, plan.componente)
                atribuicao = next((a for a in atribuicoes
                    if (str(a.turma), a.componente) == chave), None)
                if atribuicao is None:
                    raise ValueError('Esta turma/disciplina não possui atribuição ativa para você. Solicite a conferência à coordenação.')

                # Não aceitar carga horária enviada pelo navegador: usar o valor oficial.
                semanal_oficial = int(atribuicao.aulas_semanais)
                if plan.aulas_semanais != semanal_oficial:
                    plan.aulas_semanais = semanal_oficial
                    plan.save(update_fields=['aulas_semanais', 'atualizado_em'])

                acao = request.POST.get('acao') or ('enviar' if request.POST.get('enviar') else 'salvar')
                # A seleção agora é explícita por exclusão: todos os bimestres
                # editáveis são enviados, exceto aqueles marcados como 'Não enviar'.
                # Isso evita exigir que o professor marque manualmente cada período.
                nao_enviar = {
                    int(valor) for valor in request.POST.getlist('nao_enviar_bimestre')
                    if str(valor).isdigit() and 1 <= int(valor) <= 4
                }
                bimestres_editaveis = set()
                for numero in range(1, 5):
                    registro_atual = RegistroAulasBimestre.objects.filter(
                        planejamento_id=planejamento_id, bimestre=numero
                    ).only('status_conferencia').first()
                    if not registro_atual or registro_atual.status_conferencia != 'APROVADO':
                        bimestres_editaveis.add(numero)
                selecionados = bimestres_editaveis - nao_enviar
                registros_alterados = []
                bimestres_enviados = []
                for b in range(1, 5):
                    campo = f'b{b}'
                    if campo not in request.POST:
                        continue
                    # Ao enviar, somente os bimestres marcados pelo professor
                    # entram na fila. Os demais mantêm integralmente seu status.
                    if acao == 'enviar' and b not in selecionados:
                        continue
                    try:
                        valor = int(request.POST.get(campo) or 0)
                    except (TypeError, ValueError):
                        raise ValueError(f'Informe um número válido de aulas no {b}º bimestre.')
                    if valor < 0:
                        raise ValueError('A quantidade de aulas lançadas não pode ser negativa.')
                    reg, criado = RegistroAulasBimestre.objects.select_for_update().get_or_create(
                        planejamento=plan, bimestre=b
                    )
                    if reg.status_conferencia == 'APROVADO':
                        continue
                    justificativa = (request.POST.get(f'justificativa{b}') or '').strip()
                    alterado = criado or reg.aulas_lancadas != valor or reg.justificativa != justificativa
                    if alterado:
                        reg.aulas_lancadas = valor
                        reg.justificativa = justificativa
                        # Uma edição posterior a envio/devolução retorna somente
                        # este bimestre para rascunho; os demais não são afetados.
                        if acao == 'salvar':
                            reg.status_conferencia = 'RASCUNHO'
                        reg.save(update_fields=['aulas_lancadas', 'justificativa', 'status_conferencia', 'atualizado_em'])
                        registros_alterados.append(reg)
                    if acao == 'enviar':
                        reg.status_conferencia = 'ENVIADO'
                        reg.save(update_fields=['status_conferencia', 'atualizado_em'])
                        bimestres_enviados.append(b)

                if registros_alterados or bimestres_enviados:
                    ValidacaoFechamentoProfessor.objects.filter(professor=professor,ano=ano,ativo=True).update(ativo=False)
                if acao == 'enviar':
                    if not selecionados:
                        messages.error(request, "Todos os bimestres estão marcados como Não enviar. Desmarque pelo menos um para encaminhar.")
                    elif not bimestres_enviados:
                        messages.warning(request, 'Nenhum dos bimestres selecionados pôde ser enviado. Verifique se já estão aprovados.')
                    else:
                        lista = ', '.join(f'{b}º' for b in bimestres_enviados)
                        messages.success(request, f'{lista} bimestre(s) enviado(s) à coordenação. Os demais permaneceram com seus status atuais.')
                else:
                    messages.success(request, 'Rascunhos salvos. Os bimestres enviados ou aprovados sem alterações mantiveram seus status.')
        except ValueError as exc:
            messages.error(request, str(exc))
        return redirect(f'{request.path}?ano={ano}')

    planos = list(PlanejamentoAulasProfessor.objects.filter(
        professor=professor, ano=ano
    ).prefetch_related('bimestres').order_by('turma', 'componente'))
    # Não exibir planejamentos órfãos/inativos no formulário, mas preservar seus dados.
    planos = [p for p in planos if (p.turma, p.componente) in chaves_ativas]
    total_previstas = total_lancadas = total_confirmadas = 0
    aguardando = devolvidos = 0
    alertas_turmas = {}
    for plan in planos:
        registros = {r.bimestre: r for r in plan.bimestres.all()}
        plan.registros = registros
        plan.bimestre_items = [(b, registros.get(b)) for b in range(1, 5)]
        plan.total_lancado = sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in registros.values())
        plan.total_confirmado = sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in registros.values() if r.status_conferencia == 'APROVADO')
        plan.total_ajuste_coordenacao = sum(r.aulas_ajuste_coordenacao for r in registros.values())
        plan.percentual = round(plan.total_lancado * 100 / plan.aulas_previstas_ano, 1) if plan.aulas_previstas_ano else 0
        plan.percentual_confirmado = round(plan.total_confirmado * 100 / plan.aulas_previstas_ano, 1) if plan.aulas_previstas_ano else 0
        plan.status_resumo = 'AJUSTE' if any(r.status_conferencia == 'AJUSTE' for r in registros.values()) else ('ENVIADO' if any(r.status_conferencia == 'ENVIADO' for r in registros.values()) else ('APROVADO' if len([r for r in registros.values() if r.status_conferencia == 'APROVADO']) == 4 else 'RASCUNHO'))
        total_previstas += plan.aulas_previstas_ano
        total_lancadas += plan.total_lancado
        total_confirmadas += plan.total_confirmado
        aguardando += sum(r.status_conferencia == 'ENVIADO' for r in registros.values())
        devolvidos += sum(r.status_conferencia == 'AJUSTE' for r in registros.values())
        alertas_turmas.setdefault(plan.turma, {'previstas': 0, 'lancadas': 0})
        alertas_turmas[plan.turma]['previstas'] += plan.aulas_previstas_ano
        alertas_turmas[plan.turma]['lancadas'] += plan.total_lancado
    for turma, dados in alertas_turmas.items():
        dados['percentual'] = round(dados['lancadas'] * 100 / dados['previstas'], 1) if dados['previstas'] else 0
    from busca_ativa.models import CalendarioEscolar
    calendario = CalendarioEscolar.objects.filter(ativo=True).order_by('-data_fim_letivo').first()
    return render(request, 'monitoramento_diario/planejamento_aulas_professor.html', {
        'professor': professor, 'planos': planos, 'ano': ano, 'calendario': calendario,
        'total_previstas': total_previstas, 'total_lancadas': total_lancadas,
        'total_ajuste_coordenacao': sum(getattr(p, 'total_ajuste_coordenacao', 0) for p in planos),
        'total_confirmadas': total_confirmadas,
        'percentual_lancado': round(total_lancadas * 100 / total_previstas, 1) if total_previstas else 0,
        'percentual_confirmado': round(total_confirmadas * 100 / total_previstas, 1) if total_previstas else 0,
        'aguardando': aguardando, 'devolvidos': devolvidos,
        'alertas_turmas': [(nome, dados) for nome, dados in alertas_turmas.items() if dados['percentual'] < 85],
    })



@login_required
def disciplinas_catalogo(request):
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    if request.method == 'POST':
        acao = request.POST.get('acao', 'salvar')
        pk = request.POST.get('disciplina_id')
        if acao in ('excluir', 'reativar'):
            obj = get_object_or_404(DisciplinaCatalogo, pk=pk)
            obj.ativa = (acao == 'reativar')
            obj.save(update_fields=['ativa'])
            messages.success(request, 'Situação da disciplina atualizada. O histórico de atribuições foi preservado.')
            return redirect('monitoramento_diario:disciplinas_catalogo')
        nome = ' '.join(request.POST.get('nome', '').split())
        etapas = [e for e in request.POST.getlist('etapas') if e in ('EF', 'EM')]
        if not nome or not etapas:
            messages.error(request, 'Informe o nome e selecione ao menos uma etapa.')
            return redirect('monitoramento_diario:disciplinas_catalogo')
        obj = get_object_or_404(DisciplinaCatalogo, pk=pk) if pk else None
        duplicada = DisciplinaCatalogo.objects.filter(nome__iexact=nome).exclude(pk=obj.pk if obj else None).exists()
        if duplicada:
            messages.error(request, 'Já existe uma disciplina com esse nome.')
        elif obj:
            obj.nome, obj.etapas = nome, etapas
            obj.save(update_fields=['nome', 'etapas'])
            messages.success(request, 'Disciplina atualizada.')
        else:
            DisciplinaCatalogo.objects.create(nome=nome, etapas=etapas, criada_por=request.user)
            messages.success(request, 'Disciplina cadastrada.')
        return redirect('monitoramento_diario:disciplinas_catalogo')
    editar = DisciplinaCatalogo.objects.filter(pk=request.GET.get('editar')).first() if request.GET.get('editar') else None
    return render(request, 'monitoramento_diario/disciplinas_catalogo.html', {
        'disciplinas': DisciplinaCatalogo.objects.all(), 'editar': editar,
    })


@login_required
def atribuicoes_disciplinas(request):
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    from turmas.models import Turma
    if request.method == 'POST':
        acao = request.POST.get('acao', 'salvar')
        if acao == 'distribuir_quadro':
            turma = get_object_or_404(Turma, pk=request.POST.get('turma_id'))
            disciplina = get_object_or_404(DisciplinaCatalogo, pk=request.POST.get('disciplina_id'), ativa=True)
            try:
                semanal = int(request.POST.get('aulas_semanais') or 0)
            except (TypeError, ValueError):
                semanal = 0
            if semanal not in range(1, 41):
                messages.error(request, 'Informe de 1 a 40 aulas semanais.')
            elif turma.etapa in ('EF', 'EM') and turma.etapa not in (disciplina.etapas or []):
                messages.error(request, 'Esta disciplina não está habilitada para a etapa da turma.')
            else:
                existente = AtribuicaoDisciplinaTurma.objects.filter(
                    turma=turma, componente__iexact=disciplina.nome, ativa=True
                ).first()
                if existente:
                    existente.aulas_semanais = semanal
                    existente.save(update_fields=['aulas_semanais', 'atualizado_em'])
                    messages.success(request, f'{disciplina.nome} atualizada em {turma}.')
                else:
                    AtribuicaoDisciplinaTurma.objects.create(
                        turma=turma, professor=None, componente=disciplina.nome,
                        aulas_semanais=semanal, ativa=True, criado_por=request.user
                    )
                    messages.success(request, f'{disciplina.nome} adicionada a {turma}.')
            return redirect('monitoramento_diario:atribuicoes_disciplinas')
        if acao in ('copiar_turma', 'migrar_turma'):
            origem = get_object_or_404(Turma, pk=request.POST.get('origem_turma_id'))
            destinos = list(Turma.objects.filter(pk__in=request.POST.getlist('destinos')))
            if not destinos:
                messages.error(request, 'Selecione ao menos uma turma de destino.')
            elif acao == 'copiar_turma' and any(
                d.etapa != origem.etapa or d.ano_escolar != origem.ano_escolar or d.ano_letivo != origem.ano_letivo
                for d in destinos
            ):
                messages.error(request, 'A cópia rápida aceita somente turmas da mesma etapa, série e ano letivo. Para outras séries, use Migrar espelho.')
            else:
                base = AtribuicaoDisciplinaTurma.objects.filter(turma=origem, ativa=True)
                total = 0
                for destino in destinos:
                    for item in base:
                        disciplina = DisciplinaCatalogo.objects.filter(nome__iexact=item.componente, ativa=True).first()
                        if disciplina and destino.etapa in ('EF', 'EM') and destino.etapa not in (disciplina.etapas or []):
                            continue
                        obj = AtribuicaoDisciplinaTurma.objects.filter(
                            turma=destino, componente__iexact=item.componente, ativa=True
                        ).first()
                        if obj:
                            obj.professor = item.professor
                            obj.aulas_semanais = item.aulas_semanais
                            obj.save(update_fields=['professor', 'aulas_semanais', 'atualizado_em'])
                        else:
                            AtribuicaoDisciplinaTurma.objects.create(
                                turma=destino, componente=item.componente, professor=item.professor,
                                aulas_semanais=item.aulas_semanais, ativa=True, criado_por=request.user
                            )
                        total += 1
                messages.success(request, f'{total} distribuição(ões) copiadas para {len(destinos)} turma(s).')
            return redirect('monitoramento_diario:atribuicoes_disciplinas')
        if acao == 'atribuir_professor':
            atribuicao = get_object_or_404(AtribuicaoDisciplinaTurma, pk=request.POST.get('atribuicao_id'))
            atribuicao.professor = get_object_or_404(ProfessorMonitorado, pk=request.POST.get('professor_id'))
            atribuicao.save(update_fields=['professor', 'atualizado_em'])
            messages.success(request, f'Professor vinculado à turma {atribuicao.turma}.')
            return redirect('monitoramento_diario:atribuicoes_disciplinas')
        if acao in ('editar', 'excluir', 'reativar'):
            atribuicao = get_object_or_404(AtribuicaoDisciplinaTurma, pk=request.POST.get('atribuicao_id'))
            if acao == 'excluir':
                atribuicao.ativa = False
                atribuicao.save(update_fields=['ativa', 'atualizado_em'])
                messages.success(request, 'Atribuição desativada; o histórico foi preservado.')
            elif acao == 'reativar':
                atribuicao.ativa = True
                atribuicao.save(update_fields=['ativa', 'atualizado_em'])
                messages.success(request, 'Atribuição reativada.')
            else:
                atribuicao.professor = ProfessorMonitorado.objects.filter(pk=request.POST.get('professor')).first()
                atribuicao.aulas_semanais = int(request.POST.get('aulas_semanais') or 0)
                atribuicao.save(update_fields=['professor', 'aulas_semanais', 'atualizado_em'])
                messages.success(request, 'Atribuição atualizada.')
            return redirect('monitoramento_diario:atribuicoes_disciplinas')
        turma_ids = request.POST.getlist('turmas')
        disciplina = get_object_or_404(DisciplinaCatalogo, pk=request.POST.get('disciplina'), ativa=True)
        professor = ProfessorMonitorado.objects.filter(pk=request.POST.get('professor')).first() if request.POST.get('professor') else None
        try:
            semanal = int(request.POST.get('aulas_semanais', '0'))
        except (TypeError, ValueError):
            semanal = 0
        turmas_validas = list(Turma.objects.filter(pk__in=turma_ids))
        if not turmas_validas or semanal not in range(1, 41):
            messages.error(request, 'Selecione ao menos uma turma e informe de 1 a 40 aulas semanais.')
        elif any(t.etapa in ('EF', 'EM') and t.etapa not in (disciplina.etapas or []) for t in turmas_validas):
            messages.error(request, 'A disciplina não está habilitada para a etapa de uma ou mais turmas.')
        else:
            criadas = 0
            for turma in turmas_validas:
                existentes = AtribuicaoDisciplinaTurma.objects.filter(turma=turma, componente__iexact=disciplina.nome, ativa=True)
                atual = existentes.first()
                if atual:
                    atual.professor = professor
                    atual.aulas_semanais = semanal
                    atual.save(update_fields=['professor', 'aulas_semanais', 'atualizado_em'])
                else:
                    AtribuicaoDisciplinaTurma.objects.create(turma=turma, professor=professor, componente=disciplina.nome, aulas_semanais=semanal, ativa=True, criado_por=request.user)
                    criadas += 1
            messages.success(request, f'Distribuição aplicada a {len(turmas_validas)} turma(s). {criadas} novo(s) vínculo(s).')
        return redirect('monitoramento_diario:atribuicoes_disciplinas')
    atribuicoes = list(AtribuicaoDisciplinaTurma.objects.select_related('turma', 'professor').order_by('professor__nome', 'turma__ano_letivo', 'turma__ano_escolar', 'turma__nome', 'componente'))
    grupos = {}
    for a in atribuicoes:
        chave = a.professor.nome if a.professor_id else 'SEM PROFESSOR ATRIBUÍDO'
        grupos.setdefault(chave, []).append(a)
    return render(request, 'monitoramento_diario/atribuicoes_disciplinas.html', {
        'turmas': Turma.objects.order_by('-ano_letivo', 'etapa', 'ano_escolar', 'nome'),
        'professores': ProfessorMonitorado.objects.order_by('nome'),
        'disciplinas': DisciplinaCatalogo.objects.filter(ativa=True),
        'atribuicoes': atribuicoes, 'grupos_atribuicoes': grupos.items(),
        'editar': AtribuicaoDisciplinaTurma.objects.filter(pk=request.GET.get('editar')).select_related('professor').first() if request.GET.get('editar') else None,
        'turmas_quadro': Turma.objects.prefetch_related('atribuicoes_componentes').order_by('-ano_letivo', 'etapa', 'ano_escolar', 'nome'),
    })


@login_required
def atribuicao_professores(request):
    """Atribuição visual de docentes, organizada por turma e disciplina."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')

    if request.method == 'POST':
        acao = request.POST.get('acao')
        atribuicao = get_object_or_404(
            AtribuicaoDisciplinaTurma.objects.select_related('turma', 'professor'),
            pk=request.POST.get('atribuicao_id'),
            ativa=True,
        )
        if acao == 'atribuir_professor':
            professor = get_object_or_404(ProfessorMonitorado, pk=request.POST.get('professor_id'))
            atribuicao.professor = professor
            atribuicao.save(update_fields=['professor', 'atualizado_em'])
            mensagem = f'{professor.nome} atribuído(a) a {atribuicao.componente} — {atribuicao.turma}.'
        elif acao == 'remover_professor':
            atribuicao.professor = None
            atribuicao.save(update_fields=['professor', 'atualizado_em'])
            mensagem = 'Professor removido. A disciplina e a carga horária foram preservadas.'
        else:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'erro': 'Ação de atribuição inválida.'}, status=400)
            messages.error(request, 'Ação de atribuição inválida.')
            return redirect('monitoramento_diario:atribuicao_professores')

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'ok': True,
                'atribuicao_id': atribuicao.pk,
                'professor_id': atribuicao.professor_id,
                'professor_nome': atribuicao.professor.nome if atribuicao.professor_id else '',
                'mensagem': mensagem,
            })
        messages.success(request, mensagem)
        return redirect('monitoramento_diario:atribuicao_professores')

    qs_atribuicoes = (
        AtribuicaoDisciplinaTurma.objects.filter(ativa=True)
        .select_related('turma', 'professor')
        .order_by('componente')
    )
    turmas_quadro = (
        Turma.objects.filter(atribuicoes_componentes__ativa=True)
        .distinct()
        .order_by('ano_letivo', 'etapa', 'ano_escolar', 'nome')
        .prefetch_related(Prefetch('atribuicoes_componentes',
            queryset=qs_atribuicoes, to_attr='atribuicoes_ativas'))
    )
    professores = ProfessorMonitorado.objects.order_by('nome')
    total_vinculos = qs_atribuicoes.count()
    pendentes = qs_atribuicoes.filter(professor__isnull=True).count()
    return render(request, 'monitoramento_diario/atribuicao_professores.html', {
        'turmas_quadro': turmas_quadro,
        'professores': professores,
        'total_vinculos': total_vinculos,
        'pendentes': pendentes,
        'total_turmas': turmas_quadro.count(),
    })



@login_required
def atualizar_atuacao(request):
    if coordenacao(request.user):
        return redirect('monitoramento_diario:painel')
    if request.user.perfil not in ('MONITORAMENTO', 'PROF'):
        return HttpResponseForbidden('Acesso restrito ao professor.')
    professor = professor_monitorado_usuario(request.user)
    if not professor:
        return render(request, 'monitoramento_diario/sem_vinculo.html')
    from turmas.models import Turma
    if request.method == 'POST':
        atuacoes, erro = _ler_atuacoes_post(request)
        if erro:
            messages.error(request, erro)
        else:
            with transaction.atomic():
                _salvar_atuacoes_disciplina_turma(professor, atuacoes)
                # Mantém os relacionamentos antigos para compatibilidade com telas anteriores.
                atuacao, _ = AtuacaoProfessor.objects.get_or_create(professor=professor)
                disciplina_ids = [x['disciplina'] for x in atuacoes]
                turma_ids = sorted({tid for x in atuacoes for tid in x['turmas']})
                atuacao.disciplinas.set(DisciplinaCatalogo.objects.filter(pk__in=disciplina_ids))
                atuacao.turmas.set(Turma.objects.filter(pk__in=turma_ids))
            messages.success(request, 'Sua atuação foi salva por disciplina e turma. A coordenação poderá conferir cada vínculo individualmente.')
            return redirect('monitoramento_diario:meu_painel')
    atuacoes_salvas = {}
    for rel in AtuacaoDisciplinaTurma.objects.filter(professor=professor, ativa=True):
        atuacoes_salvas.setdefault(str(rel.disciplina_id), []).append(rel.turma_id)
    disciplinas = list(DisciplinaCatalogo.objects.filter(ativa=True).order_by('nome').values('id','nome','etapas'))
    turmas = list(Turma.objects.order_by('-ano_letivo','etapa','ano_escolar','nome').values('id','etapa','ano_escolar','nome','turno','ano_letivo'))
    return render(request, 'monitoramento_diario/atualizar_atuacao.html', {
        'professor': professor, 'disciplinas_json': disciplinas, 'turmas_json': turmas,
        'atuacoes_salvas_json': atuacoes_salvas,
    })


@login_required
@require_POST
def corrigir_vinculo_csv_manual(request):
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    nome_origem = ' '.join(request.POST.get('nome_origem', '').split())
    professor = get_object_or_404(ProfessorMonitorado, pk=request.POST.get('professor_id'))
    if not nome_origem:
        messages.error(request, 'Nome de origem não informado.')
        return redirect('monitoramento_diario:monitoramento_csv')
    normalizado = _normalizar_nome_monitoramento(nome_origem)
    VinculoManualMonitoramentoCSV.objects.update_or_create(
        nome_origem_normalizado=normalizado,
        defaults={'nome_origem': nome_origem, 'professor': professor,
                  'observacao': request.POST.get('observacao', '').strip(),
                  'atualizado_por': request.user}
    )
    atualizadas = 0
    for linha in LinhaMonitoramentoCSV.objects.filter(professor__isnull=True):
        if _normalizar_nome_monitoramento(linha.professor_nome) == normalizado:
            linha.professor = professor
            linha.status_vinculo = 'VINCULADO'
            linha.detalhe_vinculo = 'Vínculo manual confirmado pela coordenação.'
            linha.save(update_fields=['professor', 'status_vinculo', 'detalhe_vinculo'])
            atualizadas += 1
    messages.success(request, f'Vínculo manual salvo. {atualizadas} linha(s) atualizadas.')
    return redirect('monitoramento_diario:monitoramento_csv')


@login_required
@require_POST
def conferir_aulas_bimestre(request, registro_id):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    reg = get_object_or_404(RegistroAulasBimestre.objects.select_related('planejamento'), pk=registro_id)
    acao = request.POST.get('acao')
    if acao == 'aprovar':
        if reg.status_conferencia == 'RASCUNHO' and reg.aulas_ajuste_coordenacao <= 0:
            messages.error(request, 'Este diário ainda não foi enviado pelo professor e não possui lançamento incorporado pela coordenação.')
            return redirect(f"{reverse('monitoramento_diario:painel_aulas_coord')}?ano={reg.planejamento.ano}#lista-professores-conferencia")
        reg.status_conferencia = 'APROVADO'; reg.conferido_por = request.user; reg.conferido_em = timezone.now()
    elif acao == 'devolver':
        reg.status_conferencia = 'AJUSTE'; reg.conferido_por = request.user; reg.conferido_em = timezone.now()
        reg.diario_conferido = False; reg.diario_conferido_por = None; reg.diario_conferido_em = None
    else:
        messages.error(request, 'Ação de conferência inválida.')
        return redirect('monitoramento_diario:painel_aulas_coord')
    nota_conferencia = (request.POST.get('observacao', '') or '').strip()
    if nota_conferencia:
        carimbo = timezone.localtime().strftime('%d/%m/%Y %H:%M')
        responsavel = request.user.get_full_name() or request.user.username
        linha = f'Conferência {reg.get_status_conferencia_display()} em {carimbo} por {responsavel}: {nota_conferencia}'
        reg.observacao_coordenacao = '\n'.join(x for x in [reg.observacao_coordenacao.strip(), linha] if x)
    reg.save(update_fields=['status_conferencia','conferido_por','conferido_em','observacao_coordenacao','diario_conferido','diario_conferido_por','diario_conferido_em','atualizado_em'])
    ValidacaoFechamentoProfessor.objects.filter(professor=reg.planejamento.professor,ano=reg.planejamento.ano,ativo=True).update(ativo=False)
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        planos_prof = PlanejamentoAulasProfessor.objects.filter(
            professor_id=reg.planejamento.professor_id, ano=reg.planejamento.ano
        ).prefetch_related('bimestres')
        total_lancado_prof = total_confirmado_prof = total_previsto_prof = 0
        for plano_prof in planos_prof:
            total_previsto_prof += plano_prof.aulas_previstas_ano
            for registro_prof in plano_prof.bimestres.all():
                total_lancado_prof += registro_prof.aulas_lancadas + registro_prof.aulas_ajuste_coordenacao
                if registro_prof.status_conferencia == 'APROVADO':
                    total_confirmado_prof += registro_prof.aulas_lancadas + registro_prof.aulas_ajuste_coordenacao
        return JsonResponse({
            'ok': True, 'registro_id': reg.pk, 'status': reg.status_conferencia,
            'status_label': reg.get_status_conferencia_display(),
            'observacao': reg.observacao_coordenacao,
            'professor_id': reg.planejamento.professor_id,
            'aulas_lancadas': reg.aulas_lancadas + reg.aulas_ajuste_coordenacao,
            'total_lancado_prof': total_lancado_prof,
            'total_confirmado_prof': total_confirmado_prof,
            'percentual_prof': round(total_lancado_prof * 100 / total_previsto_prof, 1) if total_previsto_prof else 0,
            'percentual_confirmado_prof': round(total_confirmado_prof * 100 / total_previsto_prof, 1) if total_previsto_prof else 0,
        })
    messages.success(request, 'Conferência registrada.')
    return redirect(f"{reverse('monitoramento_diario:painel_aulas_coord')}?ano={reg.planejamento.ano}#lista-professores-conferencia")



@login_required
@require_POST
def editar_lancamento_coordenacao(request, registro_id):
    """Edita registro manual e recalcula o ajuste se ele já tiver sido incorporado."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    from django.utils.dateparse import parse_date
    try:
        atribuicao_id = int(request.POST.get('atribuicao') or 0)
        ano = int(request.POST.get('ano') or 0)
        bimestre = int(request.POST.get('bimestre') or 0)
        quantidade = int(request.POST.get('quantidade_aulas') or 0)
    except (TypeError, ValueError):
        messages.error(request, 'Confira professor/turma, ano, bimestre e quantidade.')
        return redirect('monitoramento_diario:painel_lancamentos_coordenacao')
    data_sigeduca = parse_date(request.POST.get('data_lancamento_sigeduca') or '')
    atribuicao = get_object_or_404(AtribuicaoDisciplinaTurma.objects.select_related('professor','turma'), pk=atribuicao_id, ativa=True)
    if ano != atribuicao.turma.ano_letivo or bimestre not in (1,2,3,4) or not 1 <= quantidade <= 500 or not data_sigeduca:
        messages.error(request, 'Dados inválidos. Confira ano, bimestre, quantidade e data do SIGEDUCA.')
        return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={ano}#lancamentos-coordenacao")
    with transaction.atomic():
        controle = get_object_or_404(RegistroLancamentoCoordenacao.objects.select_for_update(of=('self',)), pk=registro_id)
        if controle.status_verificacao == 'EXCLUIDO':
            messages.error(request, 'Este registro já foi excluído e não pode ser editado.')
            return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")
        if controle.status_verificacao == 'CONFIRMADO':
            if not controle.registro_bimestre_id:
                messages.error(request, 'O registro está confirmado, mas não possui vínculo com o bimestre. A edição foi cancelada para proteger os totais.')
                return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")
            antigo = get_object_or_404(RegistroAulasBimestre.objects.select_for_update(), pk=controle.registro_bimestre_id)
            if antigo.aulas_ajuste_coordenacao < controle.quantidade_aulas:
                messages.error(request, 'O ajuste atual do diário é menor que este registro. A edição foi cancelada sem alterar os dados.')
                return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")
            antigo.aulas_ajuste_coordenacao -= controle.quantidade_aulas
            antigo.observacao_coordenacao = '\n'.join(x for x in antigo.observacao_coordenacao.splitlines() if not (
                'Ajuste coordenação:' in x and f"SIGEDUCA: {controle.data_lancamento_sigeduca:%d/%m/%Y}" in x
            ))
            antigo.save(update_fields=['aulas_ajuste_coordenacao','observacao_coordenacao','atualizado_em'])
        controle.atribuicao = atribuicao
        controle.ano = ano
        controle.bimestre = bimestre
        controle.quantidade_aulas = quantidade
        controle.data_lancamento_sigeduca = data_sigeduca
        controle.observacao = (request.POST.get('observacao') or '').strip()
        if controle.status_verificacao == 'CONFIRMADO':
            professor = atribuicao.professor
            if not professor:
                raise ValueError('A atribuição selecionada não possui professor vinculado.')
            plano, _ = PlanejamentoAulasProfessor.objects.get_or_create(
                professor=professor, ano=ano, turma=str(atribuicao.turma), componente=atribuicao.componente,
                defaults={'aulas_semanais': atribuicao.aulas_semanais}
            )
            novo, _ = RegistroAulasBimestre.objects.get_or_create(planejamento=plano, bimestre=bimestre)
            novo.aulas_ajuste_coordenacao += quantidade
            nota = (f"Ajuste coordenação atualizado: +{quantidade} aula(s), editado em "
                    f"{timezone.localtime():%d/%m/%Y %H:%M} por {request.user.get_full_name() or request.user.username} "
                    f"(SIGEDUCA: {data_sigeduca:%d/%m/%Y}).")
            novo.observacao_coordenacao = '\n'.join(x for x in [novo.observacao_coordenacao.strip(), nota] if x)
            novo.save(update_fields=['aulas_ajuste_coordenacao','observacao_coordenacao','atualizado_em'])
            controle.registro_bimestre = novo
        else:
            # Edição de pendente/rejeitado volta à fila para nova conferência.
            controle.status_verificacao = 'PENDENTE'
            controle.verificado_por = None
            controle.verificado_em = None
            controle.registro_bimestre = None
        controle.save()
    messages.success(request, 'Registro atualizado. Os totais do ajuste foram recalculados sem alterar os lançamentos originais do professor.')
    return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={ano}#lancamentos-coordenacao")


@login_required
@require_POST
def excluir_lancamento_coordenacao(request, registro_id):
    """Exclusão lógica e reversão segura do ajuste já incorporado."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    with transaction.atomic():
        controle = get_object_or_404(RegistroLancamentoCoordenacao.objects.select_for_update(of=('self',)), pk=registro_id)
        if controle.status_verificacao == 'EXCLUIDO':
            messages.warning(request, 'Este registro já está excluído.')
            return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")
        if controle.status_verificacao == 'CONFIRMADO' and controle.registro_bimestre_id:
            reg = get_object_or_404(RegistroAulasBimestre.objects.select_for_update(), pk=controle.registro_bimestre_id)
            if reg.aulas_ajuste_coordenacao < controle.quantidade_aulas:
                messages.error(request, 'Não foi possível reverter o ajuste porque o total atual é menor que este lançamento. O registro foi mantido sem alterações.')
                return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")
            reg.aulas_ajuste_coordenacao -= controle.quantidade_aulas
            nota = (f"Registro de coordenação excluído em {timezone.localtime():%d/%m/%Y %H:%M} por "
                    f"{request.user.get_full_name() or request.user.username}: -{controle.quantidade_aulas} aula(s).")
            reg.observacao_coordenacao = '\n'.join(x for x in [reg.observacao_coordenacao.strip(), nota] if x)
            reg.save(update_fields=['aulas_ajuste_coordenacao','observacao_coordenacao','atualizado_em'])
        controle.status_verificacao = 'EXCLUIDO'
        controle.excluido_por = request.user
        controle.excluido_em = timezone.now()
        controle.save(update_fields=['status_verificacao','excluido_por','excluido_em','atualizado_em'])
    messages.success(request, 'Registro excluído. Se já estava incorporado, a quantidade foi retirada do Ajuste coordenação; os lançamentos do professor foram preservados.')
    return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")


@login_required
@require_POST
def confirmar_diario_bimestre(request, registro_id):
    """Registra a conferência material do diário no SIGEDUCA após aprovar o lançamento."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    with transaction.atomic():
        reg = get_object_or_404(RegistroAulasBimestre.objects.select_for_update(), pk=registro_id)
        acao = (request.POST.get('acao') or 'confirmar').strip().lower()
        if acao == 'reabrir':
            reg.diario_conferido = False
            reg.diario_conferido_por = None
            reg.diario_conferido_em = None
            reg.observacao_diario = (request.POST.get('observacao') or '').strip()
            mensagem = 'Conferência do diário reaberta.'
        else:
            # A conferência material do diário pode ser registrada mesmo quando
            # o bimestre ainda está em RASCUNHO, desde que exista lançamento
            # do professor ou ajuste já incorporado pela coordenação.
            status_permitidos = {'APROVADO', 'RASCUNHO'}
            total_registrado = (reg.aulas_lancadas or 0) + (reg.aulas_ajuste_coordenacao or 0)
            if reg.status_conferencia not in status_permitidos or total_registrado <= 0:
                erro = 'Só é possível confirmar o diário quando houver aulas registradas e o bimestre estiver em rascunho ou aprovado.'
                if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                    return JsonResponse({'ok': False, 'error': erro}, status=400)
                messages.error(request, erro)
                return redirect(f"{reverse('monitoramento_diario:painel_aulas_coord')}?ano={reg.planejamento.ano}#lista-professores-conferencia")
            reg.diario_conferido = True
            reg.diario_conferido_por = request.user
            reg.diario_conferido_em = timezone.now()
            reg.observacao_diario = (request.POST.get('observacao') or '').strip()
            mensagem = 'Diário marcado como conferido no SIGEDUCA.'
        reg.save(update_fields=['diario_conferido','diario_conferido_por','diario_conferido_em','observacao_diario','atualizado_em'])
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        responsavel = request.user.get_full_name() or request.user.username
        return JsonResponse({
            'ok': True,
            'registro_id': reg.pk,
            'diario_conferido': reg.diario_conferido,
            'responsavel': responsavel if reg.diario_conferido else '',
            'conferido_em': timezone.localtime(reg.diario_conferido_em).strftime('%d/%m/%Y %H:%M') if reg.diario_conferido_em else '',
            'observacao': reg.observacao_diario,
            'mensagem': mensagem,
        })
    messages.success(request, mensagem)
    return redirect(f"{reverse('monitoramento_diario:painel_aulas_coord')}?ano={reg.planejamento.ano}#lista-professores-conferencia")


@login_required
def painel_aulas_coord(request):
    """Painel da coordenação: todas as atribuições, agrupadas por professor."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    ano = int(request.GET.get('ano') or timezone.localdate().year)
    atribuicoes = (AtribuicaoDisciplinaTurma.objects.filter(
        ativa=True, professor__isnull=False, turma__ano_letivo=ano
    ).select_related('professor', 'turma').order_by(
        'professor__nome', 'turma__ano_escolar', 'turma__nome', 'componente'))
    # Sincronização em lote: evita um UPDATE/SELECT por atribuição a cada
    # abertura da tela (principal causa de carregamento prolongado).
    atribuicoes_lista = list(atribuicoes)
    planos_existentes = {
        (p.professor_id, p.turma, p.componente): p
        for p in PlanejamentoAulasProfessor.objects.filter(ano=ano)
    }
    novos_planos = []
    planos_alterados = []
    for a in atribuicoes_lista:
        chave = (a.professor_id, str(a.turma), a.componente)
        atual = planos_existentes.get(chave)
        if atual is None:
            novos_planos.append(PlanejamentoAulasProfessor(
                professor_id=a.professor_id, ano=ano, turma=str(a.turma),
                componente=a.componente, aulas_semanais=a.aulas_semanais))
        elif atual.aulas_semanais != a.aulas_semanais:
            atual.aulas_semanais = a.aulas_semanais
            atual.atualizado_em = timezone.now()
            planos_alterados.append(atual)
    if novos_planos:
        PlanejamentoAulasProfessor.objects.bulk_create(novos_planos, ignore_conflicts=True, batch_size=500)
    if planos_alterados:
        PlanejamentoAulasProfessor.objects.bulk_update(planos_alterados, ['aulas_semanais', 'atualizado_em'], batch_size=500)
    chaves_ativas = {(a.professor_id, str(a.turma), a.componente) for a in atribuicoes_lista}
    turma_ids_por_nome = {str(a.turma): a.turma_id for a in atribuicoes_lista}
    planos = list(PlanejamentoAulasProfessor.objects.filter(ano=ano)
        .select_related('professor').prefetch_related('bimestres')
        .order_by('professor__nome', 'turma', 'componente'))
    planos = [p for p in planos if (p.professor_id, p.turma, p.componente) in chaves_ativas]
    grupos = {}
    turmas = {}
    total_prev = total_lanc = total_confirmadas = total_enviados = total_ajustes = 0
    for plano in planos:
        registros = {r.bimestre: r for r in plano.bimestres.all()}
        lancadas = sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in registros.values())
        confirmadas = sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in registros.values() if r.status_conferencia == 'APROVADO')
        previstas = plano.aulas_previstas_ano
        percentual = round(lancadas * 100 / previstas, 1) if previstas else 0
        perc_confirmado = round(confirmadas * 100 / previstas, 1) if previstas else 0
        itens_bimestre = []
        for b in range(1, 5):
            reg = registros.get(b)
            itens_bimestre.append({
                'numero': b, 'registro': reg, 'previstas': plano.aulas_previstas_bimestre,
                'lancadas': (reg.aulas_lancadas + reg.aulas_ajuste_coordenacao) if reg else 0,
                'lancadas_professor': reg.aulas_lancadas if reg else 0,
                'ajuste_coordenacao': reg.aulas_ajuste_coordenacao if reg else 0,
                'percentual': reg.percentual if reg else 0,
                'status': reg.status_conferencia if reg else 'NAO_ENVIADO',
                'status_label': (
                    'Aguardando conferência da coordenação'
                    if reg and reg.status_conferencia == 'RASCUNHO' and reg.aulas_ajuste_coordenacao > 0
                    else reg.get_status_conferencia_display() if reg else 'Aguardando lançamento'
                ),
                'justificativa': reg.justificativa if reg else '',
                'observacao': reg.observacao_coordenacao if reg else '',
                'diario_conferido': reg.diario_conferido if reg else False,
                'diario_conferido_por': reg.diario_conferido_por if reg else None,
                'diario_conferido_em': reg.diario_conferido_em if reg else None,
                'observacao_diario': reg.observacao_diario if reg else '',
            })
        situacao = ('AJUSTE' if any(r.status_conferencia == 'AJUSTE' for r in registros.values())
            else 'AGUARDANDO' if any(
                r.status_conferencia == 'ENVIADO' or
                (r.status_conferencia == 'RASCUNHO' and r.aulas_ajuste_coordenacao > 0)
                for r in registros.values()
            )
            else 'APROVADO' if all(registros.get(b) and registros[b].status_conferencia == 'APROVADO' for b in range(1,5))
            else 'PARCIAL' if lancadas else 'SEM_ENVIO')
        situacao_label = {'AJUSTE':'Devolvido para ajuste','AGUARDANDO':'Aguardando conferência',
            'APROVADO':'Conferência concluída','PARCIAL':'Lançamento parcial',
            'SEM_ENVIO':'Aguardando lançamento'}.get(situacao, 'Em acompanhamento')
        item = {'plano': plano, 'turma_id': turma_ids_por_nome.get(str(plano.turma)), 'lancadas': lancadas, 'previstas': previstas,
            'confirmadas': confirmadas, 'ajuste_coordenacao': sum(r.aulas_ajuste_coordenacao for r in registros.values()),
            'percentual': percentual,
            'percentual_confirmado': perc_confirmado, 'fechamento_ok': percentual >= 85,
            'bimestre_items': itens_bimestre, 'situacao': situacao, 'situacao_label': situacao_label}
        g = grupos.setdefault(plano.professor_id, {
            'professor': plano.professor, 'itens': [], 'previstas': 0, 'lancadas': 0,
            'confirmadas': 0, 'atribuicoes': 0, 'turmas': set(),
            'sem_envio': 0, 'em_ajuste': 0, 'aguardando': 0, 'aprovadas': 0, 'diarios_conferidos': 0})
        g['itens'].append(item); g['previstas'] += previstas; g['lancadas'] += lancadas
        g['confirmadas'] += confirmadas; g['atribuicoes'] += 1; g['turmas'].add(str(plano.turma))
        g['sem_envio'] += sum(
            1 for b in itens_bimestre
            if b['status'] == 'NAO_ENVIADO' or (b['status'] == 'RASCUNHO' and b['ajuste_coordenacao'] <= 0)
        )
        g['em_ajuste'] += sum(r.status_conferencia == 'AJUSTE' for r in registros.values())
        g['aguardando'] += sum(
            r.status_conferencia == 'ENVIADO' or
            (r.status_conferencia == 'RASCUNHO' and r.aulas_ajuste_coordenacao > 0)
            for r in registros.values()
        )
        g['aprovadas'] += sum(r.status_conferencia == 'APROVADO' for r in registros.values())
        g['diarios_conferidos'] += sum(r.diario_conferido for r in registros.values())
        t = turmas.setdefault(str(plano.turma), {'id': turma_ids_por_nome.get(str(plano.turma)), 'previstas': 0, 'lancadas': 0, 'confirmadas': 0})
        t['previstas'] += previstas; t['lancadas'] += lancadas; t['confirmadas'] += confirmadas
        total_prev += previstas; total_lanc += lancadas; total_confirmadas += confirmadas
        total_enviados += sum(
            r.status_conferencia == 'ENVIADO' or
            (r.status_conferencia == 'RASCUNHO' and r.aulas_ajuste_coordenacao > 0)
            for r in registros.values()
        )
        total_ajustes += sum(r.status_conferencia == 'AJUSTE' for r in registros.values())
    professores = []
    for g in grupos.values():
        g['total_turmas'] = len(g['turmas'])
        g['percentual'] = round(g['lancadas'] * 100 / g['previstas'], 1) if g['previstas'] else 0
        g['percentual_confirmado'] = round(g['confirmadas'] * 100 / g['previstas'], 1) if g['previstas'] else 0
        g['situacao'] = ('AJUSTE' if g['em_ajuste'] else 'SEM_ENVIO' if g['sem_envio']
            else 'AGUARDANDO' if g['aguardando'] else 'REGULAR')
        g['situacao_label'] = {'AJUSTE':'Possui ajustes','SEM_ENVIO':'Possui bimestres sem envio',
            'AGUARDANDO':'Aguardando conferência','REGULAR':'Em dia'}[g['situacao']]
        g['turmas'] = sorted(g['turmas'])
        professores.append(g)
    professores.sort(key=lambda x: x['professor'].nome.casefold())
    validacoes=[]
    for g in professores:
        g['total_bimestres'] = g['atribuicoes'] * 4
        g['pronto_validacao'] = bool(g['atribuicoes'] and g['aprovadas'] == g['total_bimestres'] and g['diarios_conferidos'] == g['total_bimestres'])
        g['validacao'] = ValidacaoFechamentoProfessor.objects.filter(professor=g['professor'],ano=ano,ativo=True).first()
        validacoes.append(g)
    validacoes_turma_ativas = {v.turma_id: v for v in ValidacaoExcepcionalTurma.objects.filter(ano=ano, ativo=True).select_related('validado_por')}
    for dados in turmas.values():
        if dados.get('id'):
            dados['validacao_excepcional'] = validacoes_turma_ativas.get(dados['id'])
    turmas_resumo = []
    for nome, dados in sorted(turmas.items()):
        dados['percentual'] = round(dados['lancadas'] * 100 / dados['previstas'], 1) if dados['previstas'] else 0
        dados['percentual_confirmado'] = round(dados['confirmadas'] * 100 / dados['previstas'], 1) if dados['previstas'] else 0
        turmas_resumo.append({'nome': nome, **dados})
    percentual = round(total_lanc * 100 / total_prev, 1) if total_prev else 0
    percentual_confirmado = round(total_confirmadas * 100 / total_prev, 1) if total_prev else 0
    total_bimestres_aprovados = sum(g['aprovadas'] for g in professores)
    total_bimestres_aguardando = sum(g['aguardando'] for g in professores)
    total_bimestres_ajuste = sum(g['em_ajuste'] for g in professores)
    resumo_bimestres = []
    for numero in range(1, 5):
        previstos_b = sum(p.aulas_previstas_bimestre for p in planos)
        lancados_b = confirmados_b = enviados_b = ajustes_b = 0
        for plano in planos:
            registro_b = next((r for r in plano.bimestres.all() if r.bimestre == numero), None)
            if registro_b:
                lancados_b += int(registro_b.aulas_lancadas or 0) + int(registro_b.aulas_ajuste_coordenacao or 0)
                if registro_b.status_conferencia == 'APROVADO':
                    confirmados_b += int(registro_b.aulas_lancadas or 0) + int(registro_b.aulas_ajuste_coordenacao or 0)
                elif registro_b.status_conferencia == 'ENVIADO' or (
                    registro_b.status_conferencia == 'RASCUNHO' and registro_b.aulas_ajuste_coordenacao > 0
                ):
                    enviados_b += 1
                elif registro_b.status_conferencia == 'AJUSTE':
                    ajustes_b += 1
        # A chave problemas é usada no filtro do dashboard. Sem ela, a
        # compreensão abaixo gerava KeyError e HTTP 500 em toda a página.
        sem_envio_b = sum(
            1 for plano in planos
            if not any(
                r.bimestre == numero and (
                    r.status_conferencia != 'RASCUNHO' or r.aulas_ajuste_coordenacao > 0
                )
                for r in plano.bimestres.all()
            )
        )
        problemas_b = enviados_b + ajustes_b + sem_envio_b
        resumo_bimestres.append({
            'numero': numero, 'previstas': previstos_b, 'lancadas': lancados_b,
            'confirmadas': confirmados_b, 'enviados': enviados_b, 'ajustes': ajustes_b,
            'sem_envio': sem_envio_b, 'problemas': problemas_b,
            'percentual': round(lancados_b * 100 / previstos_b, 1) if previstos_b else 0,
        })

    # Faixas de cor progressivas: vermelho <40%, âmbar 40-69%, azul 70-84%, verde >=85%.
    def faixa_percentual(valor):
        if valor >= 85: return 'bg-success'
        if valor >= 70: return 'bg-info'
        if valor >= 40: return 'bg-warning'
        return 'bg-danger'
    for turma in turmas_resumo:
        turma['barra_classe'] = faixa_percentual(turma['percentual'])
        turma['barra_largura'] = max(0, min(100, turma['percentual']))
    for grupo in professores:
        grupo['barra_classe'] = faixa_percentual(grupo['percentual'])
        grupo['barra_largura'] = max(0, min(100, grupo['percentual']))
        for item in grupo['itens']:
            item['barra_classe'] = faixa_percentual(item['percentual'])
            item['barra_largura'] = max(0, min(100, item['percentual']))
            for b in item['bimestre_items']:
                b['barra_classe'] = faixa_percentual(b['percentual'])
                b['barra_largura'] = max(0, min(100, b['percentual']))

    # Filtros operacionais da conferência: preservam os totais gerais do dashboard.
    filtro_professor = (request.GET.get('professor') or '').strip()
    filtro_turma = (request.GET.get('turma') or '').strip()
    filtro_serie = (request.GET.get('serie') or '').strip()
    filtro_status = (request.GET.get('situacao') or '').strip().upper()
    try: percentual_minimo = float((request.GET.get('percentual_min') or '').replace(',', '.'))
    except (TypeError, ValueError): percentual_minimo = None
    professores_visiveis = professores
    if filtro_professor:
        termo = filtro_professor.casefold()
        professores_visiveis = [g for g in professores_visiveis if termo in g['professor'].nome.casefold()]
    if filtro_turma:
        termo_turma = filtro_turma.casefold()
        professores_visiveis = [g for g in professores_visiveis if any(termo_turma in x['plano'].turma.casefold() for x in g['itens'])]
    if filtro_serie:
        termo_serie = filtro_serie.casefold()
        professores_visiveis = [g for g in professores_visiveis if any(termo_serie in x['plano'].turma.casefold() for x in g['itens'])]
    if filtro_status in {'AJUSTE','SEM_ENVIO','AGUARDANDO','REGULAR'}:
        professores_visiveis = [g for g in professores_visiveis if g['situacao'] == filtro_status]
    if percentual_minimo is not None:
        professores_visiveis = [g for g in professores_visiveis if g['percentual'] >= percentual_minimo]
    turmas_visiveis = [t for t in turmas_resumo if not filtro_turma or filtro_turma.casefold() in t['nome'].casefold()]
    return render(request, 'monitoramento_diario/painel_aulas_coord.html', {
        'professores': professores_visiveis, 'turmas_resumo': turmas_visiveis, 'ano': ano,
        'filtro_professor': filtro_professor, 'filtro_turma': filtro_turma, 'filtro_serie': filtro_serie,
        'turmas_catalogo': list(__import__('turmas.models', fromlist=['Turma']).Turma.objects.filter(ano_letivo=ano).order_by('ano_escolar','nome','turno')),
        'filtro_status': filtro_status, 'percentual_minimo': request.GET.get('percentual_min', ''),
        'total_previstas': total_prev, 'total_lancadas': total_lanc,
        'total_ajustes_coordenacao': sum(r.aulas_ajuste_coordenacao for plano in planos for r in plano.bimestres.all()),
        'total_confirmadas': total_confirmadas, 'percentual_geral': percentual,
        'percentual_confirmado': percentual_confirmado,
        'total_professores': len(professores), 'total_atribuicoes': len(planos),
        'total_sem_envio': sum(g['sem_envio'] for g in professores),
        'total_ajustes': total_ajustes, 'total_enviados': total_enviados,
        'total_bimestres_aprovados': total_bimestres_aprovados,
        'total_diarios_conferidos': sum(g['diarios_conferidos'] for g in grupos.values()),
        'total_bimestres_aguardando': total_bimestres_aguardando,
        'total_bimestres_ajuste': total_bimestres_ajuste,
        'resumo_bimestres': resumo_bimestres,
        'bimestres_com_problemas': [b for b in resumo_bimestres if b['problemas']],
        'validacoes': validacoes,
    })


@login_required
def painel_lancamentos_coordenacao(request):
    """Tela independente e leve para registrar e administrar lançamentos da coordenação."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    try:
        ano = int(request.GET.get('ano') or timezone.localdate().year)
    except (TypeError, ValueError):
        ano = timezone.localdate().year
    atribuicoes_lancamento = AtribuicaoDisciplinaTurma.objects.filter(
        ativa=True, professor__isnull=False, turma__ano_letivo=ano
    ).select_related('professor', 'turma').order_by(
        'turma__ano_escolar', 'turma__nome', 'componente', 'professor__nome'
    )
    registros_coordenacao = RegistroLancamentoCoordenacao.objects.filter(
        ano=ano
    ).select_related(
        'atribuicao__professor', 'atribuicao__turma',
        'registrado_por', 'verificado_por', 'excluido_por'
    ).order_by('-data_lancamento_sigeduca', '-criado_em')[:250]
    return render(request, 'monitoramento_diario/lancamentos_coordenacao.html', {
        'ano': ano,
        'atribuicoes_lancamento': atribuicoes_lancamento,
        'registros_coordenacao': registros_coordenacao,
    })


@login_required
def registrar_lancamento_coordenacao(request):
    """Registra controle manual de aulas lançadas no SIGEDUCA; não altera o diário oficial."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    from django.utils.dateparse import parse_date
    if request.method != 'POST':
        return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={request.GET.get('ano') or timezone.localdate().year}#form-registro-coordenacao")
    atribuicao_id = request.POST.get('atribuicao')
    atribuicao = get_object_or_404(AtribuicaoDisciplinaTurma.objects.select_related('professor','turma'), pk=atribuicao_id, ativa=True)
    try:
        ano = int(request.POST.get('ano') or atribuicao.turma.ano_letivo)
        bimestre = int(request.POST.get('bimestre'))
        quantidade = int(request.POST.get('quantidade_aulas'))
    except (TypeError, ValueError):
        messages.error(request, 'Informe ano, bimestre e quantidade de aulas válidos.')
        return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={request.POST.get('ano') or timezone.localdate().year}&continuar=1#form-registro-coordenacao")
    data_lancamento = parse_date(request.POST.get('data_lancamento_sigeduca') or '')
    if ano != atribuicao.turma.ano_letivo or bimestre not in (1,2,3,4) or quantidade < 1 or quantidade > 500 or not data_lancamento:
        messages.error(request, 'Confira o ano, bimestre, quantidade e data do lançamento no SIGEDUCA.')
        return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={request.POST.get('ano') or timezone.localdate().year}&continuar=1#form-registro-coordenacao")
    RegistroLancamentoCoordenacao.objects.create(
        atribuicao=atribuicao, ano=ano, bimestre=bimestre, quantidade_aulas=quantidade,
        data_lancamento_sigeduca=data_lancamento, observacao=(request.POST.get('observacao') or '').strip(),
        registrado_por=request.user)
    messages.success(request, f'Registro administrativo salvo: {quantidade} aula(s) de {atribuicao.componente} — {atribuicao.turma}. Nenhum lançamento foi feito no diário oficial.')
    return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={ano}&continuar=1&salvo=1#form-registro-coordenacao")


@login_required
@require_POST
def _verificar_lancamento_coordenacao_impl(request, registro_id):
    """Confere o registro manual e incorpora a quantidade ao ajuste do diário do professor."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')

    acao = (request.POST.get('acao') or '').strip().lower()
    if acao not in ('confirmar', 'rejeitar'):
        messages.error(request, 'Ação de conferência inválida.')
        return redirect('monitoramento_diario:painel_lancamentos_coordenacao')

    with transaction.atomic():
        # Atribuicao pode ter professor NULL; limitar o lock à linha-base evita
        # PostgreSQL: FOR UPDATE cannot be applied to the nullable side of an outer join.
        controle = get_object_or_404(
            RegistroLancamentoCoordenacao.objects.select_for_update(of=('self',)).select_related(
                'atribuicao__professor', 'atribuicao__turma'
            ), pk=registro_id
        )
        if controle.status_verificacao != 'PENDENTE':
            messages.warning(request, 'Este registro já foi conferido. Não é possível aplicar o ajuste novamente.')
            return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")

        if acao == 'rejeitar':
            controle.status_verificacao = 'REJEITADO'
            controle.verificado_por = request.user
            controle.verificado_em = timezone.now()
            controle.save(update_fields=['status_verificacao', 'verificado_por', 'verificado_em'])
            messages.warning(request, 'Registro da coordenação marcado como não confirmado. Nenhuma aula foi adicionada ao diário do professor.')
        else:
            atribuicao = controle.atribuicao
            professor = atribuicao.professor
            if professor is None:
                messages.error(request, 'A atribuição não possui professor vinculado. Nenhuma aula foi incorporada.')
                return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")

            plano, _ = PlanejamentoAulasProfessor.objects.select_for_update().get_or_create(
                professor=professor, ano=controle.ano, turma=str(atribuicao.turma),
                componente=atribuicao.componente,
                defaults={'aulas_semanais': atribuicao.aulas_semanais}
            )
            registro_bimestre, _ = RegistroAulasBimestre.objects.select_for_update().get_or_create(
                planejamento=plano, bimestre=controle.bimestre
            )
            registro_bimestre.aulas_ajuste_coordenacao += controle.quantidade_aulas
            nota = (
                f"Ajuste coordenação: +{controle.quantidade_aulas} aula(s), conferido em "
                f"{timezone.localtime():%d/%m/%Y %H:%M} por "
                f"{request.user.get_full_name() or request.user.username} (SIGEDUCA: "
                f"{controle.data_lancamento_sigeduca:%d/%m/%Y})."
            )
            registro_bimestre.observacao_coordenacao = '\n'.join(
                x for x in [registro_bimestre.observacao_coordenacao.strip(), nota] if x
            )
            registro_bimestre.save(update_fields=['aulas_ajuste_coordenacao', 'observacao_coordenacao', 'atualizado_em'])

            controle.status_verificacao = 'CONFIRMADO'
            controle.registro_bimestre = registro_bimestre
            controle.verificado_por = request.user
            controle.verificado_em = timezone.now()
            controle.save(update_fields=['status_verificacao', 'registro_bimestre', 'verificado_por', 'verificado_em'])
            ValidacaoFechamentoProfessor.objects.filter(
                professor=professor, ano=controle.ano, ativo=True
            ).update(ativo=False)
            messages.success(
                request,
                f"Conferido: {controle.quantidade_aulas} aula(s) incorporadas ao campo Ajuste coordenação de "
                f"{professor.nome} — {atribuicao.turma} — {atribuicao.componente}, {controle.bimestre}º bimestre."
            )

    return redirect(f"{reverse('monitoramento_diario:painel_lancamentos_coordenacao')}?ano={controle.ano}#lancamentos-coordenacao")


@login_required
def detalhe_bimestre_geral(request, numero):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    try: bimestre=int(numero); ano=int(request.GET.get('ano') or timezone.localdate().year)
    except (TypeError,ValueError): return HttpResponseForbidden('Parâmetros inválidos.')
    if bimestre not in (1,2,3,4): return HttpResponseForbidden('Bimestre inválido.')
    planos=PlanejamentoAulasProfessor.objects.filter(ano=ano).select_related('professor').prefetch_related('bimestres').order_by('turma','componente','professor__nome')
    itens=[]; totais={'previstas':0,'lancadas':0,'confirmadas':0,'enviados':0,'ajustes':0,'aprovados':0,'sem_envio':0,'ajuste_coordenacao':0}
    for plano in planos:
        reg=next((r for r in plano.bimestres.all() if int(r.bimestre)==bimestre),None)
        prev=int(plano.aulas_previstas_bimestre or 0); prof=int(reg.aulas_lancadas or 0) if reg else 0; aj=int(reg.aulas_ajuste_coordenacao or 0) if reg else 0; lanc=prof+aj; st=reg.status_conferencia if reg else 'NAO_INICIADO'
        label='Aguardando conferência da coordenação' if reg and st=='RASCUNHO' and aj>0 else reg.get_status_conferencia_display() if reg else 'Não iniciado'
        itens.append({'plano':plano,'registro':reg,'previstas':prev,'lancadas':lanc,'lancadas_professor':prof,'ajuste_coordenacao':aj,'percentual':round(lanc*100/prev,1) if prev else 0,'status':st,'status_label':label})
        totais['previstas']+=prev; totais['lancadas']+=lanc; totais['ajuste_coordenacao']+=aj
        if st=='APROVADO': totais['confirmadas']+=lanc; totais['aprovados']+=1
        elif st=='ENVIADO' or (reg and st=='RASCUNHO' and aj>0): totais['enviados']+=1
        elif st=='AJUSTE': totais['ajustes']+=1
        else: totais['sem_envio']+=1
    totais['percentual']=round(totais['lancadas']*100/totais['previstas'],1) if totais['previstas'] else 0
    return render(request,'monitoramento_diario/detalhe_bimestre_geral.html',{'ano':ano,'bimestre':bimestre,'itens':itens,'totais':totais})

@login_required
def detalhe_bimestre_turma(request, turma_id, numero):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito à coordenação.')
    from turmas.models import Turma
    turma=get_object_or_404(Turma,pk=turma_id)
    try: bimestre=int(numero); ano=int(request.GET.get('ano') or turma.ano_letivo)
    except (TypeError,ValueError): return HttpResponseForbidden('Parâmetros inválidos.')
    if bimestre not in (1,2,3,4): return HttpResponseForbidden('Bimestre inválido.')
    planos=PlanejamentoAulasProfessor.objects.filter(ano=ano,turma=str(turma)).select_related('professor').prefetch_related('bimestres').order_by('componente','professor__nome')
    itens=[]; totais={'previstas':0,'lancadas':0,'confirmadas':0,'enviados':0,'ajustes':0,'aprovados':0,'sem_envio':0,'ajuste_coordenacao':0}
    for plano in planos:
        reg=next((r for r in plano.bimestres.all() if int(r.bimestre)==bimestre),None)
        prev=int(plano.aulas_previstas_bimestre or 0); prof=int(reg.aulas_lancadas or 0) if reg else 0; aj=int(reg.aulas_ajuste_coordenacao or 0) if reg else 0; lanc=prof+aj; st=reg.status_conferencia if reg else 'NAO_INICIADO'
        label='Aguardando conferência da coordenação' if reg and st=='RASCUNHO' and aj>0 else reg.get_status_conferencia_display() if reg else 'Não iniciado'
        itens.append({'plano':plano,'registro':reg,'previstas':prev,'lancadas':lanc,'lancadas_professor':prof,'ajuste_coordenacao':aj,'percentual':round(lanc*100/prev,1) if prev else 0,'status':st,'status_label':label})
        totais['previstas']+=prev; totais['lancadas']+=lanc; totais['ajuste_coordenacao']+=aj
        if st=='APROVADO': totais['confirmadas']+=lanc; totais['aprovados']+=1
        elif st=='ENVIADO' or (reg and st=='RASCUNHO' and aj>0): totais['enviados']+=1
        elif st=='AJUSTE': totais['ajustes']+=1
        else: totais['sem_envio']+=1
    totais['percentual']=round(totais['lancadas']*100/totais['previstas'],1) if totais['previstas'] else 0
    return render(request,'monitoramento_diario/detalhe_bimestre_turma.html',{'turma':turma,'ano':ano,'bimestre':bimestre,'itens':itens,'totais':totais})

@login_required
@login_required
@require_POST
def validar_faixa_turma(request, turma_id):
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    turma = get_object_or_404(Turma, pk=turma_id)
    try:
        ano = int(request.POST.get('ano') or request.GET.get('ano') or turma.ano_letivo)
    except (TypeError, ValueError):
        messages.error(request, 'Ano letivo inválido.')
        return redirect('monitoramento_diario:painel_aulas_coord')
    atribuicoes = list(AtribuicaoDisciplinaTurma.objects.filter(
        turma=turma, ativa=True, professor__isnull=False
    ).values_list('professor_id', 'componente'))
    chaves = {(pid, (comp or '').strip().casefold()) for pid, comp in atribuicoes}
    planos = PlanejamentoAulasProfessor.objects.filter(ano=ano, turma=str(turma)).prefetch_related('bimestres')
    planos = [p for p in planos if (p.professor_id, (p.componente or '').strip().casefold()) in chaves]
    previstas = sum(p.aulas_previstas_ano for p in planos)
    lancadas = sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for p in planos for r in p.bimestres.all())
    percentual = round(lancadas * 100 / previstas, 1) if previstas else 0
    if not (80 <= percentual < 90):
        ValidacaoExcepcionalTurma.objects.filter(turma=turma, ano=ano, ativo=True).update(ativo=False)
        messages.error(request, f'O aceite excepcional só é permitido entre 80% e 89,9%. A turma está com {percentual:.1f}%.')
        return redirect(f"{reverse('monitoramento_diario:painel_aulas_coord')}?ano={ano}")
    ValidacaoExcepcionalTurma.objects.update_or_create(
        turma=turma, ano=ano,
        defaults={'percentual_validado':percentual,'aulas_previstas':previstas,'aulas_lancadas':lancadas,
                  'validado_por':request.user,'observacao':(request.POST.get('observacao') or '').strip(),'ativo':True}
    )
    messages.success(request, f'{turma}: aceite excepcional registrado ({percentual:.1f}%). Turma encerrada com ressalva.')
    return redirect(f"{reverse('monitoramento_diario:painel_aulas_coord')}?ano={ano}")


def turma_conferencia_detalhe(request, turma_id):
    """Panorama da turma; usa as atribuições oficiais e tolera ausência de planejamento."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    from turmas.models import Turma
    turma = get_object_or_404(Turma, pk=turma_id)
    try:
        ano = int(request.GET.get('ano') or turma.ano_letivo)
    except (TypeError, ValueError):
        ano = turma.ano_letivo

    # Planejamentos são a fonte dos lançamentos e podem existir antes/depois
    # da atualização das atribuições. Carregamos os dois conjuntos e conciliamos
    # por professor + componente, sem acessar propriedades opcionais do modelo.
    planos = list(
        PlanejamentoAulasProfessor.objects.filter(ano=ano, turma=str(turma))
        .select_related('professor').prefetch_related('bimestres')
        .order_by('componente', 'professor__nome')
    )
    atribuicoes = list(
        AtribuicaoDisciplinaTurma.objects.filter(turma=turma, ativa=True)
        .select_related('professor', 'turma').order_by('componente', 'professor__nome')
    )
    planos_por_chave = {(p.professor_id, (p.componente or '').strip().casefold()): p for p in planos}
    itens = []
    usados = set()
    totais = {'previstas': 0, 'lancadas': 0, 'ajuste_coordenacao': 0, 'confirmadas': 0, 'enviados': 0, 'ajustes': 0, 'aprovados': 0}

    def adicionar(componente, professor, plano=None, atribuicao=None):
        registros = {r.bimestre: r for r in plano.bimestres.all()} if plano else {}
        aulas_semanais = getattr(plano, 'aulas_semanais', None) if plano else getattr(atribuicao, 'aulas_semanais', 0)
        try:
            aulas_semanais = int(aulas_semanais or 0)
        except (TypeError, ValueError):
            aulas_semanais = 0
        previstas_bim = aulas_semanais * 10
        previstas_ano = aulas_semanais * 40
        lancadas = sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for r in registros.values())
        confirmadas = sum(int(r.aulas_lancadas or 0) + int(r.aulas_ajuste_coordenacao or 0) for r in registros.values() if r.status_conferencia == 'APROVADO')
        bimestres = []
        for numero in range(1, 5):
            reg = registros.get(numero)
            if reg is None:
                status = 'Aguardando lançamento'
                status_codigo = 'NAO_INICIADO'
            else:
                status = reg.get_status_conferencia_display()
                status_codigo = reg.status_conferencia
            bimestres.append({
                'numero': numero, 'registro': reg,
                'lancadas': (int(reg.aulas_lancadas or 0) + int(reg.aulas_ajuste_coordenacao or 0)) if reg else 0,
                'lancadas_professor': int(reg.aulas_lancadas or 0) if reg else 0,
                'ajuste_coordenacao': int(reg.aulas_ajuste_coordenacao or 0) if reg else 0,
                'previstas': previstas_bim, 'status': status,
                'status_codigo': status_codigo,
            })
        percentual = round(lancadas * 100 / previstas_ano, 1) if previstas_ano else 0
        item = {
            'componente': componente, 'professor': professor, 'plano': plano,
            'atribuicao': atribuicao, 'bimestres': bimestres,
            'previstas': previstas_ano, 'lancadas': lancadas,
            'confirmadas': confirmadas, 'ajuste_coordenacao': sum(int(r.aulas_ajuste_coordenacao or 0) for r in registros.values()), 'percentual': percentual,
        }
        itens.append(item)
        totais['previstas'] += previstas_ano
        totais['lancadas'] += lancadas
        totais['ajuste_coordenacao'] += sum(int(r.aulas_ajuste_coordenacao or 0) for r in registros.values())
        totais['confirmadas'] += confirmadas
        totais['enviados'] += sum(1 for r in registros.values() if r.status_conferencia == 'ENVIADO')
        totais['ajustes'] += sum(1 for r in registros.values() if r.status_conferencia == 'AJUSTE')
        totais['aprovados'] += sum(1 for r in registros.values() if r.status_conferencia == 'APROVADO')

    for atribuicao in atribuicoes:
        chave = (atribuicao.professor_id, (atribuicao.componente or '').strip().casefold())
        plano = planos_por_chave.get(chave)
        adicionar(atribuicao.componente, atribuicao.professor, plano, atribuicao)
        if plano:
            usados.add(plano.pk)

    # Também exibe planejamentos legados sem atribuição ativa correspondente.
    for plano in planos:
        if plano.pk not in usados:
            adicionar(plano.componente, plano.professor, plano, None)

    totais['percentual'] = round(totais['lancadas'] * 100 / totais['previstas'], 1) if totais['previstas'] else 0
    totais['percentual_confirmado'] = round(totais['confirmadas'] * 100 / totais['previstas'], 1) if totais['previstas'] else 0
    context = {'turma': turma, 'ano': ano, 'componentes': itens, 'totais': totais, 'validacao_excepcional': ValidacaoExcepcionalTurma.objects.filter(turma=turma, ano=ano, ativo=True).select_related('validado_por').first()}
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        template = 'monitoramento_diario/partials/turma_conferencia_detalhe.html'
    else:
        template = 'monitoramento_diario/turma_conferencia_detalhe.html'
    return render(request, template, context)



@login_required
def relatorio_professores_aulas(request):
    """Relatório operacional de vínculos e situação dos lançamentos por professor."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    import csv
    from django.http import HttpResponse
    ano = int(request.GET.get('ano') or timezone.localdate().year)
    atribuicoes = list(AtribuicaoDisciplinaTurma.objects.filter(
        ativa=True, professor__isnull=False, turma__ano_letivo=ano
    ).select_related('professor', 'turma').order_by('professor__nome', 'turma__nome', 'componente'))
    planos = PlanejamentoAulasProfessor.objects.filter(ano=ano).select_related('professor').prefetch_related('bimestres')
    por_chave = {(p.professor_id, p.turma, p.componente): p for p in planos}
    cadastros = {}
    for cadastro in PreCadastroProfessor.objects.filter(status='APROVADO', professor_id__in={a.professor_id for a in atribuicoes}).order_by('-analisado_em'):
        cadastros.setdefault(cadastro.professor_id, cadastro)
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="geredu_professores_diarios_{ano}.csv"'
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Ano','Professor','Matrícula','E-mail cadastrado','Vínculo ativo','Turma','Disciplina','Aulas semanais','Previstas no ano','Lançadas (total)','Ajuste coordenação','Confirmadas','Aguardando conferência','Devolvidas para ajuste','Bimestres sem envio','Percentual lançado','Percentual confirmado'])
    filtro_professor = (request.GET.get('professor') or '').strip().casefold()
    filtro_turma = (request.GET.get('turma') or '').strip().casefold()
    filtro_status = (request.GET.get('situacao') or '').strip().upper()
    try: percentual_minimo = float((request.GET.get('percentual_min') or '').replace(',', '.'))
    except (TypeError, ValueError): percentual_minimo = None
    for a in atribuicoes:
        turma = str(a.turma)
        if filtro_professor and filtro_professor not in a.professor.nome.casefold():
            continue
        if filtro_turma and filtro_turma not in turma.casefold():
            continue
        p = por_chave.get((a.professor_id, turma, a.componente))
        regs = list(p.bimestres.all()) if p else []
        lancadas = sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in regs)
        confirmadas = sum(r.aulas_lancadas + r.aulas_ajuste_coordenacao for r in regs if r.status_conferencia == 'APROVADO')
        aguardando = sum(r.status_conferencia == 'ENVIADO' for r in regs)
        ajustes = sum(r.status_conferencia == 'AJUSTE' for r in regs)
        sem_envio = max(0, 4-len(regs)) + sum(r.status_conferencia == 'RASCUNHO' for r in regs)
        previstas = a.aulas_semanais * 40
        percentual_lancado = round(lancadas*100/previstas,1) if previstas else 0
        if percentual_minimo is not None and percentual_lancado < percentual_minimo:
            continue
        situacao_linha = 'AJUSTE' if ajustes else 'SEM_ENVIO' if sem_envio else 'AGUARDANDO' if aguardando else 'REGULAR'
        if filtro_status in {'AJUSTE','SEM_ENVIO','AGUARDANDO','REGULAR'} and situacao_linha != filtro_status:
            continue
        cadastro = cadastros.get(a.professor_id)
        writer.writerow([ano,a.professor.nome,a.professor.matricula or '',cadastro.email if cadastro else '', 'Ativo',turma,a.componente,a.aulas_semanais,previstas,lancadas,sum(r.aulas_ajuste_coordenacao for r in regs),confirmadas,aguardando,ajustes,sem_envio,percentual_lancado,round(confirmadas*100/previstas,1) if previstas else 0])
    return response


@login_required
@require_POST
def salvar_periodos_bimestre(request):
    if not coordenacao(request.user): return HttpResponseForbidden('Acesso restrito.')
    ano=int(request.POST.get('ano') or timezone.now().year)
    for b in range(1,5):
        ini=request.POST.get(f'inicio{b}') or None; fim=request.POST.get(f'fim{b}') or None
        PeriodoBimestreMonitoramento.objects.update_or_create(ano=ano,bimestre=b,defaults={'inicio':ini,'fim':fim})
    messages.success(request,'Períodos bimestrais atualizados.')
    return redirect(f'{request.path}?ano={ano}')


@login_required
@require_POST
def verificar_lancamento_coordenacao(request, registro_id):
    """Executa a conferência com diagnóstico explícito para evitar erro 500 sem contexto."""
    try:
        return _verificar_lancamento_coordenacao_impl(request, registro_id)
    except Exception:
        logging.getLogger(__name__).exception(
            "Falha ao conferir/incorporar lançamento da coordenação (registro_id=%s)",
            registro_id,
        )
        messages.error(
            request,
            "Não foi possível incorporar este lançamento. Nenhuma alteração parcial foi mantida. "
            "A equipe técnica recebeu o diagnóstico no log do servidor."
        )
        return redirect("monitoramento_diario:painel_lancamentos_coordenacao")



@login_required
@require_POST
def adicionar_ajuste_dashboard(request):
    """Adiciona aulas diretamente no cartão do dashboard, sem recarregar a página."""
    if not coordenacao(request.user):
        return JsonResponse({'ok': False, 'error': 'Acesso restrito à coordenação.'}, status=403)
    try:
        planejamento_id = int(request.POST.get('planejamento_id') or 0)
        bimestre = int(request.POST.get('bimestre') or 0)
        quantidade = int(request.POST.get('quantidade') or 0)
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'error': 'Informe uma quantidade válida.'}, status=400)
    if bimestre not in (1, 2, 3, 4) or not 1 <= quantidade <= 500:
        return JsonResponse({'ok': False, 'error': 'A quantidade deve estar entre 1 e 500 aulas.'}, status=400)

    with transaction.atomic():
        plano = get_object_or_404(PlanejamentoAulasProfessor.objects.select_for_update(), pk=planejamento_id)
        registro, _ = RegistroAulasBimestre.objects.select_for_update().get_or_create(
            planejamento=plano, bimestre=bimestre
        )
        registro.aulas_ajuste_coordenacao += quantidade
        nota = (
            f"Ajuste coordenação via dashboard: +{quantidade} aula(s), em "
            f"{timezone.localtime():%d/%m/%Y %H:%M}, por "
            f"{request.user.get_full_name() or request.user.username}."
        )
        registro.observacao_coordenacao = '\\n'.join(
            x for x in [registro.observacao_coordenacao.strip(), nota] if x
        )
        registro.save(update_fields=['aulas_ajuste_coordenacao', 'observacao_coordenacao', 'atualizado_em'])
        previstas = int(plano.aulas_previstas_bimestre or 0)
        professor = int(registro.aulas_lancadas or 0)
        ajuste = int(registro.aulas_ajuste_coordenacao or 0)
        total = professor + ajuste
        percentual = round(total * 100 / previstas, 1) if previstas else 0
        ValidacaoFechamentoProfessor.objects.filter(
            professor=plano.professor, ano=plano.ano, ativo=True
        ).update(ativo=False)

    return JsonResponse({
        'ok': True, 'quantidade_adicionada': quantidade,
        'lancadas_professor': professor, 'ajuste_coordenacao': ajuste,
        'lancadas': total, 'previstas': previstas, 'percentual': percentual,
        'concluido': percentual >= 90,
        'mensagem': f'{quantidade} aula(s) adicionada(s) ao ajuste da coordenação.'
    })


@login_required
@login_required
@require_POST
def validar_bimestre_faixa(request):
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    try:
        planejamento_id = int(request.POST.get('planejamento_id') or 0)
        bimestre = int(request.POST.get('bimestre') or 0)
        ano = int(request.POST.get('ano') or timezone.localdate().year)
    except (TypeError, ValueError):
        messages.error(request, 'Dados inválidos para o aceite excepcional.')
        return redirect('monitoramento_diario:dashboard_ajustes_bimestres')
    if bimestre not in (1, 2, 3, 4):
        messages.error(request, 'Bimestre inválido.')
        return redirect(f"{reverse('monitoramento_diario:dashboard_ajustes_bimestres')}?ano={ano}")
    plano = get_object_or_404(PlanejamentoAulasProfessor, pk=planejamento_id, ano=ano)
    registro = plano.bimestres.filter(bimestre=bimestre).first()
    previsto = int(plano.aulas_previstas_bimestre or 0)
    lancadas = (int(registro.aulas_lancadas or 0) + int(registro.aulas_ajuste_coordenacao or 0)) if registro else 0
    percentual = round(lancadas * 100 / previsto, 1) if previsto else 0
    if not (80 <= percentual < 90):
        messages.error(request, f'O aceite excepcional só é permitido entre 80% e 89,9%. Este bimestre está com {percentual:.1f}%.')
        return redirect(f"{reverse('monitoramento_diario:dashboard_ajustes_bimestres')}?ano={ano}")
    ValidacaoExcepcionalBimestre.objects.update_or_create(
        planejamento=plano, bimestre=bimestre, ano=ano,
        defaults={'percentual_validado':percentual,'aulas_previstas':previsto,'aulas_lancadas':lancadas,
                  'validado_por':request.user,'observacao':(request.POST.get('observacao') or '').strip(),'ativo':True}
    )
    messages.success(request, f'{plano.turma} · {plano.componente} · {bimestre}º bimestre: aceite excepcional registrado ({percentual:.1f}%). Removido da lista de alertas.')
    return redirect(f"{reverse('monitoramento_diario:dashboard_ajustes_bimestres')}?ano={ano}")


def dashboard_ajustes_bimestres(request):
    """Painel operacional: exibe somente bimestres com cobertura inferior a 90%."""
    if not coordenacao(request.user):
        return HttpResponseForbidden('Acesso restrito à coordenação.')
    try:
        ano = int(request.GET.get('ano') or timezone.localdate().year)
    except (TypeError, ValueError):
        ano = timezone.localdate().year

    planos = (PlanejamentoAulasProfessor.objects.filter(ano=ano)
              .select_related('professor').prefetch_related('bimestres')
              .order_by('turma', 'professor__nome', 'componente'))
    problemas = []
    concluidos = []
    aceitos_excepcionalmente = []
    aceites_ativos = {(v.planejamento_id, v.bimestre): v for v in ValidacaoExcepcionalBimestre.objects.filter(ano=ano, ativo=True).select_related('validado_por')}
    totais = {'previstas': 0, 'lancadas': 0, 'quantidade': 0, 'concluidos': 0,
              'total_bimestres': 0, 'sem_diario': 0, 'aguardando': 0,
              'devolvidos': 0, 'sem_envio': 0}
    for plano in planos:
        registros = {r.bimestre: r for r in plano.bimestres.all()}
        try:
            previsto = int(plano.aulas_previstas_bimestre or 0)
        except (TypeError, ValueError):
            previsto = 0
        if previsto <= 0:
            continue
        for numero in range(1, 5):
            registro = registros.get(numero)
            lancadas_prof = int(getattr(registro, 'aulas_lancadas', 0) or 0) if registro else 0
            ajuste_coord = int(getattr(registro, 'aulas_ajuste_coordenacao', 0) or 0) if registro else 0
            total = lancadas_prof + ajuste_coord
            percentual = round(total * 100 / previsto, 1)
            status = registro.status_conferencia if registro else 'NAO_INICIADO'
            if status == 'AJUSTE':
                status_label = 'Devolvido para ajuste'
                totais['devolvidos'] += 1
            elif status == 'ENVIADO':
                status_label = 'Aguardando conferência'
                totais['aguardando'] += 1
            elif status == 'APROVADO':
                status_label = 'Lançamento aprovado'
            elif total > 0:
                status_label = 'Lançamento da coordenação / rascunho'
            else:
                status_label = 'Sem lançamento'
                totais['sem_envio'] += 1
            if registro and not registro.diario_conferido:
                totais['sem_diario'] += 1
            item = {
                'plano': plano, 'registro': registro, 'bimestre': numero,
                'previstas': previsto, 'lancadas_professor': lancadas_prof,
                'ajuste_coordenacao': ajuste_coord, 'lancadas': total,
                'percentual': percentual, 'status': status,
                'status_label': status_label,
                'diario_conferido': bool(registro.diario_conferido) if registro else False,
                'professor_nome': getattr(plano.professor, 'nome', '') if plano.professor_id else 'Professor não vinculado',
                'turma_nome': plano.turma,
                'componente': plano.componente,
            }
            aceite = aceites_ativos.get((plano.pk, numero))
            item['aceite_excepcional'] = aceite
            totais['previstas'] += previsto
            totais['lancadas'] += total
            totais['total_bimestres'] += 1
            if percentual >= 90:
                concluidos.append(item)
                totais['concluidos'] += 1
            elif aceite and 80 <= percentual < 90:
                aceitos_excepcionalmente.append(item)
                totais['concluidos'] += 1
            else:
                problemas.append(item)
                totais['quantidade'] += 1

    problemas.sort(key=lambda x: (str(x['turma_nome']), str(x['componente']), x['bimestre'], x['percentual']))
    concluidos.sort(key=lambda x: (str(x['turma_nome']), str(x['componente']), x['bimestre']))
    totais['percentual'] = round(totais['lancadas'] * 100 / totais['previstas'], 1) if totais['previstas'] else 0
    totais['percentual_concluido'] = round(totais['concluidos'] * 100 / totais['total_bimestres'], 1) if totais['total_bimestres'] else 0
    return render(request, 'monitoramento_diario/dashboard_ajustes_bimestres.html', {
        'ano': ano, 'problemas': problemas, 'concluidos': concluidos, 'aceitos_excepcionalmente': aceitos_excepcionalmente, 'totais': totais,
        'limite_percentual': 90,
    })

