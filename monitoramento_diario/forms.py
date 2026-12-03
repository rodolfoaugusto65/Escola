from django import forms
from django.contrib.auth.hashers import make_password
from django.contrib.auth import get_user_model
User=get_user_model()
from .models import PreCadastroProfessor, ImportacaoMonitoramento, ProfessorMonitorado, DisciplinaCatalogo
from turmas.models import Turma

class PreCadastroForm(forms.Form):
    matricula = forms.CharField(label='Matrícula funcional (se possuir)', max_length=30, required=False)
    cpf = forms.CharField(label='CPF', max_length=14)
    first_name = forms.CharField(label='Nome', max_length=150)
    last_name = forms.CharField(label='Sobrenome', max_length=150)
    email = forms.EmailField(label='E-mail')
    telefone = forms.CharField(label='Telefone', max_length=15, required=False)
    disciplinas_solicitadas = forms.ModelMultipleChoiceField(
        label='Disciplinas que leciona',
        required=False,
        queryset=DisciplinaCatalogo.objects.filter(ativa=True).order_by('nome'),
        widget=forms.CheckboxSelectMultiple,
        help_text='Selecione somente disciplinas previamente cadastradas no GerEdu.'
    )
    turmas_solicitadas = forms.MultipleChoiceField(label='Turmas em que leciona', required=False, widget=forms.SelectMultiple(attrs={'size': 7}), help_text='Selecione as turmas já cadastradas no GerEdu. Use Ctrl (ou Command) para selecionar mais de uma.')
    foto = forms.ImageField(label='Foto do professor', required=False)
    senha = forms.CharField(label='Criar senha', widget=forms.PasswordInput, min_length=8)
    confirmar_senha = forms.CharField(label='Confirmar senha', widget=forms.PasswordInput)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['disciplinas_solicitadas'].label_from_instance = lambda obj: f"{obj.nome} ({' / '.join(obj.etapas or ['Etapa não definida'])})"
        for field in self.fields.values():
            if isinstance(field.widget, forms.FileInput):
                field.widget.attrs.update({'class':'form-control'})
            else:
                field.widget.attrs.update({'class':'form-control'})
        self.fields['foto'].widget.attrs.update({'accept':'image/*'})
        self.fields['turmas_solicitadas'].choices = [(str(t.pk), str(t)) for t in Turma.objects.order_by('-ano_letivo', 'etapa', 'ano_escolar', 'nome')]
        self.fields['turmas_solicitadas'].widget.attrs.update({'class': 'form-select', 'size': 8})
        self.fields['disciplinas_solicitadas'].widget.attrs.update({'class': 'form-check-input'})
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
        # Matrículas funcionais fora da planilha atual também são aceitas.
        # Se existir vínculo com conta, evitamos duplicar o acesso.
        professor=ProfessorMonitorado.objects.filter(matricula=data.get('matricula')).first() if data.get('matricula') else None
        if professor and professor.usuario_id:
            self.add_error('matricula','Esta matrícula já possui uma conta vinculada. Procure a coordenação para recuperar ou verificar o acesso.')
        return data
    def save(self):
        d=self.cleaned_data
        professor=ProfessorMonitorado.objects.filter(matricula=d['matricula']).first() if d.get('matricula') else None
        return PreCadastroProfessor.objects.create(matricula=d.get('matricula') or '',cpf=d['cpf'],first_name=d['first_name'],last_name=d['last_name'],email=d['email'],telefone=d['telefone'],disciplinas_solicitadas=', '.join(x.nome for x in d.get('disciplinas_solicitadas',[])),turmas_solicitadas=[int(v) for v in d.get('turmas_solicitadas',[])],foto=d.get('foto'),senha_hash=make_password(d['senha']),professor=professor)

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
