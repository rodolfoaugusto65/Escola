from django.shortcuts import redirect

class RestricaoProfessorMonitoramento:
    """Limita contas do perfil monitoramento ao portal dedicado, logout e troca de senha."""
    ALLOWED_PREFIXES=(
        '/monitoramento-diario/',
        '/usuarios/logout/',
        '/usuarios/password_change/',
        '/usuarios/password_change/done/',
    )
    def __init__(self,get_response):
        self.get_response=get_response
    def __call__(self,request):
        user=getattr(request,'user',None)
        if user and user.is_authenticated and getattr(user,'perfil','')=='MONITORAMENTO':
            if not request.path.startswith(self.ALLOWED_PREFIXES):
                return redirect('monitoramento_diario:meu_painel')
        return self.get_response(request)
