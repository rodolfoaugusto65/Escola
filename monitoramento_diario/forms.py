from django import forms
from django.contrib.auth.hashers import make_password
from django.contrib.auth import get_user_model
User=get_user_model()
from .models import PreCadastroProfessor, ImportacaoMonitoramento, ProfessorMonitorado

class PreCadastroForm(forms.Form):
    matricula = forms.CharField(label='Matrícula funcional (se possuir)', max_length=30, required=False)
    cpf = forms.CharField(label='CPF', max_length=14)
    first_name = forms.CharField(label='Nome', max_length=150)
    last_name = forms.CharField(label='Sobrenome', max_length=150)
    email = forms.EmailField(label='E-mail')
    telefone = forms.CharField(label='Telefone', max_length=15, required=False)
    foto = forms.ImageField(label='Foto do professor', required=False)
    senha = forms.CharField(label='Criar senha', widget=forms.PasswordInput, min_length=8)
    confirmar_senha = forms.CharField(label='Confirmar senha', widget=forms.PasswordInput)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.FileInput):
                field.widget.attrs.update({'class':'form-control'})
            else:
                field.widget.attrs.update({'class':'form-control'})
        self.fields['foto'].widget.attrs.update({'accept':'image/*'})
    def clean_cpf(self):
        cpf = ''.join(c for c in self.cleaned_data['cpf'] if c.isdigit())
        if len(cpf) != 11 or cpf == cpf[0] * 11:
            raise forms.ValidationError('Informe um CPF com 11 dígitos válido no formato.')
        for pos in (9, 10):
            soma=sum(int(cpf[i])*(pos+1-i) for i in range(pos))
            digito=(soma*10)%11
            if digito==10: digito=0
            if digito!=int(cpf[pos]):
                raise forms.ValidationError('CPF inválido. Confira os dígitos.')
        return cpf
    def clean_matricula(self):
        return ''.join(c for c in self.cleaned_data['matricula'] if c.isalnum())
    def clean(self):
        data = super().clean()
        if data.get('senha') != data.get('confirmar_senha'):
            self.add_error('confirmar_senha','As senhas não coincidem.')
        if data.get('email') and User.objects.filter(email__iexact=data['email']).exists():
            self.add_error('email','Este e-mail já está cadastrado no GerEdu.')
        if data.get('email') and PreCadastroProfessor.objects.filter(email__iexact=data['email'],status__in=['PENDENTE','EM_ANALISE']).exists():
            self.add_error('email','Já existe um pré-cadastro em análise com este e-mail.')
        if data.get('matricula') and PreCadastroProfessor.objects.filter(matricula=data['matricula'],status__in=['PENDENTE','EM_ANALISE']).exists():
            self.add_error('matricula','Já existe um pré-cadastro aguardando análise para esta matrícula.')
        professor=ProfessorMonitorado.objects.filter(matricula=data.get('matricula'),importacao_atual__atual=True).first() if data.get('matricula') else None
        if data.get('matricula') and not professor:
            self.add_error('matricula','Matrícula não encontrada na planilha de monitoramento atual. Verifique com a coordenação ou deixe em branco para conferência posterior.')
        elif professor and professor.usuario_id:
            self.add_error('matricula','Esta matrícula já possui uma conta vinculada. Procure a coordenação para recuperar ou verificar o acesso.')
        return data
    def save(self):
        d=self.cleaned_data
        professor=ProfessorMonitorado.objects.filter(matricula=d['matricula'],importacao_atual__atual=True).first() if d.get('matricula') else None
        return PreCadastroProfessor.objects.create(matricula=d.get('matricula') or '',cpf=d['cpf'],first_name=d['first_name'],last_name=d['last_name'],email=d['email'],telefone=d['telefone'],foto=d.get('foto'),senha_hash=make_password(d['senha']),professor=professor)

class ImportarMonitoramentoForm(forms.Form):
    arquivo = forms.FileField(label='Arquivo Excel (.xlsx)')
    observacao = forms.CharField(label='Observação', required=False, widget=forms.Textarea(attrs={'rows':2}))
    def clean_arquivo(self):
        f=self.cleaned_data['arquivo']
        if not f.name.lower().endswith('.xlsx'):
            raise forms.ValidationError('Envie uma planilha Excel .xlsx.')
        if f.size > 10*1024*1024:
            raise forms.ValidationError('O arquivo deve ter no máximo 10 MB.')
        return f
