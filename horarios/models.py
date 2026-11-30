from django.conf import settings
from django.db import models

class ArquivoHorario(models.Model):
    TURNO = [('VESPERTINO','Vespertino'),('NOTURNO','Noturno')]
    turno = models.CharField(max_length=20, choices=TURNO, unique=True)
    arquivo = models.FileField(upload_to='horarios/arquivos/')
    versao = models.PositiveIntegerField(default=1)
    publicado = models.BooleanField(default=False)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='horarios_atualizados')
    observacao = models.TextField(blank=True)
    class Meta: ordering = ['turno']
    def __str__(self): return f'{self.get_turno_display()} — v{self.versao}'

class PaginaProfessor(models.Model):
    professor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='paginas_horario')
    arquivo_horario = models.ForeignKey(ArquivoHorario, on_delete=models.CASCADE, related_name='paginas_professores')
    pagina_pdf = models.PositiveIntegerField(help_text='Número da página no PDF, começando em 1')
    ativo = models.BooleanField(default=True)
    class Meta:
        unique_together = [('professor','arquivo_horario')]
        ordering = ['professor__first_name','professor__last_name']
    def __str__(self): return f'{self.professor} — {self.arquivo_horario} — pág. {self.pagina_pdf}'
