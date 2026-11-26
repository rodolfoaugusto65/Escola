from pathlib import Path
from django.core.management.base import BaseCommand
from django.conf import settings
from monitoramento_diario.models import ImportacaoMonitoramento
from monitoramento_diario.importacao import importar_planilha

class Command(BaseCommand):
    help='Importa a planilha inicial de monitoramento incluída no módulo, caso ainda não exista importação.'
    def handle(self,*args,**options):
        if ImportacaoMonitoramento.objects.exists():
            self.stdout.write(self.style.WARNING('Já existe uma importação. A carga inicial não foi repetida.'))
            return
        arquivo=Path(__file__).resolve().parents[3]/'data'/'monitoramento_inicial.xlsx'
        if not arquivo.exists():
            self.stderr.write(self.style.ERROR(f'Arquivo inicial não encontrado: {arquivo}'))
            return
        batch=importar_planilha(str(arquivo),arquivo.name,None,'Carga inicial fornecida com a atualização GerEdu.')
        self.stdout.write(self.style.SUCCESS(f'Carga inicial: {batch.total_registros} registros, {batch.total_professores} professores.'))
