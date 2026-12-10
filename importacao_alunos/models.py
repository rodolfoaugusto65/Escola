from django.conf import settings
from django.db import models


def caminho_importacao(instance, filename):
    return f"importacao_alunos/{instance.criado_em:%Y/%m}/{instance.pk or 'novo'}/{filename}"


class LoteImportacaoAlunos(models.Model):
    STATUS = [
        ("ANALISADO", "Analisado"),
        ("IMPORTADO", "Importado"),
        ("ERRO", "Erro"),
    ]
    pdf_fichas = models.FileField(upload_to="importacao_alunos/fichas/%Y/%m/")
    pdf_responsaveis = models.FileField(upload_to="importacao_alunos/responsaveis/%Y/%m/")
    status = models.CharField(max_length=15, choices=STATUS, default="ANALISADO")
    dados = models.JSONField(default=list, blank=True)
    resumo = models.JSONField(default=dict, blank=True)
    log = models.TextField(blank=True)
    total_extraidos = models.PositiveIntegerField(default=0)
    total_novos = models.PositiveIntegerField(default=0)
    total_atualizados = models.PositiveIntegerField(default=0)
    total_ignorados = models.PositiveIntegerField(default=0)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    criado_em = models.DateTimeField(auto_now_add=True)
    processado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"Importação {self.pk} - {self.get_status_display()}"
