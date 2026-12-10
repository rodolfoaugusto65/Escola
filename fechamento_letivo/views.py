import io
import csv
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from alunos.models import Aluno
from turmas.models import Turma
from .models import LoteFechamento, FichaEstudanteFechamento, DisciplinaFechamento, ConselhoFinal, DecisaoConselhoFinal, HistoricoDecisaoConselhoFinal
from .services import ler_pdf


def pode_coordenar(user):
    return user.is_authenticated and (user.is_superuser or getattr(user, 'pode_gerenciar_monitoramento_diario', False))


coordenacao_required = user_passes_test(pode_coordenar)


@login_required
@coordenacao_required
def painel(request):
    ano = int(request.GET.get('ano') or timezone.localdate().year)
    lotes = LoteFechamento.objects.filter(ano_letivo=ano).select_related('turma','enviado_por')
    fichas = FichaEstudanteFechamento.objects.filter(lote__ano_letivo=ano).select_related('aluno','lote','lote__turma')
    contexto = {
        'ano': ano, 'lotes': lotes,
        'total_fichas': fichas.count(),
        'vinculados': fichas.filter(aluno__isnull=False).count(),
        'divergencias': fichas.exclude(divergencias=[]).count() + fichas.filter(aluno__isnull=True).count(),
        'pendentes': fichas.exclude(situacao_preliminar__in=['APROVACAO','TRANSFERIDO']).count(),
        'conselhos': ConselhoFinal.objects.filter(ano_letivo=ano).select_related('turma'),
        'turmas': Turma.objects.filter(ano_letivo=ano).order_by('ano_escolar','nome','turno'),
    }
    return render(request,'fechamento_letivo/painel.html',contexto)


@login_required
@coordenacao_required
def importar(request):
    if request.method == 'POST':
        turma = get_object_or_404(Turma, pk=request.POST.get('turma'))
        ano = int(request.POST.get('ano_letivo') or turma.ano_letivo)
        arquivos = request.FILES.getlist('arquivos')
        if not arquivos:
            messages.error(request,'Selecione ao menos um PDF.')
            return redirect('fechamento_letivo:painel')
        criados = 0
        for arquivo in arquivos:
            if not arquivo.name.lower().endswith('.pdf'):
                messages.error(request, f'{arquivo.name}: somente arquivos PDF são aceitos.')
                continue
            lote = LoteFechamento.objects.create(
                turma=turma, ano_letivo=ano, arquivo=arquivo, nome_original=arquivo.name,
                enviado_por=request.user, status='EM_CONFERENCIA')
            try:
                registros = ler_pdf(lote.arquivo)
                vinculados = divergentes = 0
                with transaction.atomic():
                    matriculas_processadas=set()
                    duplicadas_no_pdf=0
                    for dados in registros:
                        if dados['matricula'] and dados['matricula'] in matriculas_processadas:
                            duplicadas_no_pdf += 1
                            continue
                        if dados['matricula']:
                            matriculas_processadas.add(dados['matricula'])
                        aluno = Aluno.objects.filter(matricula=dados['matricula']).first() if dados['matricula'] else None
                        divergencias = list(dados['divergencias'])
                        if not aluno:
                            divergencias.append('Estudante não localizado no cadastro do GerEdu pela matrícula.')
                            divergentes += 1
                        else:
                            vinculados += 1
                            if aluno.turma_id and aluno.turma_id != turma.id:
                                divergencias.append('A turma atual do cadastro difere da turma selecionada para importação.')
                        ficha = FichaEstudanteFechamento.objects.create(
                            lote=lote, aluno=aluno, matricula_extraida=dados['matricula'],
                            nome_extraido=dados['nome'], turma_extraida=dados['turma'],
                            resultado_origem=dados['resultado'], media_anual=dados['media'],
                            faltas_total=dados['faltas'], carga_horaria_prevista=dados['ch_prev'],
                            carga_horaria_cursada=dados['ch_curs'], frequencia_percentual=dados['frequencia'],
                            dados_extraidos={'pagina':dados['pagina'],'ano':dados['ano']},
                            texto_original=dados['texto'], divergencias=divergencias)
                        ficha.calcular_situacao()
                        ficha.save(update_fields=['situacao_preliminar'])
                        for disc in dados['disciplinas']:
                            DisciplinaFechamento.objects.create(ficha=ficha,nome=disc['nome'],
                                media_anual=disc['media_anual'],faltas=disc['faltas'],
                                carga_prevista=disc['carga_prevista'],carga_cursada=disc['carga_cursada'],
                                dados_bimestres=disc['dados_bimestres'],linha_original=disc['linha_original'])
                lote.total_paginas=len(registros); lote.total_vinculados=vinculados
                lote.total_divergencias=divergentes + sum(len(x['divergencias']) for x in registros)
                if duplicadas_no_pdf:
                    lote.observacoes=f'{duplicadas_no_pdf} página(s) duplicada(s) no mesmo PDF foram ignoradas para evitar duplicidade de estudante.'
                lote.save(update_fields=['total_paginas','total_vinculados','total_divergencias','observacoes'])
                criados += 1
            except Exception as exc:
                lote.observacoes=f'Falha na leitura automática: {type(exc).__name__}: {exc}'
                lote.save(update_fields=['observacoes'])
                messages.error(request,f'{arquivo.name}: falha na leitura. O arquivo foi preservado para conferência.')
        if criados:
            messages.success(request,f'{criados} arquivo(s) processado(s). Confira as divergências antes do conselho.')
        return redirect('fechamento_letivo:painel')
    return redirect('fechamento_letivo:painel')


@login_required
@coordenacao_required
def detalhe_turma(request, turma_id):
    turma=get_object_or_404(Turma,pk=turma_id)
    ano=int(request.GET.get('ano') or turma.ano_letivo)
    fichas=FichaEstudanteFechamento.objects.filter(lote__turma=turma,lote__ano_letivo=ano).select_related('aluno','lote').order_by('nome_extraido')
    conselho=ConselhoFinal.objects.filter(turma=turma,ano_letivo=ano).first()
    return render(request,'fechamento_letivo/turma.html',{'turma':turma,'ano':ano,'fichas':fichas,'conselho':conselho})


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
    fichas=FichaEstudanteFechamento.objects.filter(lote__turma=turma,lote__ano_letivo=ano).select_related('aluno').order_by('nome_extraido')
    if request.method=='POST':
        if conselho.status=='FINALIZADO':
            messages.error(request,'Este conselho já foi finalizado. Reabra mediante procedimento administrativo.')
            return redirect('fechamento_letivo:conselho_final',turma_id=turma.pk)
        conselho.data_conselho=request.POST.get('data_conselho') or conselho.data_conselho
        conselho.local=request.POST.get('local','')
        conselho.participantes=request.POST.get('participantes','')
        conselho.resumo=request.POST.get('resumo','')
        conselho.save()
        invalidos=[]
        for ficha in fichas:
            situacao=request.POST.get(f'situacao_{ficha.pk}')
            justificativa=request.POST.get(f'justificativa_{ficha.pk}','').strip()
            if not situacao: continue
            padrao = {'APROVACAO':'APROVADO','PENDENCIA_NOTA':'RETIDO_NOTA','PENDENCIA_FREQUENCIA':'RETIDO_FREQUENCIA','PENDENCIA_AMBOS':'RETIDO_AMBOS','TRANSFERIDO':'TRANSFERIDO','RECLASSIFICADO':'RECLASSIFICADO','SEM_DADOS':'SEM_RESULTADO'}.get(ficha.situacao_preliminar,'SEM_RESULTADO')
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
    padroes={'APROVACAO':'APROVADO','PENDENCIA_NOTA':'RETIDO_NOTA','PENDENCIA_FREQUENCIA':'RETIDO_FREQUENCIA','PENDENCIA_AMBOS':'RETIDO_AMBOS','TRANSFERIDO':'TRANSFERIDO','RECLASSIFICADO':'RECLASSIFICADO','SEM_DADOS':'SEM_RESULTADO'}
    linhas=[{'ficha':f,'decisao':decisoes.get(f.pk),'sugestao':padroes.get(f.situacao_preliminar,'SEM_RESULTADO')} for f in fichas]
    return render(request,'fechamento_letivo/conselho.html',{'turma':turma,'ano':ano,'conselho':conselho,'linhas':linhas})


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
def relatorio_correcao(request):
    ano=int(request.GET.get('ano') or timezone.localdate().year)
    fichas=FichaEstudanteFechamento.objects.filter(lote__ano_letivo=ano).filter(
        Q(aluno__isnull=True) | Q(situacao_preliminar__in=['PENDENCIA_NOTA','PENDENCIA_FREQUENCIA','PENDENCIA_AMBOS','SEM_DADOS']) | ~Q(divergencias=[])
    ).select_related('aluno','lote','lote__turma').order_by('lote__turma','nome_extraido')
    return render(request,'fechamento_letivo/correcao.html',{'ano':ano,'fichas':fichas})


@login_required
@coordenacao_required
def relatorio_correcao_csv(request):
    ano=int(request.GET.get('ano') or timezone.localdate().year)
    fichas=FichaEstudanteFechamento.objects.filter(lote__ano_letivo=ano).filter(
        Q(aluno__isnull=True) | Q(situacao_preliminar__in=['PENDENCIA_NOTA','PENDENCIA_FREQUENCIA','PENDENCIA_AMBOS','SEM_DADOS']) | ~Q(divergencias=[])
    ).select_related('lote','lote__turma').order_by('lote__turma','nome_extraido')
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']=f'attachment; filename="estudantes_para_correcao_{ano}.csv"'
    response.write('\\ufeff')
    writer=csv.writer(response,delimiter=';')
    writer.writerow(['Turma','Estudante','Matrícula','Média anual','Faltas','Frequência (%)','Situação preliminar','Divergências'])
    for f in fichas:
        writer.writerow([str(f.lote.turma),f.nome_extraido,f.matricula_extraida,f.media_anual or '',f.faltas_total if f.faltas_total is not None else '',f.frequencia_percentual or '',f.get_situacao_preliminar_display(),' | '.join(f.divergencias or [])])
    return response


@login_required
@coordenacao_required
def ata(request, conselho_id):
    conselho=get_object_or_404(ConselhoFinal.objects.select_related('turma'),pk=conselho_id)
    return render(request,'fechamento_letivo/ata.html',{'conselho':conselho})


@login_required
@coordenacao_required
def ata_pdf(request, conselho_id):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.lib.units import cm
    conselho=get_object_or_404(ConselhoFinal.objects.select_related('turma'),pk=conselho_id)
    buffer=io.BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,rightMargin=1.7*cm,leftMargin=1.7*cm,topMargin=1.6*cm,bottomMargin=1.6*cm)
    styles=getSampleStyleSheet()
    title=ParagraphStyle('AtaTitle',parent=styles['Title'],alignment=TA_CENTER,fontSize=14,leading=18)
    story=[Paragraph('ATA DO CONSELHO DE CLASSE FINAL',title),Spacer(1,12)]
    turma=str(conselho.turma)
    story.append(Paragraph(f'<b>Ano letivo:</b> {conselho.ano_letivo} &nbsp;&nbsp; <b>Turma:</b> {turma}',styles['BodyText']))
    story.append(Paragraph(f'<b>Data:</b> {conselho.data_conselho:%d/%m/%Y} &nbsp;&nbsp; <b>Local:</b> {conselho.local or "Não informado"}',styles['BodyText']))
    story.append(Spacer(1,8))
    story.append(Paragraph('<b>Participantes:</b> '+(conselho.participantes or 'Não informado').replace('\\n','<br/>'),styles['BodyText']))
    story.append(Spacer(1,8))
    story.append(Paragraph('<b>Resumo e encaminhamentos:</b> '+(conselho.resumo or 'Sem observações registradas.').replace('\\n','<br/>'),styles['BodyText']))
    story.append(Spacer(1,12))
    data=[['Estudante','Média','Freq.','Situação final']]
    for d in conselho.decisoes.select_related('ficha').order_by('ficha__nome_extraido'):
        data.append([d.ficha.nome_extraido, str(d.ficha.media_anual or '—'), f'{d.ficha.frequencia_percentual or "—"}%', d.get_situacao_final_display()])
    table=Table(data,colWidths=[7.0*cm,2.0*cm,2.0*cm,6.0*cm],repeatRows=1)
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eef5')),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cbd5e1')),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f8fafc')]),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5)]))
    story.extend([table,Spacer(1,14),Paragraph('<b>Justificativas das decisões do Conselho:</b>',styles['Heading3'])])
    for d in conselho.decisoes.exclude(justificativa='').select_related('ficha'):
        story.append(Paragraph(f'<b>{d.ficha.nome_extraido}:</b> {d.justificativa}',styles['BodyText']))
    story.extend([Spacer(1,28),Paragraph('______________________________________________________________',styles['BodyText']),Paragraph('Assinaturas dos participantes',styles['BodyText'])])
    doc.build(story)
    response=HttpResponse(buffer.getvalue(),content_type='application/pdf')
    response['Content-Disposition']=f'inline; filename="ata_conselho_final_{conselho.ano_letivo}.pdf"'
    return response
