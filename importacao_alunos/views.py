from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from alunos.models import Aluno
from turmas.models import Turma
from .models import LoteImportacaoAlunos
from .services import prepare_import


def pode_importar(user):
    return user.is_authenticated and (
        user.is_superuser or (
            user.pode_gerenciar_area("alunos") and user.pode_gerenciar_area("turmas")
        )
    )


importacao_required = user_passes_test(pode_importar)


def normaliza_ano(value):
    import re
    m = re.search(r"\d+", str(value or ""))
    return m.group(0) if m else ""


def normaliza_turno(value):
    value = (value or "").upper()
    if value in ("VES", "VESPERTINO"):
        return "VES"
    if value in ("NOT", "NOTURNO"):
        return "NOT"
    if value in ("MAT", "MATUTINO"):
        return "MAT"
    if value in ("INT", "INTEGRAL"):
        return "INT"
    return value


def etapa_por_ano(ano, turma_nome=""):
    numero = int(normaliza_ano(ano) or 0)
    if "EPT" in str(turma_nome).upper() or "TÉCN" in str(turma_nome).upper() or "TECN" in str(turma_nome).upper():
        return "TEC"
    if 1 <= numero <= 3:
        return "EM"
    if 6 <= numero <= 9:
        return "EF"
    return ""


def localizar_turma(row, turmas):
    ano = str(row.get("ano_letivo") or "")
    grade = normaliza_ano(row.get("ano_escolar"))
    nome = (row.get("turma_nome") or "").strip().upper()
    turno = normaliza_turno(row.get("turno_origem"))
    etapa = etapa_por_ano(grade, nome)
    for turma in turmas:
        if (
            str(turma.ano_letivo) == ano
            and normaliza_ano(turma.ano_escolar) == grade
            and turma.nome.strip().upper() == nome
            and turma.turno == turno
            and (not etapa or turma.etapa == etapa)
        ):
            return turma
    return None


@login_required
@importacao_required
def painel(request):
    from django.db.models import Sum
    lotes = list(LoteImportacaoAlunos.objects.select_related("criado_por")[:20])
    for lote in lotes:
        lote.turmas_resumo = sorted({f"{r.get('ano_escolar','')} {r.get('turma_nome','')} · {r.get('turno_origem','')}".strip() for r in (lote.dados or []) if r.get('turma_nome')})
    totais = LoteImportacaoAlunos.objects.aggregate(
        registros=Sum('total_extraidos'), novos=Sum('total_novos'), atualizados=Sum('total_atualizados')
    )
    return render(request, "importacao_alunos/painel.html", {
        "lotes": lotes, "total_lotes": LoteImportacaoAlunos.objects.count(),
        "total_registros": totais['registros'] or 0, "total_novos": totais['novos'] or 0,
        "total_atualizados": totais['atualizados'] or 0,
    })


@login_required
@importacao_required
@require_POST
def analisar(request):
    fichas_list = request.FILES.getlist("pdf_fichas")
    responsaveis_list = request.FILES.getlist("pdf_responsaveis")
    if not fichas_list or not responsaveis_list:
        messages.error(request, "Envie ao menos um PDF em cada grupo: Ficha Individual e Pais e Filhos.")
        return redirect("importacao_alunos:painel")
    if any(not f.name.lower().endswith(".pdf") for f in fichas_list + responsaveis_list):
        messages.error(request, "Todos os arquivos precisam estar no formato PDF.")
        return redirect("importacao_alunos:painel")
    from pypdf import PdfWriter
    from io import BytesIO
    def combinar(arquivos):
        writer = PdfWriter()
        for arquivo in arquivos:
            arquivo.seek(0); writer.append(arquivo)
        buffer = BytesIO(); writer.write(buffer); buffer.seek(0)
        return buffer
    lote = LoteImportacaoAlunos.objects.create(pdf_fichas=fichas_list[0], pdf_responsaveis=responsaveis_list[0], criado_por=request.user, status="ANALISADO")
    try:
        fichas_pdf = combinar(fichas_list)
        responsaveis_pdf = combinar(responsaveis_list)
        dados, resumo = prepare_import(fichas_pdf, responsaveis_pdf)
        # Preserva os PDFs completos combinados no lote para auditoria e reprocessamento.
        if len(fichas_list) > 1:
            lote.pdf_fichas.save(f"fichas_combinadas_{lote.pk}.pdf", fichas_pdf, save=False)
        if len(responsaveis_list) > 1:
            lote.pdf_responsaveis.save(f"responsaveis_combinados_{lote.pk}.pdf", responsaveis_pdf, save=False)
        resumo["arquivos_fichas"] = len(fichas_list)
        resumo["arquivos_responsaveis"] = len(responsaveis_list)
        lote.dados = dados; lote.resumo = resumo; lote.total_extraidos = len(dados)
        lote.log = "Análise concluída. Nenhum aluno foi gravado ainda. PDFs cruzados por código do estudante; quando necessário, por nome único."
        lote.save()
        messages.success(request, f"Análise concluída: {len(dados)} registros em {len(fichas_list)} ficha(s) e {len(responsaveis_list)} arquivo(s) de responsáveis. Revise antes de importar.")
    except Exception as exc:
        lote.status = "ERRO"; lote.log = f"{type(exc).__name__}: {exc}"; lote.save(update_fields=["status", "log"])
        messages.error(request, "Não foi possível analisar os PDFs. O lote e os arquivos enviados foram preservados para diagnóstico.")
    return redirect("importacao_alunos:revisao", lote_id=lote.pk)


@login_required
@importacao_required
def revisao(request, lote_id):
    lote = get_object_or_404(LoteImportacaoAlunos, pk=lote_id)
    turmas = list(Turma.objects.all())
    rows = []
    codigos = [str(x.get("codigo") or "").strip() for x in lote.dados if x.get("codigo")]
    existentes = {a.matricula: a for a in Aluno.objects.filter(matricula__in=codigos)}
    for row in lote.dados:
        turma = localizar_turma(row, turmas)
        aluno = existentes.get(str(row.get("codigo") or "").strip())
        pendencias = []
        if not row.get("codigo"): pendencias.append("Sem código/matrícula")
        if not row.get("nome"): pendencias.append("Sem nome")
        if not row.get("data_nascimento"): pendencias.append("Data de nascimento ausente/inválida")
        if not row.get("data_matricula") and not aluno: pendencias.append("Data de matrícula ausente")
        if not turma: pendencias.append("Turma não cadastrada ou não correspondente")
        if row.get("vinculo_responsavel") == "NAO_ENCONTRADO": pendencias.append("Responsáveis não localizados")
        rows.append({
            "row": row, "aluno_existente": bool(aluno), "turma": turma,
            "pendencias": pendencias,
        })
    faltam_turmas = sorted({
        f'{r["row"].get("ano_letivo")} · {r["row"].get("ano_escolar")} {r["row"].get("turma_nome")} · {r["row"].get("turno_origem")}'
        for r in rows if not r["turma"]
    })
    pode_confirmar = lote.status == "ANALISADO" and not any(
        not x["row"].get("codigo") or not x["row"].get("nome") or
        not x["row"].get("data_nascimento") or not x["turma"] or
        (not x["row"].get("data_matricula") and not x["aluno_existente"])
        for x in rows
    )
    return render(request, "importacao_alunos/revisao.html", {
        "lote": lote, "rows": rows, "resumo": lote.resumo,
        "faltam_turmas": faltam_turmas, "pode_confirmar": pode_confirmar,
    })


@login_required
@importacao_required
@require_POST
def confirmar(request, lote_id):
    lote = get_object_or_404(LoteImportacaoAlunos, pk=lote_id)
    if lote.status != "ANALISADO":
        messages.error(request, "Este lote não está disponível para importação.")
        return redirect("importacao_alunos:revisao", lote_id=lote.pk)
    turmas = list(Turma.objects.all())
    rows = lote.dados
    codigos = [str(x.get("codigo") or "").strip() for x in rows if x.get("codigo")]
    existentes = {a.matricula: a for a in Aluno.objects.filter(matricula__in=codigos)}
    erros = []
    for row in rows:
        if not row.get("codigo") or not row.get("nome") or not row.get("data_nascimento"):
            erros.append(row.get("nome") or row.get("codigo") or "Registro sem identificação")
        if not localizar_turma(row, turmas):
            erros.append(f'{row.get("nome")}: turma não localizada')
        if not row.get("data_matricula") and row.get("codigo") not in existentes:
            erros.append(f'{row.get("nome")}: data de matrícula ausente')
    if erros:
        messages.error(request, "Importação bloqueada. Corrija as pendências antes de confirmar.")
        return redirect("importacao_alunos:revisao", lote_id=lote.pk)

    novos = atualizados = 0
    with transaction.atomic():
        lote = LoteImportacaoAlunos.objects.select_for_update().get(pk=lote.pk)
        if lote.status != "ANALISADO":
            messages.error(request, "Este lote já foi processado por outro envio.")
            return redirect("importacao_alunos:revisao", lote_id=lote.pk)
        for row in rows:
            matricula = str(row["codigo"]).strip()
            turma = localizar_turma(row, turmas)
            aluno = existentes.get(matricula)
            transferido = bool(row.get("transferido"))
            historico_partes = []
            situacao = row.get("situacao") or "CURSANDO"
            if situacao == "TRANSFERIDO DA ESCOLA":
                historico_partes.append(
                    f"Transferido da escola em {row['data_transferencia']}."
                    if row.get("data_transferencia") else "Transferido da escola."
                )
            if situacao == "TRANSFERIDO DA TURMA":
                historico_partes.append(
                    f"Transferido de turma em {row['data_transferencia']}."
                    if row.get("data_transferencia") else "Transferido de turma."
                )
            if row.get("reclassificado"):
                historico_partes.append("Aluno reclassificado.")
            if row.get("observacao"):
                historico_partes.append(row["observacao"])
            historico_novo = "\n".join(historico_partes)

            campos = {
                "nome": row["nome"][:150],
                "data_nascimento": row["data_nascimento"],
                "data_matricula": row.get("data_matricula") or aluno.data_matricula,
                "turma": turma,
                "turma_ano_letivo": turma.ano_letivo,
                "turma_etapa": turma.etapa,
                "turma_ano_escolar": turma.ano_escolar,
                "turma_nome": turma.nome,
                "nome_pai": row.get("nome_pai") or (aluno.nome_pai if aluno else ""),
                "nome_mae": row.get("nome_mae") or (aluno.nome_mae if aluno else ""),
                "telefone_responsavel": row.get("telefone1") or (aluno.telefone_responsavel if aluno else ""),
                "nome_telefone_responsavel": row.get("responsavel") or (aluno.nome_telefone_responsavel if aluno else ""),
                "telefone_responsavel2": row.get("telefone2") or (aluno.telefone_responsavel2 if aluno else ""),
                "nome_telefone_responsavel2": row.get("responsavel") or (aluno.nome_telefone_responsavel2 if aluno else ""),
                "situacao": situacao,
                "transferido": transferido,
                "data_transferencia": row.get("data_transferencia"),
                "reclassificado": bool(row.get("reclassificado")),
            }
            if aluno:
                # Preserva flags pedagógicas e dados de acompanhamento já mantidos no GerEdu.
                for campo, valor in campos.items():
                    setattr(aluno, campo, valor)
                if historico_novo:
                    atual = (aluno.historico or "").strip()
                    if historico_novo not in atual:
                        aluno.historico = "\n".join(x for x in [atual, historico_novo] if x)
                aluno.atualizado_por = request.user
                aluno.save()
                atualizados += 1
            else:
                aluno = Aluno(
                    matricula=matricula,
                    **campos,
                    historico=historico_novo,
                    criado_por=request.user,
                    atualizado_por=request.user,
                    possui_dependencia=False,
                    aluno_trabalhador=False,
                    aluno_paed=False,
                    observacao_paed="",
                    aluno_busca_ativa=False,
                    recomposicao=False,
                )
                aluno.save()
                novos += 1
    lote.status = "IMPORTADO"
    lote.total_novos = novos
    lote.total_atualizados = atualizados
    lote.total_ignorados = 0
    lote.processado_em = timezone.now()
    lote.log = f"Importação concluída por {request.user}: {novos} novos, {atualizados} atualizados."
    lote.save(update_fields=["status", "total_novos", "total_atualizados", "total_ignorados", "processado_em", "log"])
    messages.success(request, f"Importação concluída: {novos} novos e {atualizados} atualizados.")
    return redirect("importacao_alunos:revisao", lote_id=lote.pk)
