from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from .utils import render_smart
from django.http import JsonResponse
from django.db.models import Q
from alunos.models import Aluno
from django.db.models import Count
from django.utils import timezone
from turmas.models import Turma
from ocorrencias.models import Ocorrencia
from mapeamento_aprendizagem.models import RegistroMapeamento, ResultadoDiagnostico



@login_required
def home_view(request):
    usuario = request.user
    if getattr(usuario, "perfil", "") == "MONITORAMENTO":
        from django.shortcuts import redirect
        return redirect("monitoramento_diario:meu_painel")

    contexto = {
        'nome_completo': usuario.get_full_name(),
        'perfil': usuario.get_perfil_display() if hasattr(usuario, 'get_perfil_display') else '',
        'cpf': getattr(usuario, 'cpf', ''),
        'total_alunos': Aluno.objects.count(),
        'total_turmas': Turma.objects.count(),
        'total_paed': Aluno.objects.filter(aluno_paed=True).count(),
        'total_busca_ativa': Aluno.objects.filter(aluno_busca_ativa=True).count(),
        'ocorrencias_abertas': Ocorrencia.objects.filter(status='ABERTA').count(),
        'mapeamentos_ano': RegistroMapeamento.objects.filter(ano_letivo=timezone.localdate().year).count(),
        'diagnosticos_ano': ResultadoDiagnostico.objects.filter(ano_letivo=timezone.localdate().year).count(),
    }

    # R60.20 — indicadores agregados para a Central de Acompanhamentos.
    # Imports locais evitam acoplamento circular entre módulos.
    try:
        from monitoramento_diario.models import ImportacaoMonitoramento, ProfessorMonitorado, RegistroAtribuicaoMonitoramento, ConferenciaAnoLetivo
        importacao_atual = ImportacaoMonitoramento.objects.filter(atual=True).order_by('-importado_em').first()
        contexto.update({
            'total_professores_monitorados': ProfessorMonitorado.objects.count(),
            'total_atribuicoes_monitoradas': RegistroAtribuicaoMonitoramento.objects.filter(importacao=importacao_atual).count() if importacao_atual else 0,
            'total_atribuicoes_pendentes': RegistroAtribuicaoMonitoramento.objects.filter(importacao=importacao_atual, atribuicao_vigente=True, teve_lancamento=False).count() if importacao_atual else 0,
            'total_conferencias_ano': ConferenciaAnoLetivo.objects.filter(ano=timezone.localdate().year).count(),
        })
    except Exception:
        contexto.update({'total_professores_monitorados': 0, 'total_atribuicoes_monitoradas': 0, 'total_atribuicoes_pendentes': 0, 'total_conferencias_ano': 0})

    try:
        from horarios.models import ArquivoHorario, PaginaProfessor
        contexto.update({
            'total_arquivos_horarios': ArquivoHorario.objects.count(),
            'total_horarios_publicados': ArquivoHorario.objects.filter(publicado=True).count(),
            'total_professores_com_horario': PaginaProfessor.objects.filter(ativo=True).values('professor_id').distinct().count(),
        })
    except Exception:
        contexto.update({'total_arquivos_horarios': 0, 'total_horarios_publicados': 0, 'total_professores_com_horario': 0})

    try:
        from frequencia.models import Frequencia
        contexto['total_lancamentos_frequencia'] = Frequencia.objects.count()
    except Exception:
        contexto['total_lancamentos_frequencia'] = 0

    template, contexto = render_smart(request, "core/home.html", contexto)
    return render(request, template, contexto)


@login_required
def buscar_alunos_autocomplete(request):

    q = request.GET.get("q","").strip()

    if len(q) < 2:
        return JsonResponse({"results":[]})

    alunos = (
        Aluno.objects
        .select_related("turma")
        .annotate(total_ocorrencias=Count("ocorrencias"))
        .only(
            "id",
            "nome",
            "matricula",
            "nome_mae",
            "turma__nome",
            "turma__ano_escolar"
        )
        .filter(
            Q(nome__icontains=q) |
            Q(matricula__icontains=q) |
            Q(nome_mae__icontains=q)
        )
        .order_by("nome")[:8]
    )

    results = []

    for aluno in alunos:

        turma = ""

        if aluno.turma:
            turma = f"{aluno.turma.ano_escolar} - Turma {aluno.turma.nome}"

        results.append({
            "id": aluno.id,
            "nome": aluno.nome,
            "matricula": aluno.matricula,
            "turma": turma,
            "ocorrencias": aluno.total_ocorrencias,

            "url_relatorio": f"/alunos/relatorio/{aluno.matricula}/",
            "url_ocorrencia": f"/ocorrencias/nova/?matricula={aluno.matricula}",
            "url_ocorrencias": f"/ocorrencias/?matricula={aluno.matricula}",
        })

    return JsonResponse({"results":results})