import re
from decimal import Decimal, InvalidOperation
from pypdf import PdfReader


def _decimal(value):
    if value in (None, '', '-'):
        return None
    try:
        return Decimal(str(value).replace(',', '.'))
    except (InvalidOperation, ValueError):
        return None


def extrair_ficha(texto):
    linhas = [re.sub(r'\s+', ' ', x).strip() for x in texto.splitlines() if x.strip()]
    inteiro = lambda pattern: (re.search(pattern, texto, re.I).group(1) if re.search(pattern, texto, re.I) else '')
    nome = inteiro(r'NOME DO ALUNO:\s*(.+)')
    codigos = re.findall(r'CÓDIGO:\s*(\d+)', texto, re.I)
    matricula = codigos[-1] if len(codigos) >= 2 else (codigos[0] if codigos else '')
    turma = inteiro(r'TURMA:\s*([A-Z0-9-]+)')
    ano_escolar = inteiro(r'(\d+)[º°]\s*ANO')
    ano = inteiro(r'ANO LETIVO:\s*(\d{4})')
    resultado = inteiro(r'Resultado:\s*([A-ZÀ-Ú ._-]+)')
    ch_prev = _decimal(inteiro(r'Carga Horária:\s*([\d.,]+)'))
    ch_curs = _decimal(inteiro(r'Carga Horária Cursada:\s*([\d.,]+)'))
    # Cada linha de componente tem 10 posições bimestrais/recomposição
    # seguidas por MA, PF, MF, TF, CHP, CHC e resultado.
    disciplinas = []
    marcador_resultado = re.compile(r'(?:CUR\.|T\.ESC\.|REC\.|TRANSF\w*|APROV\w*|REPROV\w*)$', re.I)
    token_re = re.compile(r'-|\d{1,4}[.,]\d{2}|\d{1,4}')
    for linha in linhas:
        if not marcador_resultado.search(linha.replace(' ', '')):
            continue
        primeiro = token_re.search(linha)
        if not primeiro:
            continue
        prefixo = linha[:primeiro.start()].strip(' -:')
        prefixo = re.sub(r'^(LINGUAGENS|CIENCIAS HUMANAS|CIÊNCIAS HUMANAS|CIÊNCIAS DA NATUREZA)\s*', '', prefixo, flags=re.I).strip()
        if prefixo.upper() == 'MATEMÁTICA MATEMÁTICA':
            prefixo = 'MATEMÁTICA'
        elif prefixo.upper() == 'CIÊNCIAS DANATUREZA CIÊNCIAS DANATUREZA':
            prefixo = 'CIÊNCIAS DANATUREZA'
        tokens = token_re.findall(linha[primeiro.start():])
        if not prefixo or len(tokens) < 16:
            continue
        # A ficha possui: 1º N/F, 2º N/F, 1ª REC, 3º N/F, 4º N/F, 2ª REC.
        pos = tokens[:10]
        finais = tokens[-6:]
        ma, pf, mf, tf, chp, chc = finais
        bimestres = {
            '1': {'nota': pos[0], 'faltas': pos[1]},
            '2': {'nota': pos[2], 'faltas': pos[3]},
            'recomposicao_1': {'nota': pos[4]},
            '3': {'nota': pos[5], 'faltas': pos[6]},
            '4': {'nota': pos[7], 'faltas': pos[8]},
            'recomposicao_2': {'nota': pos[9]},
        }
        def valor_nota(valor):
            return str(_decimal(valor)) if _decimal(valor) is not None else None
        disciplinas.append({
            'nome': prefixo,
            'media_anual': valor_nota(ma),
            'faltas': int(tf) if tf.isdigit() else None,
            'carga_prevista': str(_decimal(chp)) if _decimal(chp) is not None else None,
            'carga_cursada': str(_decimal(chc)) if _decimal(chc) is not None else None,
            'dados_bimestres': {
                chave: {campo: (int(valor) if campo == 'faltas' and valor.isdigit() else valor_nota(valor) if campo == 'nota' else valor)
                        for campo,valor in valores.items()}
                for chave,valores in bimestres.items()
            },
            'linha_original': linha,
        })
    media_vals = [_decimal(x['media_anual']) for x in disciplinas if x['media_anual']]
    media = sum(media_vals) / len(media_vals) if media_vals else None
    faltas = sum(x['faltas'] for x in disciplinas) if disciplinas else None
    soma_prev = sum((_decimal(x['carga_prevista']) or Decimal('0')) for x in disciplinas)
    soma_curs = sum((_decimal(x['carga_cursada']) or Decimal('0')) for x in disciplinas)
    if ch_prev and ch_prev > 0 and ch_curs is not None:
        frequencia = (ch_curs / ch_prev * Decimal('100')).quantize(Decimal('0.01'))
    elif soma_prev > 0 and soma_curs >= 0:
        frequencia = (soma_curs / soma_prev * Decimal('100')).quantize(Decimal('0.01'))
    else:
        frequencia = None
    divergencias = []
    if not nome: divergencias.append('Nome do estudante não identificado.')
    if not matricula: divergencias.append('Matrícula/código não identificado.')
    if not disciplinas: divergencias.append('Não foi possível interpretar as linhas das disciplinas; conferir a ficha manualmente.')
    if media is None: divergencias.append('Média anual não calculada automaticamente.')
    if frequencia is None: divergencias.append('Frequência não calculada automaticamente.')
    if not resultado: divergencias.append('Resultado de origem não identificado.')
    return {
        'nome': nome.strip(), 'matricula': matricula.strip(), 'turma': turma.strip(), 'ano_escolar': ano_escolar.strip(), 'ano': ano.strip(),
        'resultado': resultado.strip(), 'media': media.quantize(Decimal('0.01')) if media is not None else None,
        'faltas': faltas, 'ch_prev': ch_prev, 'ch_curs': ch_curs, 'frequencia': frequencia,
        'disciplinas': disciplinas, 'divergencias': divergencias,
    }


def ler_pdf(arquivo):
    reader = PdfReader(arquivo)
    registros = []
    for pagina, page in enumerate(reader.pages, start=1):
        texto = page.extract_text() or ''
        if 'NOME DO ALUNO:' not in texto.upper():
            continue
        dados = extrair_ficha(texto)
        dados['pagina'] = pagina
        dados['texto'] = texto
        registros.append(dados)
    return registros
