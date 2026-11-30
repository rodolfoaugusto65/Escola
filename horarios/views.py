from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.http import FileResponse, Http404
from django.views.decorators.http import require_POST
from django.core.files.storage import default_storage
from .models import ArquivoHorario, PaginaProfessor
from usuarios.models import Usuario


def gerencial(user):
    return user.is_superuser or getattr(user,'perfil',None) in ('DIRECAO','COORD','SECRETARIA') or getattr(user,'pode_gerenciar_usuarios',False)

@login_required
def central(request):
    if not gerencial(request.user):
        return redirect('horarios:meus')
    if request.method == 'POST':
        turno=request.POST.get('turno')
        upload=request.FILES.get('arquivo')
        if turno not in ('VESPERTINO','NOTURNO') or not upload or not upload.name.lower().endswith('.pdf'):
            messages.error(request,'Selecione o turno e um arquivo PDF válido.')
        else:
            obj,created=ArquivoHorario.objects.get_or_create(turno=turno,defaults={'arquivo':upload,'atualizado_por':request.user})
            if not created:
                obj.arquivo=upload; obj.versao += 1; obj.publicado=False; obj.atualizado_por=request.user; obj.save()
            messages.success(request,'Horário salvo como versão em conferência. Confira os vínculos antes de publicar.')
        return redirect('horarios:central')
    arquivos = ArquivoHorario.objects.all()
    professores = Usuario.objects.filter(perfil__in=['PROF','MONITORAMENTO']).order_by('first_name','last_name')
    return render(request,'horarios/central.html',{'arquivos':arquivos,'professores':professores,'paginas':PaginaProfessor.objects.select_related('professor','arquivo_horario')})

@login_required
def meus(request):
    mappings = PaginaProfessor.objects.filter(professor=request.user,ativo=True,arquivo_horario__publicado=True).select_related('arquivo_horario')
    return render(request,'horarios/meus.html',{'mappings':mappings})

@login_required
@require_POST
def publicar(request, pk):
    if not gerencial(request.user): raise Http404
    arquivo=get_object_or_404(ArquivoHorario,pk=pk)
    arquivo.publicado=True; arquivo.atualizado_por=request.user; arquivo.save()
    messages.success(request,f'Horário {arquivo.get_turno_display()} publicado para os professores.')
    return redirect('horarios:central')

@login_required
@require_POST
def salvar_mapeamento(request):
    if not gerencial(request.user): raise Http404
    professor=get_object_or_404(Usuario,pk=request.POST.get('professor'))
    arquivo=get_object_or_404(ArquivoHorario,pk=request.POST.get('arquivo'))
    try: pagina=int(request.POST.get('pagina'))
    except (TypeError,ValueError): pagina=0
    if pagina < 1: messages.error(request,'Informe uma página válida do PDF (começando em 1).')
    else:
        PaginaProfessor.objects.update_or_create(professor=professor,arquivo_horario=arquivo,defaults={'pagina_pdf':pagina,'ativo':True})
        messages.success(request,'Vínculo de página salvo. Após publicação, ficará disponível na aba do professor.')
    return redirect('horarios:central')

@login_required
def visualizar_pdf(request, mapping_id):
    mapping=get_object_or_404(PaginaProfessor,pk=mapping_id,ativo=True)
    if not gerencial(request.user) and mapping.professor_id != request.user.id: raise Http404
    if not mapping.arquivo_horario.publicado and not gerencial(request.user): raise Http404
    try: return FileResponse(mapping.arquivo_horario.arquivo.open('rb'),content_type='application/pdf')
    except Exception: raise Http404
