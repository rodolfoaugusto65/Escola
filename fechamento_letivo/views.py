import io
import csv
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from alunos.models import Aluno
from turmas.models import Turma
from .models import LoteFechamento, FichaEstudanteFechamento, DisciplinaFechamento, ConselhoFinal, DecisaoConselhoFinal, HistoricoDecisaoConselhoFinal, SessaoUploadFechamento, ParteUploadFechamento
from .services import ler_pdf, extrair_ficha


def pode_coordenar(user):
    return user.is_authenticated and (user.is_superuser or getattr(user, 'pode_gerenciar_monitoramento_diario', False))


coordenacao_required = user_passes_test(pode_coordenar)




def _processar_registros_fechamento(lote, registros, usuario):
    vinculados = divergentes = 0
    matriculas_processadas = set()
    for dados in registros:
        if dados['matricula'] and dados['matricula'] in matriculas_processadas: continue
        if dados['matricula']: matriculas_processadas.add(dados['matricula'])
        aluno = Aluno.objects.filter(matricula=dados['matricula']).first() if dados['matricula'] else None
        divergencias = list(dados['divergencias'])
        if not aluno: divergencias.append('Estudante não localizado no cadastro do GerEdu pela matrícula.'); divergentes += 1
        else: vinculados += 1
        ficha = FichaEstudanteFechamento.objects.create(lote=lote,aluno=aluno,matricula_extraida=dados['matricula'],nome_extraido=dados['nome'],turma_extraida=dados['turma'],resultado_origem=dados['resultado'],media_anual=dados['media'],faltas_total=dados['faltas'],carga_horaria_prevista=dados['ch_prev'],carga_horaria_cursada=dados['ch_curs'],frequencia_percentual=dados['frequencia'],dados_extraidos={'pagina':dados['pagina'],'ano':dados['ano']},texto_original=dados['texto'],divergencias=divergencias)
        for disc in dados['disciplinas']:
            DisciplinaFechamento.objects.create(ficha=ficha,nome=disc['nome'],media_anual=disc['media_anual'],faltas=disc['faltas'],carga_prevista=disc['carga_prevista'],carga_cursada=disc['carga_cursada'],dados_bimestres=disc['dados_bimestres'],linha_original=disc['linha_original'])
        ficha.calcular_situacao(); ficha.save(update_fields=['situacao_preliminar'])
    lote.total_paginas=len(registros); lote.total_vinculados=vinculados; lote.total_divergencias=divergentes + sum(len(x['divergencias']) for x in registros); lote.save(update_fields=['total_paginas','total_vinculados','total_divergencias'])

@login_required
@coordenacao_required
def painel(request):
    ano = int(request.GET.get('ano') or timezone.localdate().year)
    lotes = LoteFechamento.objects.filter(ano_letivo=ano).select_related('turma','enviado_por')
    fichas = FichaEstudanteFechamento.objects.filter(lote__ano_letivo=ano).select_related('aluno','lote','lote__turma')
    try:
        from importacao_alunos.models import LoteImportacaoAlunos
        importacoes_alunos = LoteImportacaoAlunos.objects.all()
        totais_base = importacoes_alunos.aggregate(registros=Sum('total_extraidos'), novos=Sum('total_novos'), atualizados=Sum('total_atualizados'))
        base_alunos = {
            'lotes': importacoes_alunos.count(), 'registros': totais_base['registros'] or 0,
            'novos': totais_base['novos'] or 0, 'atualizados': totais_base['atualizados'] or 0,
            'ultimo': importacoes_alunos.first(),
        }
    except Exception:
        base_alunos = {'lotes': 0, 'registros': 0, 'novos': 0, 'atualizados': 0, 'ultimo': None}
    contexto = {
        'base_alunos': base_alunos,
        'ano': ano, 'lotes': lotes,
        'total_fichas': fichas.count(),
        'vinculados': fichas.filter(aluno__isnull=False).count(),
        'divergencias': fichas.exclude(divergencias=[]).count() + fichas.filter(aluno__isnull=True).count(),
        'pendentes': fichas.exclude(situacao_preliminar__in=['APROVACAO','TRANSFERIDO']).count(),
        'conselhos': ConselhoFinal.objects.filter(ano_letivo=ano).select_related('turma'),
        'turmas': Turma.objects.filter(ano_letivo=ano).order_by('ano_escolar','nome','turno'),
        'resumo_turmas': [],
    }
    for turma in contexto['turmas']:
        qs = FichaEstudanteFechamento.objects.filter(lote__turma=turma, lote__ano_letivo=ano)
        total = qs.count()
        if not total:
            continue
        contexto['resumo_turmas'].append({
            'turma': turma, 'total': total,
            'aprovados': qs.filter(situacao_preliminar='APROVACAO').count(),
            'transferidos': qs.filter(situacao_preliminar='TRANSFERIDO').count(),
            'dependencias': qs.filter(situacao_preliminar='DEPENDENCIA').count(),
            'pendentes': qs.filter(situacao_preliminar__in=['PENDENCIA_NOTA','PENDENCIA_FREQUENCIA','PENDENCIA_AMBOS','SEM_DADOS']).count(),
            'sem_dados': qs.filter(situacao_preliminar='SEM_DADOS').count(),
            'lote': LoteFechamento.objects.filter(turma=turma,ano_letivo=ano).order_by('-enviado_em').first(),
            'conselho': ConselhoFinal.objects.filter(turma=turma,ano_letivo=ano).first(),
        })
    return render(request,'fechamento_letivo/painel.html',contexto)




@login_required
@coordenacao_required
@require_POST
def iniciar_upload(request):
    import math
    nome=(request.POST.get('nome_arquivo') or '').strip()[:255]
    tamanho=int(request.POST.get('tamanho_bytes') or 0)
    total=int(request.POST.get('total_partes') or 0)
    ano=int(request.POST.get('ano_letivo') or timezone.localdate().year)
    ids=[x for x in request.POST.getlist('turmas') if str(x).isdigit()]
    turmas=list(Turma.objects.filter(pk__in=ids,ano_letivo=ano))
    if ids and not turmas:
        return JsonResponse({'ok':False,'erro':'Nenhuma das turmas selecionadas pertence ao ano letivo informado.'},status=400)
    if not nome.lower().endswith('.pdf') or tamanho <= 0 or tamanho > 450*1024*1024 or total <= 0 or total != math.ceil(tamanho/(5*1024*1024)):
        return JsonResponse({'ok':False,'erro':'Dados do arquivo inválidos. Limite de 450 MB por PDF e partes de 5 MB.'},status=400)
    # Lista vazia significa detecção automática: todas as turmas do ano serão consideradas.
    sessao=SessaoUploadFechamento.objects.create(nome_arquivo=nome,tamanho_bytes=tamanho,total_partes=total,ano_letivo=ano,turmas_ids=[t.pk for t in turmas],criado_por=request.user)
    return JsonResponse({'ok':True,'sessao_id':str(sessao.pk),'total_partes':total})


@login_required
@coordenacao_required
@require_POST
def enviar_parte(request, sessao_id):
    sessao=get_object_or_404(SessaoUploadFechamento,pk=sessao_id,criado_por=request.user,status='RECEBENDO')
    try: indice=int(request.POST.get('indice'))
    except (TypeError,ValueError): return JsonResponse({'ok':False,'erro':'Número de parte inválido.'},status=400)
    parte=request.FILES.get('parte')
    if parte is None or indice < 0 or indice >= sessao.total_partes or parte.size > 5*1024*1024+1024:
        return JsonResponse({'ok':False,'erro':'Parte ausente ou fora do limite permitido.'},status=400)
    obj,created=ParteUploadFechamento.objects.get_or_create(sessao=sessao,indice=indice,defaults={'arquivo':parte})
    if not created:
        obj.arquivo.delete(save=False); obj.arquivo=parte; obj.save(update_fields=['arquivo'])
    recebidas=sorted(set(sessao.partes_recebidas or [])|{indice})
    sessao.partes_recebidas=recebidas; sessao.save(update_fields=['partes_recebidas'])
    return JsonResponse({'ok':True,'recebidas':len(recebidas),'total':sessao.total_partes})


@login_required
@coordenacao_required
@require_POST
def finalizar_upload(request, sessao_id):
    import tempfile, uuid
    from django.core.files import File
    from pypdf import PdfReader
    sessao=get_object_or_404(SessaoUploadFechamento,pk=sessao_id,criado_por=request.user,status='RECEBENDO')
    partes=list(sessao.partes.all())
    if len(partes) != sessao.total_partes or [p.indice for p in partes] != list(range(sessao.total_partes)):
        return JsonResponse({'ok':False,'erro':f'Upload incompleto: {len(partes)} de {sessao.total_partes} partes recebidas.'},status=400)
    tamanho_recebido=sum(p.arquivo.size for p in partes)
    if tamanho_recebido != sessao.tamanho_bytes:
        return JsonResponse({'ok':False,'erro':f'Tamanho recebido divergente ({tamanho_recebido} bytes). Reenvie o arquivo.'},status=400)
    turmas=list(Turma.objects.filter(pk__in=sessao.turmas_ids,ano_letivo=sessao.ano_letivo).order_by('ano_escolar','nome','turno')) if sessao.turmas_ids else list(Turma.objects.filter(ano_letivo=sessao.ano_letivo).order_by('ano_escolar','nome','turno'))
    if not turmas:
        return JsonResponse({'ok':False,'erro':'Não há turmas cadastradas para o ano letivo informado. Cadastre as turmas ou selecione turmas válidas.'},status=400)
    try:
        with tempfile.TemporaryFile(mode='w+b') as temp:
            for parte in partes:
                with parte.arquivo.open('rb') as src:
                    while True:
                        bloco=src.read(1024*1024)
                        if not bloco: break
                        temp.write(bloco)
            temp.seek(0)
            reader=PdfReader(temp,strict=False); total_paginas=len(reader.pages)
            if total_paginas < 1: raise ValueError('PDF sem páginas.')
            temp.seek(0)
            token=uuid.uuid4()
            lote=LoteFechamento(turma=turmas[0],ano_letivo=sessao.ano_letivo,nome_original=sessao.nome_arquivo,enviado_por=request.user,status='PROCESSANDO',processo_id=token,turmas_selecionadas=[t.pk for t in turmas],total_paginas=total_paginas,etapa_processamento='Arquivo recebido e montado. Iniciando leitura por páginas.')
            lote.arquivo.save(sessao.nome_arquivo,File(temp,name=sessao.nome_arquivo),save=True)
        for turma in turmas[1:]:
            LoteFechamento.objects.create(turma=turma,ano_letivo=sessao.ano_letivo,arquivo=lote.arquivo.name,nome_original=sessao.nome_arquivo,enviado_por=request.user,status='PROCESSANDO',processo_id=token,turmas_selecionadas=[t.pk for t in turmas],total_paginas=total_paginas,etapa_processamento='Aguardando leitura do arquivo compartilhado.')
        sessao.status='CONCLUIDO'; sessao.save(update_fields=['status'])
        for parte in partes:
            parte.arquivo.delete(save=False); parte.delete()
        return JsonResponse({'ok':True,'lote_id':lote.pk,'paginas':total_paginas,'arquivo':sessao.nome_arquivo})
    except Exception as exc:
        sessao.status='ERRO'; sessao.save(update_fields=['status'])
        return JsonResponse({'ok':False,'erro':'Não foi possível montar ou abrir o PDF. As partes recebidas foram preservadas para diagnóstico.'},status=500)

@login_required
@coordenacao_required
@require_POST
def importar(request):
    """Recebe um PDF por requisição. A leitura ocorre em lotes pequenos via processar_lote."""
    import uuid
    from pypdf import PdfReader
    turmas_ids = request.POST.getlist('turmas')
    turmas = list(Turma.objects.filter(pk__in=turmas_ids).order_by('ano_escolar','nome','turno'))
    arquivo = request.FILES.get('arquivo') or (request.FILES.getlist('arquivos') or [None])[0]
    if not turmas or not arquivo:
        return JsonResponse({'ok': False, 'erro': 'Selecione as turmas e um arquivo PDF.'}, status=400)
    if not arquivo.name.lower().endswith('.pdf'):
        return JsonResponse({'ok': False, 'erro': 'O arquivo precisa estar no formato PDF.'}, status=400)
    if getattr(arquivo, 'size', 0) > 450 * 1024 * 1024:
        return JsonResponse({'ok': False, 'erro': 'Arquivo acima do limite de 450 MB. Divida o PDF em arquivos menores.'}, status=413)
    ano = int(request.POST.get('ano_letivo') or turmas[0].ano_letivo)
    token = uuid.uuid4()
    principal = LoteFechamento.objects.create(
        turma=turmas[0], ano_letivo=ano, arquivo=arquivo, nome_original=arquivo.name,
        enviado_por=request.user, status='RECEBIDO', processo_id=token,
        turmas_selecionadas=[t.pk for t in turmas], etapa_processamento='Arquivo recebido; preparando leitura.'
    )
    try:
        with principal.arquivo.open('rb') as f:
            reader = PdfReader(f, strict=False)
            total = len(reader.pages)
        if total == 0:
            raise ValueError('O PDF não contém páginas.')
        principal.total_paginas = total
        principal.status = 'PROCESSANDO'
        principal.etapa_processamento = 'PDF recebido. Aguardando leitura em lotes.'
        principal.save(update_fields=['total_paginas','status','etapa_processamento'])
        # Cada turma tem um lote próprio, todos ligados ao mesmo processo/arquivo.
        for turma in turmas[1:]:
            LoteFechamento.objects.create(
                turma=turma, ano_letivo=ano, arquivo=principal.arquivo.name,
                nome_original=arquivo.name, enviado_por=request.user, status='PROCESSANDO',
                processo_id=token, turmas_selecionadas=[t.pk for t in turmas],
                total_paginas=total, etapa_processamento='Aguardando leitura do arquivo compartilhado.'
            )
    except Exception as exc:
        principal.status='ERRO'; principal.erro_processamento=f'{type(exc).__name__}: {exc}'
        principal.etapa_processamento='Falha ao preparar o PDF.'; principal.save()
        return JsonResponse({'ok':False,'erro':'Não foi possível abrir o PDF. Confira se o arquivo não está corrompido ou protegido por senha.'},status=400)
    return JsonResponse({'ok':True,'lote_id':principal.pk,'processo_id':str(token),'paginas':total,'arquivo':arquivo.name})


@login_required
@coordenacao_required
@require_POST
def processar_lote(request, lote_id):
    """Processa no máximo 5 páginas por chamada para evitar timeout de workers."""
    from pypdf import PdfReader
    from django.db import transaction
    lote = get_object_or_404(LoteFechamento, pk=lote_id)
    if lote.status == 'EM_CONFERENCIA':
        return JsonResponse({'ok':True,'concluido':True,'progresso':100,'etapa':'Leitura concluída.'})
    if lote.status not in ('PROCESSANDO','RECEBIDO'):
        return JsonResponse({'ok':False,'erro':lote.erro_processamento or 'Este lote não está disponível para processamento.'},status=400)
    try:
        turmas = list(Turma.objects.filter(pk__in=lote.turmas_selecionadas))
        if not turmas:
            turmas=[lote.turma]
        mapa = {}
        for t in turmas:
            ano_key = str(t.ano_escolar).strip().upper().replace('º','').replace('°','')
            mapa[(ano_key, str(t.nome).strip().upper())] = t
        inicio = lote.paginas_processadas
        fim = min(inicio + 5, lote.total_paginas)
        with lote.arquivo.open('rb') as f:
            reader = PdfReader(f, strict=False)
            paginas = reader.pages[inicio:fim]
            registros=[]
            for offset, page in enumerate(paginas, start=inicio+1):
                texto = page.extract_text() or ''
                if 'NOME DO ALUNO:' not in texto.upper():
                    continue
                item = extrair_ficha(texto); item['pagina']=offset; item['texto']=texto
                registros.append(item)
        lotes_por_turma = {x.turma_id:x for x in LoteFechamento.objects.filter(processo_id=lote.processo_id)}
        with transaction.atomic():
            for dados in registros:
                ano_key=str(dados.get('ano_escolar') or '').strip().upper().replace('º','').replace('°','')
                nome_key=str(dados.get('turma') or '').strip().upper()
                destino=mapa.get((ano_key,nome_key))
                divergencias=list(dados.get('divergencias') or [])
                if destino is None:
                    destino=lote.turma
                    divergencias.append('Turma impressa na página não correspondeu inequivocamente às turmas selecionadas; conferir antes de decidir.')
                lote_destino=lotes_por_turma.get(destino.pk, lote)
                matricula=(dados.get('matricula') or '').strip()
                duplicada=bool(matricula and FichaEstudanteFechamento.objects.filter(lote=lote_destino,matricula_extraida=matricula).exists())
                if duplicada:
                    continue
                aluno=Aluno.objects.filter(matricula=matricula).first() if matricula else None
                if not aluno:
                    divergencias.append('Estudante não localizado no cadastro do GerEdu pela matrícula.')
                elif aluno.turma_id and aluno.turma_id != destino.pk:
                    divergencias.append('A turma atual do cadastro difere da turma identificada na ficha.')
                ficha=FichaEstudanteFechamento.objects.create(
                    lote=lote_destino,aluno=aluno,matricula_extraida=matricula,
                    nome_extraido=dados.get('nome',''),turma_extraida=dados.get('turma',''),
                    resultado_origem=dados.get('resultado',''),media_anual=dados.get('media'),
                    faltas_total=dados.get('faltas'),carga_horaria_prevista=dados.get('ch_prev'),
                    carga_horaria_cursada=dados.get('ch_curs'),frequencia_percentual=dados.get('frequencia'),
                    dados_extraidos={'pagina':dados['pagina'],'ano':dados.get('ano')},texto_original=dados.get('texto',''),divergencias=divergencias)
                for disc in dados.get('disciplinas',[]):
                    DisciplinaFechamento.objects.create(ficha=ficha,nome=disc['nome'],media_anual=disc['media_anual'],faltas=disc['faltas'],carga_prevista=disc['carga_prevista'],carga_cursada=disc['carga_cursada'],dados_bimestres=disc['dados_bimestres'],linha_original=disc['linha_original'])
                ficha.calcular_situacao(); ficha.save(update_fields=['situacao_preliminar'])
                lote_destino.total_vinculados += int(bool(aluno))
                lote_destino.total_divergencias += len(divergencias)
            for item in lotes_por_turma.values():
                item.paginas_processadas=fim
                item.etapa_processamento=f'Leitura das páginas {inicio+1} a {fim} de {lote.total_paginas}.'
                item.save(update_fields=['paginas_processadas','etapa_processamento','total_vinculados','total_divergencias'])
        lote.refresh_from_db()
        concluido = fim >= lote.total_paginas
        if concluido:
            LoteFechamento.objects.filter(processo_id=lote.processo_id).update(status='EM_CONFERENCIA',etapa_processamento='Leitura concluída. Conferência manual liberada.')
        progresso=int((fim/max(lote.total_paginas,1))*100)
        return JsonResponse({'ok':True,'concluido':concluido,'progresso':progresso,'paginas_processadas':fim,'total_paginas':lote.total_paginas,'etapa':f'Páginas {inicio+1} a {fim} de {lote.total_paginas}.','fichas_lidas':FichaEstudanteFechamento.objects.filter(lote__processo_id=lote.processo_id).count()})
    except Exception as exc:
        LoteFechamento.objects.filter(processo_id=lote.processo_id).update(status='ERRO',erro_processamento=f'{type(exc).__name__}: {exc}',etapa_processamento='Falha durante a leitura. Arquivo preservado.')
        return JsonResponse({'ok':False,'erro':'Falha durante a leitura do PDF. O arquivo foi preservado; verifique se está íntegro e tente novamente.'},status=500)


@login_required
@coordenacao_required
def detalhe_turma(request, turma_id):
    turma=get_object_or_404(Turma,pk=turma_id)
    ano=int(request.GET.get('ano') or turma.ano_letivo)
    fichas=FichaEstudanteFechamento.objects.filter(lote__turma=turma,lote__ano_letivo=ano).select_related('aluno','lote').prefetch_related('disciplinas').order_by('nome_extraido')
    conselho=ConselhoFinal.objects.filter(turma=turma,ano_letivo=ano).first()
    total_abaixo=sum(1 for f in fichas if f.situacao_preliminar in ['PENDENCIA_NOTA','DEPENDENCIA','PENDENCIA_AMBOS'])
    sem_dados=sum(1 for f in fichas if f.situacao_preliminar == 'SEM_DADOS')
    return render(request,'fechamento_letivo/turma.html',{'turma':turma,'ano':ano,'fichas':fichas,'conselho':conselho,'total_abaixo':total_abaixo,'sem_dados':sem_dados})


@login_required
@coordenacao_required
def detalhe_ficha(request, ficha_id):
    ficha=get_object_or_404(FichaEstudanteFechamento.objects.select_related('aluno','lote','lote__turma').prefetch_related('disciplinas'),pk=ficha_id)
    return render(request,'fechamento_letivo/ficha.html',{'ficha':ficha})


@login_required
@coordenacao_required
def corrigir_ficha(request, ficha_id):
    ficha=get_object_or_404(FichaEstudanteFechamento,pk=ficha_id)
    if request.method=='POST':
        from django.utils.dateparse import parse_date
        matricula_corrigida=(request.POST.get('matricula_extraida') or '').strip()
        if matricula_corrigida:
            ficha.matricula_extraida=matricula_corrigida
            ficha.aluno=Aluno.objects.filter(matricula=matricula_corrigida).first()
        nome_corrigido=(request.POST.get('nome_extraido') or '').strip()
        if nome_corrigido:
            ficha.nome_extraido=nome_corrigido
        try:
            ficha.media_anual=Decimal(request.POST.get('media_anual') or '')
        except Exception: ficha.media_anual=None
        try:
            ficha.frequencia_percentual=Decimal(request.POST.get('frequencia_percentual') or '')
        except Exception: ficha.frequencia_percentual=None
        try: ficha.faltas_total=int(request.POST.get('faltas_total') or 0)
        except Exception: ficha.faltas_total=None
        ficha.revisado=True
        ficha.divergencias=[] if ficha.aluno else ['Estudante ainda não vinculado ao cadastro.']
        ficha.calcular_situacao()
        ficha.save()
        messages.success(request,'Dados corrigidos e situação preliminar recalculada.')
    return redirect('fechamento_letivo:ficha',ficha_id=ficha.pk)


@login_required
@coordenacao_required
def conselho_final(request, turma_id):
    turma=get_object_or_404(Turma,pk=turma_id)
    ano=int(request.GET.get('ano') or turma.ano_letivo)
    conselho,created=ConselhoFinal.objects.get_or_create(turma=turma,ano_letivo=ano,defaults={'criado_por':request.user})
    fichas=list(FichaEstudanteFechamento.objects.filter(lote__turma=turma,lote__ano_letivo=ano).select_related('aluno').prefetch_related('disciplinas').order_by('nome_extraido'))
    from monitoramento_diario.models import AtribuicaoDisciplinaTurma
    atribuicoes=list(AtribuicaoDisciplinaTurma.objects.filter(turma=turma,ativa=True).select_related('professor').order_by('componente','professor__nome'))
    professores_por_disciplina={}
    for atribuicao in atribuicoes:
        professores_por_disciplina.setdefault(atribuicao.componente.strip().casefold(), [])
        if atribuicao.professor_id and atribuicao.professor.nome not in professores_por_disciplina[atribuicao.componente.strip().casefold()]:
            professores_por_disciplina[atribuicao.componente.strip().casefold()].append(atribuicao.professor.nome)
    disciplinas_disponiveis=sorted({a.componente for a in atribuicoes}, key=str.casefold)
    if request.method=='POST':
        if conselho.status=='FINALIZADO':
            messages.error(request,'Este conselho já foi finalizado. Reabra mediante procedimento administrativo.')
            return redirect('fechamento_letivo:conselho_final',turma_id=turma.pk)
        conselho.data_conselho=request.POST.get('data_conselho') or conselho.data_conselho
        conselho.local=request.POST.get('local','')
        conselho.participantes=request.POST.get('participantes','')
        conselho.resumo=request.POST.get('resumo','')
        conselho.coordenador_nome=(request.POST.get('coordenador_nome') or '').strip() or request.user.get_full_name() or request.user.get_username()
        selecionadas=[x for x in request.POST.getlist('disciplinas_selecionadas') if x in disciplinas_disponiveis]
        conselho.disciplinas_selecionadas=selecionadas
        conselho.save()
        invalidos=[]
        for ficha in fichas:
            situacao=request.POST.get(f'situacao_{ficha.pk}')
            justificativa=request.POST.get(f'justificativa_{ficha.pk}','').strip()
            if not situacao: continue
            padrao = {'APROVACAO':'APROVADO','PENDENCIA_NOTA':'RETIDO_NOTA','DEPENDENCIA':'DEPENDENCIA','PENDENCIA_FREQUENCIA':'RETIDO_FREQUENCIA','PENDENCIA_AMBOS':'RETIDO_AMBOS','TRANSFERIDO':'TRANSFERIDO','RECLASSIFICADO':'RECLASSIFICADO','SEM_DADOS':'SEM_RESULTADO'}.get(ficha.situacao_preliminar,'SEM_RESULTADO')
            if situacao != padrao and not justificativa:
                invalidos.append(ficha.nome_extraido)
                continue
            decisao_anterior=DecisaoConselhoFinal.objects.filter(conselho=conselho,ficha=ficha).first()
            situacao_anterior=decisao_anterior.situacao_final if decisao_anterior else ''
            decisao, criada = DecisaoConselhoFinal.objects.update_or_create(conselho=conselho,ficha=ficha,defaults={
                'situacao_calculada':ficha.situacao_preliminar,'situacao_final':situacao,
                'justificativa':justificativa,'decidido_por':request.user})
            HistoricoDecisaoConselhoFinal.objects.create(decisao=decisao,
                situacao_anterior=situacao_anterior,situacao_nova=situacao,
                justificativa=justificativa,usuario=request.user)
        if invalidos:
            messages.error(request,'Justificativa obrigatória para: ' + ', '.join(invalidos))
        else:
            messages.success(request,'Decisões e justificativas salvas. Revise o relatório antes de finalizar.')
        return redirect('fechamento_letivo:conselho_final',turma_id=turma.pk)
    decisoes={d.ficha_id:d for d in conselho.decisoes.select_related('ficha')}
    padroes={'APROVACAO':'APROVADO','PENDENCIA_NOTA':'RETIDO_NOTA','DEPENDENCIA':'DEPENDENCIA','PENDENCIA_FREQUENCIA':'RETIDO_FREQUENCIA','PENDENCIA_AMBOS':'RETIDO_AMBOS','TRANSFERIDO':'TRANSFERIDO','RECLASSIFICADO':'RECLASSIFICADO','SEM_DADOS':'SEM_RESULTADO'}
    linhas=[]
    for f in fichas:
        disciplinas=list(f.disciplinas.all())
        abaixo=[d.nome for d in disciplinas if d.media_anual is not None and d.media_anual < 6]
        sem_nota=[d.nome for d in disciplinas if d.media_anual is None]
        resumo_tooltip=' | '.join(f"{d.nome}: {d.media_anual if d.media_anual is not None else 'SEM NOTA'}" for d in disciplinas)
        linhas.append({'ficha':f,'decisao':decisoes.get(f.pk),'sugestao':padroes.get(f.situacao_preliminar,'SEM_RESULTADO'),'abaixo':abaixo,'sem_nota':sem_nota,'tooltip':resumo_tooltip,'alerta':bool(abaixo or sem_nota)})
    professores_ata=[]
    for disciplina in conselho.disciplinas_selecionadas:
        nomes=professores_por_disciplina.get(disciplina.strip().casefold(), [])
        professores_ata.append({'disciplina':disciplina,'professores':nomes})
    return render(request,'fechamento_letivo/conselho.html',{'turma':turma,'ano':ano,'conselho':conselho,'linhas':linhas,'disciplinas_disponiveis':disciplinas_disponiveis,'professores_ata':professores_ata,'coordenador_sugerido':conselho.coordenador_nome or request.user.get_full_name() or request.user.get_username()})


@login_required
@coordenacao_required
@require_POST
def finalizar_conselho(request, turma_id):
    conselho=get_object_or_404(ConselhoFinal,turma_id=turma_id,ano_letivo=request.POST.get('ano'))
    if conselho.decisoes.count()!=FichaEstudanteFechamento.objects.filter(lote__turma_id=turma_id,lote__ano_letivo=conselho.ano_letivo).count():
        messages.error(request,'Registre a situação final de todos os estudantes antes de finalizar.')
        return redirect('fechamento_letivo:conselho_final',turma_id=turma_id)
    conselho.status='FINALIZADO'; conselho.finalizado_por=request.user; conselho.finalizado_em=timezone.now(); conselho.save()
    messages.success(request,'Conselho finalizado. A ata está disponível para emissão.')
    return redirect('fechamento_letivo:ata',conselho_id=conselho.pk)


@login_required
@coordenacao_required
@require_POST
def excluir_lote(request, lote_id):
    lote=get_object_or_404(LoteFechamento,pk=lote_id)
    if DecisaoConselhoFinal.objects.filter(ficha__lote=lote).exists():
        messages.error(request,'Não é possível excluir este lote: existem decisões de Conselho vinculadas. Preserve o histórico ou corrija as fichas individualmente.')
    else:
        turma_id=lote.turma_id; ano=lote.ano_letivo; nome=lote.nome_original
        lote.delete()
        messages.success(request,f'Lote {nome} excluído. Os cadastros dos estudantes não foram alterados.')
        return redirect(f'/fechamento-letivo/turma/{turma_id}/?ano={ano}')
    return redirect('fechamento_letivo:painel')

@login_required
@coordenacao_required
@require_POST
def verificar_lote(request, lote_id):
    lote=get_object_or_404(LoteFechamento,pk=lote_id)
    if DecisaoConselhoFinal.objects.filter(ficha__lote=lote).exists():
        messages.error(request,'Este lote já possui decisões de Conselho. A nova verificação foi bloqueada para preservar o histórico.')
        return redirect('fechamento_letivo:turma',turma_id=lote.turma_id)
    try:
        registros=ler_pdf(lote.arquivo)
        with transaction.atomic():
            lote.fichas.all().delete()
            _processar_registros_fechamento(lote,registros,request.user)
            lote.status='EM_CONFERENCIA'; lote.observacoes='Releitura solicitada manualmente em '+timezone.localtime().strftime('%d/%m/%Y %H:%M'); lote.save(update_fields=['status','observacoes'])
        messages.success(request,'Ficha relida e resultados recalculados. Confira divergências e médias antes do Conselho.')
    except Exception as exc:
        messages.error(request,f'Falha ao verificar novamente: {type(exc).__name__}: {exc}')
    return redirect('fechamento_letivo:turma',turma_id=lote.turma_id)

@login_required
@coordenacao_required
def historico_ficha(request,ficha_id):
    ficha=get_object_or_404(FichaEstudanteFechamento.objects.select_related('lote','lote__turma'),pk=ficha_id)
    historico=HistoricoDecisaoConselhoFinal.objects.filter(decisao__ficha=ficha).select_related('usuario','decisao').order_by('-criado_em')
    return render(request,'fechamento_letivo/historico.html',{'ficha':ficha,'historico':historico})

@login_required
@coordenacao_required
def imprimir_turma(request,turma_id):
    turma=get_object_or_404(Turma,pk=turma_id); ano=int(request.GET.get('ano') or turma.ano_letivo)
    fichas=FichaEstudanteFechamento.objects.filter(lote__turma=turma,lote__ano_letivo=ano).select_related('lote').prefetch_related('disciplinas').order_by('nome_extraido')
    return render(request,'fechamento_letivo/imprimir_turma.html',{'turma':turma,'ano':ano,'fichas':fichas})

@login_required
@coordenacao_required
def relatorio_correcao(request):
    ano=int(request.GET.get('ano') or timezone.localdate().year)
    fichas=FichaEstudanteFechamento.objects.filter(lote__ano_letivo=ano).filter(
        Q(aluno__isnull=True) | Q(situacao_preliminar__in=['PENDENCIA_NOTA','PENDENCIA_FREQUENCIA','PENDENCIA_AMBOS','SEM_DADOS']) | ~Q(divergencias=[]) | Q(disciplinas__media_anual__lt=6) | Q(disciplinas__media_anual__isnull=True)
    ).select_related('aluno','lote','lote__turma').distinct().order_by('lote__turma','nome_extraido')
    linhas=[]
    for f in fichas.prefetch_related('disciplinas'):
        abaixo=[d.nome for d in f.disciplinas.all() if d.media_anual is not None and d.media_anual < 6]
        sem_nota=[d.nome for d in f.disciplinas.all() if d.media_anual is None]
        linhas.append({'ficha':f,'abaixo':abaixo,'sem_nota':sem_nota})
    return render(request,'fechamento_letivo/correcao.html',{'ano':ano,'linhas':linhas})


@login_required
@coordenacao_required
@require_POST
def excluir_lote(request, lote_id):
    lote=get_object_or_404(LoteFechamento,pk=lote_id)
    if DecisaoConselhoFinal.objects.filter(ficha__lote=lote).exists():
        messages.error(request,'Não é possível excluir este lote: existem decisões de Conselho vinculadas. Preserve o histórico ou corrija as fichas individualmente.')
    else:
        turma_id=lote.turma_id; ano=lote.ano_letivo; nome=lote.nome_original
        lote.delete()
        messages.success(request,f'Lote {nome} excluído. Os cadastros dos estudantes não foram alterados.')
        return redirect(f'/fechamento-letivo/turma/{turma_id}/?ano={ano}')
    return redirect('fechamento_letivo:painel')

@login_required
@coordenacao_required
@require_POST
def verificar_lote(request, lote_id):
    lote=get_object_or_404(LoteFechamento,pk=lote_id)
    if DecisaoConselhoFinal.objects.filter(ficha__lote=lote).exists():
        messages.error(request,'Este lote já possui decisões de Conselho. A nova verificação foi bloqueada para preservar o histórico.')
        return redirect('fechamento_letivo:turma',turma_id=lote.turma_id)
    try:
        registros=ler_pdf(lote.arquivo)
        with transaction.atomic():
            lote.fichas.all().delete()
            _processar_registros_fechamento(lote,registros,request.user)
            lote.status='EM_CONFERENCIA'; lote.observacoes='Releitura solicitada manualmente em '+timezone.localtime().strftime('%d/%m/%Y %H:%M'); lote.save(update_fields=['status','observacoes'])
        messages.success(request,'Ficha relida e resultados recalculados. Confira divergências e médias antes do Conselho.')
    except Exception as exc:
        messages.error(request,f'Falha ao verificar novamente: {type(exc).__name__}: {exc}')
    return redirect('fechamento_letivo:turma',turma_id=lote.turma_id)

@login_required
@coordenacao_required
def historico_ficha(request,ficha_id):
    ficha=get_object_or_404(FichaEstudanteFechamento.objects.select_related('lote','lote__turma'),pk=ficha_id)
    historico=HistoricoDecisaoConselhoFinal.objects.filter(decisao__ficha=ficha).select_related('usuario','decisao').order_by('-criado_em')
    return render(request,'fechamento_letivo/historico.html',{'ficha':ficha,'historico':historico})

@login_required
@coordenacao_required
def imprimir_turma(request,turma_id):
    turma=get_object_or_404(Turma,pk=turma_id); ano=int(request.GET.get('ano') or turma.ano_letivo)
    fichas=FichaEstudanteFechamento.objects.filter(lote__turma=turma,lote__ano_letivo=ano).select_related('lote').prefetch_related('disciplinas').order_by('nome_extraido')
    return render(request,'fechamento_letivo/imprimir_turma.html',{'turma':turma,'ano':ano,'fichas':fichas})

@login_required
@coordenacao_required
def relatorio_correcao_csv(request):
    ano=int(request.GET.get('ano') or timezone.localdate().year)
    fichas=FichaEstudanteFechamento.objects.filter(lote__ano_letivo=ano).filter(
        Q(aluno__isnull=True) | Q(situacao_preliminar__in=['PENDENCIA_NOTA','PENDENCIA_FREQUENCIA','PENDENCIA_AMBOS','SEM_DADOS']) | ~Q(divergencias=[]) | Q(disciplinas__media_anual__lt=6) | Q(disciplinas__media_anual__isnull=True)
    ).select_related('lote','lote__turma').prefetch_related('disciplinas').distinct().order_by('lote__turma','nome_extraido')
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']=f'attachment; filename="estudantes_para_correcao_{ano}.csv"'
    response.write('\\ufeff')
    writer=csv.writer(response,delimiter=';')
    writer.writerow(['Turma','Estudante','Matrícula','Média anual','Faltas','Frequência (%)','Situação preliminar','Disciplinas abaixo de 6,0','Disciplinas sem nota','Divergências'])
    for f in fichas:
        ds=list(f.disciplinas.all()); abaixo=' | '.join(d.nome for d in ds if d.media_anual is not None and d.media_anual < 6); sem_nota=' | '.join(d.nome for d in ds if d.media_anual is None); writer.writerow([str(f.lote.turma),f.nome_extraido,f.matricula_extraida,f.media_anual if f.media_anual is not None else '',f.faltas_total if f.faltas_total is not None else '',f.frequencia_percentual if f.frequencia_percentual is not None else '',f.get_situacao_preliminar_display(),abaixo,sem_nota,' | '.join(f.divergencias or [])])
    return response


@login_required
@coordenacao_required
def ata(request, conselho_id):
    from monitoramento_diario.models import AtribuicaoDisciplinaTurma
    conselho=get_object_or_404(ConselhoFinal.objects.select_related('turma'),pk=conselho_id)
    atribuicoes=AtribuicaoDisciplinaTurma.objects.filter(turma=conselho.turma,ativa=True,componente__in=conselho.disciplinas_selecionadas).select_related('professor')
    mapa={}
    for a in atribuicoes:
        mapa.setdefault(a.componente,[])
        if a.professor_id and a.professor.nome not in mapa[a.componente]: mapa[a.componente].append(a.professor.nome)
    professores_ata=[{'disciplina':d,'professores':mapa.get(d,[])} for d in conselho.disciplinas_selecionadas]
    return render(request,'fechamento_letivo/ata.html',{'conselho':conselho,'professores_ata':professores_ata})


@login_required
@coordenacao_required
def ata_pdf(request, conselho_id):
    import html
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.units import cm
    from monitoramento_diario.models import AtribuicaoDisciplinaTurma
    conselho=get_object_or_404(ConselhoFinal.objects.select_related('turma'),pk=conselho_id)
    buffer=io.BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,rightMargin=1.5*cm,leftMargin=1.5*cm,topMargin=1.3*cm,bottomMargin=1.3*cm)
    styles=getSampleStyleSheet()
    title=ParagraphStyle('AtaTitle',parent=styles['Title'],alignment=TA_CENTER,fontSize=13,leading=16)
    small=ParagraphStyle('AtaSmall',parent=styles['BodyText'],fontSize=8,leading=10)
    safe=lambda value: html.escape(str('—' if value is None or value == '' else value)).replace('\n','<br/>')
    story=[Paragraph('ESCOLA ESTADUAL RODOLFO AUGUSTO TRECHAUD CURVO',title),
        Paragraph('E.E.C.M. Rodolfo Augusto T. Curvo · Rua J, Quadra 09, nº 25 — Residencial Paiaguás — Cuiabá/MT — CEP 78.048-090',small),
        Paragraph('Código INEP: 51036533 · Telefone: (65) 3623-6967',small),Spacer(1,8),
        Paragraph('ATA DO CONSELHO DE CLASSE FINAL',title),Spacer(1,10)]
    story.append(Paragraph(f'<b>Ano letivo:</b> {conselho.ano_letivo} &nbsp;&nbsp; <b>Turma:</b> {safe(conselho.turma)}',styles['BodyText']))
    story.append(Paragraph(f'<b>Data:</b> {conselho.data_conselho:%d/%m/%Y} &nbsp;&nbsp; <b>Local:</b> {safe(conselho.local or "Escola Estadual Rodolfo Augusto Trechaud Curvo")}',styles['BodyText']))
    story.append(Paragraph(f'<b>Coordenador(a):</b> {safe(conselho.coordenador_nome)}',styles['BodyText']))
    story.append(Spacer(1,6))
    story.append(Paragraph('<b>Participantes:</b> '+safe(conselho.participantes),styles['BodyText']))
    story.append(Paragraph('<b>Resumo e encaminhamentos:</b> '+safe(conselho.resumo),styles['BodyText']))
    story.append(Spacer(1,8))
    story.append(Paragraph('<b>Disciplinas e docentes participantes</b>',styles['Heading3']))
    atribuicoes=AtribuicaoDisciplinaTurma.objects.filter(turma=conselho.turma,ativa=True,componente__in=conselho.disciplinas_selecionadas).select_related('professor')
    docentes={}
    for a in atribuicoes:
        docentes.setdefault(a.componente,[])
        if a.professor_id and a.professor.nome not in docentes[a.componente]: docentes[a.componente].append(a.professor.nome)
    dados_doc=[['Disciplina','Professor(es)']]
    for nome in conselho.disciplinas_selecionadas:
        dados_doc.append([safe(nome),safe(', '.join(docentes.get(nome,[])) or 'Professor não identificado na atribuição')])
    if len(dados_doc)==1: dados_doc.append(['Nenhuma disciplina selecionada','—'])
    tdoc=Table(dados_doc,colWidths=[6*cm,11*cm],repeatRows=1)
    tdoc.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eef5')),('GRID',(0,0),(-1,-1),.3,colors.grey),('FONTSIZE',(0,0),(-1,-1),8),('VALIGN',(0,0),(-1,-1),'TOP')]))
    story.extend([tdoc,Spacer(1,10),Paragraph('<b>Resultado final dos estudantes</b>',styles['Heading3'])])
    data=[['Estudante','Média geral','Freq.','Disciplinas abaixo de 6,0 / sem nota','Situação final']]
    for d in conselho.decisoes.select_related('ficha').prefetch_related('ficha__disciplinas').order_by('ficha__nome_extraido'):
        ds=list(d.ficha.disciplinas.all())
        alertas=[f"{x.nome}: {x.media_anual if x.media_anual is not None else 'SEM NOTA'}" for x in ds if x.media_anual is None or x.media_anual < 6]
        data.append([safe(d.ficha.nome_extraido),safe(d.ficha.media_anual),safe(f'{d.ficha.frequencia_percentual}%' if d.ficha.frequencia_percentual is not None else '—'),safe('; '.join(alertas) or '—'),safe(d.get_situacao_final_display())])
    table=Table(data,colWidths=[4.5*cm,1.7*cm,1.5*cm,5.8*cm,3.5*cm],repeatRows=1)
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eef5')),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cbd5e1')),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7),('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f8fafc')]),('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4)]))
    story.extend([table,Spacer(1,12),Paragraph('<b>Justificativas das decisões do Conselho:</b>',styles['Heading3'])])
    for d in conselho.decisoes.exclude(justificativa='').select_related('ficha'):
        story.append(Paragraph(f'<b>{safe(d.ficha.nome_extraido)}:</b> {safe(d.justificativa)}',small))
    story.extend([Spacer(1,28),Paragraph('__________________________________________ &nbsp;&nbsp;&nbsp; __________________________________________',styles['BodyText']),Paragraph(f'Coordenação: {safe(conselho.coordenador_nome)} &nbsp;&nbsp;&nbsp; Direção',small)])
    doc.build(story)
    response=HttpResponse(buffer.getvalue(),content_type='application/pdf')
    response['Content-Disposition']=f'inline; filename="ata_conselho_final_{conselho.ano_letivo}.pdf"'
    return response
