from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils import timezone
from openpyxl import load_workbook
from .models import ImportacaoMonitoramento, ProfessorMonitorado, RegistroAtribuicaoMonitoramento

COLUNAS = {
    'Ano': 'ano', 'DRE': 'dre', 'Municipio': 'municipio', 'CodLotacao': 'codigo_lotacao',
    'Lotacao': 'lotacao', 'EtapaEducacenso': 'etapa_educacenso', 'CodMatriz': 'codigo_matriz',
    'Matriz': 'matriz', 'TipoCurso': 'tipo_curso', 'Turma': 'turma', 'Turno': 'turno',
    'CompCurricular': 'componente', 'InicioAtribuicao': 'inicio_atribuicao',
    'FinalAtribuicao': 'final_atribuicao', 'AtribuicaoVigente': 'atribuicao_vigente',
    'TeveLancamento': 'teve_lancamento', 'DtaUltAula': 'data_ultima_aula',
    'DtaUltLanc': 'data_ultimo_lancamento', 'QtdeAulas': 'quantidade_aulas',
    'CHPrevAnual': 'carga_horaria_prevista'
}

def _text(v):
    return '' if v is None else str(v).strip()

def _number(v):
    if v in (None, ''): return Decimal('0')
    try: return Decimal(str(v).replace(',', '.'))
    except (InvalidOperation, ValueError): return Decimal('0')

def _date(v):
    if v in (None, ''): return None
    if isinstance(v, datetime): return v.date()
    if isinstance(v, date): return v
    try: return datetime.fromisoformat(str(v)).date()
    except (ValueError, TypeError): return None

def _datetime(v):
    if v in (None, ''): return None
    if isinstance(v, datetime): return v
    try: return datetime.fromisoformat(str(v))
    except (ValueError, TypeError): return None

def _bool(v):
    return _text(v).upper() in {'SIM', 'S', 'TRUE', '1', 'YES'}

@transaction.atomic
def importar_planilha(caminho, nome_arquivo=None, usuario=None, observacao=''):
    wb = load_workbook(caminho, data_only=True, read_only=True)
    ws = wb.active
    headers = [_text(c) for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
    if 'MatriculaServidor' not in headers or 'ProfAtrib' not in headers:
        raise ValueError('A planilha não possui as colunas obrigatórias MatriculaServidor e ProfAtrib.')
    indices = {h:i for i,h in enumerate(headers)}
    rows = []
    professores = {}
    for line_no, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not values or not any(v is not None for v in values): continue
        matricula_val = values[indices['MatriculaServidor']]
        if matricula_val is None: continue
        matricula = str(int(matricula_val)) if isinstance(matricula_val, (int,float)) and float(matricula_val).is_integer() else _text(matricula_val)
        nome = _text(values[indices['ProfAtrib']])
        if not matricula or not nome: continue
        professores[matricula] = nome
        data = {}
        for source, target in COLUNAS.items():
            value = values[indices[source]] if source in indices else None
            if target in ('inicio_atribuicao','final_atribuicao','data_ultima_aula'):
                data[target] = _date(value)
            elif target == 'data_ultimo_lancamento':
                dt=_datetime(value)
                data[target]=timezone.make_aware(dt) if dt and timezone.is_naive(dt) else dt
            elif target in ('atribuicao_vigente','teve_lancamento'):
                data[target] = _bool(value)
            elif target in ('quantidade_aulas','carga_horaria_prevista'):
                data[target] = _number(value)
            elif target == 'ano':
                data[target] = int(_number(value) or 2026)
            else:
                data[target] = _text(value)
        data.update(matricula=matricula, nome=nome, linha_origem=line_no)
        rows.append(data)
    if not rows: raise ValueError('Nenhum registro válido encontrado na planilha.')
    ImportacaoMonitoramento.objects.filter(atual=True).update(atual=False)
    batch = ImportacaoMonitoramento.objects.create(arquivo_nome=nome_arquivo or str(caminho), importado_por=usuario, ano=rows[0]['ano'], total_registros=len(rows), total_professores=len(professores), atual=True, observacao=observacao)
    professor_objects = {}
    for matricula, nome in professores.items():
        professor, _ = ProfessorMonitorado.objects.update_or_create(matricula=matricula, defaults={'nome':nome,'importacao_atual':batch})
        professor_objects[matricula] = professor
    for data in rows:
        professor = professor_objects[data.pop('matricula')]
        data.pop('nome')
        data['importacao'] = batch
        data['professor'] = professor
        RegistroAtribuicaoMonitoramento.objects.create(**data)
    wb.close()
    return batch
