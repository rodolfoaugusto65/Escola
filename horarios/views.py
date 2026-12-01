from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.http import FileResponse, Http404
from django.views.decorators.http import require_POST
from django.db.models import Q
from .models import ArquivoHorario, PaginaProfessor
from usuarios.models import Usuario


def gerencial(user):
    return bool(user.is_superuser or getattr(user, 'perfil', '') in ('DIRECAO','COORD','SECRETARIA') or getattr(user,'pode_gerenciar_usuarios',False) or getattr(user,'pode_gerenciar_monitoramento_diario',False))


def professores_ativos():
    return Usuario.objects.filter(perfil__in=('PROF','MONITORAMENTO'), is_active=True).order_by('first_name','last_name','username')

@login_required
def central(request):
    if not gerencial(request.user):
        return redirect('horarios:meus')
    if request.method == 'POST' and request.POST.get('acao') == 'upload':
        turno=request.POST.get('turno'); upload=request.FILES.get('arquivo')
        if turno not in ('VESPERTINO','NOTURNO') or not upload or not upload.name.lower().endswith('.pdf'):
            messages.error(request,'Selecione um turno e um PDF válido.')
        else:
            obj, created=ArquivoHorario.objects.get_or_create(turno=turno, defaults={'arquivo':upload,'atualizado_por':request.user})
            if not created:
                obj.arquivo=upload; obj.versao += 1; obj.publicado=False; obj.atualizado_por=request.user; obj.save()
            messages.success(request,'PDF atualizado. A publicação foi desativada para permitir conferência dos vínculos.')
        return redirect('horarios:central')
    q=request.GET.get('q','').strip(); turno=request.GET.get('turno','')
    arquivos=ArquivoHorario.objects.all()
    professores=professores_ativos()
    mappings=PaginaProfessor.objects.select_related('professor','arquivo_horario').filter(ativo=True)
    if q: mappings=mappings.filter(Q(professor__first_name__icontains=q)|Q(professor__last_name__icontains=q)|Q(professor__username__icontains=q))
    if turno in ('VESPERTINO','NOTURNO'): mappings=mappings.filter(arquivo_horario__turno=turno)
    vinculados=PaginaProfessor.objects.filter(ativo=True).values_list('professor_id',flat=True).distinct()
    return render(request,'horarios/central.html',{'arquivos':arquivos,'professores':professores,'paginas':mappings,'q':q,'turno_filtro':turno,'total_professores':professores.count(),'total_vinculados':professores.filter(pk__in=vinculados).count(),'total_sem_vinculo':professores.exclude(pk__in=vinculados).count(),'sem_vinculo':professores.exclude(pk__in=vinculados)})

@login_required
def meus(request):
    mappings=PaginaProfessor.objects.filter(professor=request.user,ativo=True,arquivo_horario__publicado=True).select_related('arquivo_horario')
    return render(request,'horarios/meus.html',{'mappings':mappings})

@login_required
@require_POST
def publicar(request, pk):
    if not gerencial(request.user): raise Http404
    arquivo=get_object_or_404(ArquivoHorario,pk=pk)
    if not arquivo.paginas_professores.filter(ativo=True).exists():
        messages.error(request,'Não é possível publicar: ainda não há vínculos ativos de professores para este turno.')
    else:
        arquivo.publicado=True; arquivo.atualizado_por=request.user; arquivo.save()
        messages.success(request,f'Horário {arquivo.get_turno_display()} publicado para os professores.')
    return redirect('horarios:central')

@login_required
@require_POST
def salvar_mapeamento(request):
    if not gerencial(request.user): raise Http404
    professor=get_object_or_404(professores_ativos(),pk=request.POST.get('professor'))
    arquivo=get_object_or_404(ArquivoHorario,pk=request.POST.get('arquivo'))
    try: pagina=int(request.POST.get('pagina'))
    except (TypeError,ValueError): pagina=0
    if pagina<1: messages.error(request,'Informe uma página válida, começando por 1.')
    else:
        PaginaProfessor.objects.update_or_create(professor=professor,arquivo_horario=arquivo,defaults={'pagina_pdf':pagina,'ativo':True})
        messages.success(request,f'Vínculo salvo: {professor.get_full_name()} — página {pagina}.')
    return redirect('horarios:central')

@login_required
@require_POST
def desativar_mapeamento(request, pk):
    if not gerencial(request.user): raise Http404
    mapping=get_object_or_404(PaginaProfessor,pk=pk)
    mapping.ativo=False; mapping.save(update_fields=['ativo'])
    messages.success(request,'Vínculo desativado. O histórico do vínculo foi preservado.')
    return redirect('horarios:central')

@login_required
def visualizar_pdf(request, mapping_id):
    mapping=get_object_or_404(PaginaProfessor,pk=mapping_id,ativo=True)
    if not gerencial(request.user) and mapping.professor_id != request.user.id: raise Http404
    if not mapping.arquivo_horario.publicado and not gerencial(request.user): raise Http404
    try: return FileResponse(mapping.arquivo_horario.arquivo.open('rb'),content_type='application/pdf')
    except Exception: raise Http404
