import re
from datetime import datetime
from decimal import Decimal
import pdfplumber
from unidecode import unidecode


RESP_COLS = ["Mãe", "Pai", "Responsável", "Telefone 1", "Telefone 2", "Telefone 3"]


def clean(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def clean_code(value):
    value = clean(value)
    return value[:-2] if re.fullmatch(r"\d+\.0", value) else value


def norm_name(value):
    return re.sub(r"\s+", " ", unidecode(clean(value).upper())).strip()


def find(pattern, text, default=""):
    m = re.search(pattern, text or "", re.I | re.S)
    return clean(m.group(1)) if m else default


def parse_date(value):
    value = clean(value)
    if not value:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def extract_students(pdf_file):
    rows = []
    page_count = 0
    with pdfplumber.open(pdf_file) as pdf:
        page_count = len(pdf.pages)
        for page_number, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            if not text:
                continue
            grade = find(r"(\d+)[º°]\s*ANO", text)
            grade = f"{grade}º" if grade else ""
            shift = find(r"TURNO:\s*(\w+)", text).upper()
            class_name = find(r"TURMA:\s*([A-Z0-9-]+)", text).upper()
            school_year = find(r"ANO LETIVO:\s*(\d{4})", text)
            for block in text.split("NOME DO ALUNO:")[1:]:
                name = clean(block.splitlines()[0] if block.splitlines() else "")
                code = find(r"CÓDIGO:\s*(\d+)", block)
                birth = find(r"DATA DE NASCIMENTO:\s*([\d/]+)", block)
                enrollment = find(r"DATA DE MATRÍCULA:\s*([\d/]+)", block)
                result = find(r"Resultado:\s*([^\r\n]*)", block, "CURSANDO").upper()
                observation = find(r"Observação:(.*?)(?:Dias Letivos|Resultado:|$)", block)
                event_date = find(r"(\d{2}/\d{2}/\d{4})", observation)
                rows.append({
                    "codigo": clean_code(code), "nome": name,
                    "nome_normalizado": norm_name(name),
                    "ano_escolar": grade, "turno_origem": shift,
                    "turma_nome": class_name, "ano_letivo": school_year,
                    "data_nascimento": parse_date(birth),
                    "data_matricula": parse_date(enrollment),
                    "situacao": result or "CURSANDO",
                    "transferido": "TRANSFERIDO DA ESCOLA" in result,
                    "reclassificado": "RECLASSIFICADO" in result,
                    "data_transferencia": parse_date(event_date),
                    "observacao": observation,
                    "pagina": page_number,
                })
    return rows, page_count


def extract_guardians(pdf_file):
    text = ""
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text += (page.extract_text() or "") + "\n"
    rows = []
    for block in text.split("Cód. Aluno:")[1:]:
        code = find(r"^\s*(\d+)", block)
        name = find(r"Nome Aluno:\s*(.*?)\s*Mãe:", block)
        mother = find(r"Mãe:\s*(.*?)\s*Pai:", block)
        father = find(r"Pai:\s*(.*?)\s*Assinatura", block)
        guardian = find(r"Responsável:\s*(.*?)\s*Telefones", block)
        phones = re.findall(r"\(\d{2}\)\s*[\d\s-]+", block)
        rows.append({
            "codigo": clean_code(code),
            "nome_normalizado": norm_name(name),
            "mae": mother, "pai": father, "responsavel": guardian,
            "telefone1": clean(phones[0]) if len(phones) > 0 else "",
            "telefone2": clean(phones[1]) if len(phones) > 1 else "",
            "telefone3": clean(phones[2]) if len(phones) > 2 else "",
        })
    return rows


def enrich_guardians(students, guardians):
    by_code = {}
    for g in guardians:
        if g["codigo"] and g["codigo"] not in by_code:
            by_code[g["codigo"]] = g
    name_counts = {}
    for g in guardians:
        if g["nome_normalizado"]:
            name_counts[g["nome_normalizado"]] = name_counts.get(g["nome_normalizado"], 0) + 1
    by_unique_name = {
        g["nome_normalizado"]: g for g in guardians
        if g["nome_normalizado"] and name_counts.get(g["nome_normalizado"]) == 1
    }
    for s in students:
        g = by_code.get(s["codigo"])
        if not g and s["nome_normalizado"] in by_unique_name:
            g = by_unique_name[s["nome_normalizado"]]
            s["vinculo_responsavel"] = "NOME_UNICO"
        else:
            s["vinculo_responsavel"] = "CODIGO" if g else "NAO_ENCONTRADO"
        g = g or {}
        s.update({
            "nome_mae": g.get("mae") or "CAMPO VAZIO SIGEDUCA",
            "nome_pai": g.get("pai") or "",
            "responsavel": g.get("responsavel") or "",
            "telefone1": g.get("telefone1") or "",
            "telefone2": g.get("telefone2") or "",
            "telefone3": g.get("telefone3") or "",
        })
    return students


def deduplicate_students(rows):
    # Mantém uma única linha por chave composta, como no script original.
    seen = set()
    output = []
    duplicates = 0
    for row in rows:
        key = tuple(str(row.get(k) or "").strip().upper() for k in
                    ("codigo", "ano_letivo", "ano_escolar", "turno_origem", "turma_nome"))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        output.append(row)
    # Em caso de transferência entre turmas no mesmo ano, prefere registro ativo
    # e transporta a data do evento para a data de matrícula.
    by_code = {}
    without_code = []
    for row in output:
        if row["codigo"]:
            by_code.setdefault(row["codigo"], []).append(row)
        else:
            without_code.append(row)
    current_rows = []
    for group in by_code.values():
        origins = [x for x in group if x["situacao"] == "TRANSFERIDO DA TURMA" and x["data_transferencia"]]
        destinations = [x for x in group if x["situacao"] != "TRANSFERIDO DA TURMA"]
        if origins and destinations:
            # Keep the destination record and carry forward the transfer date.
            destination = sorted(destinations, key=lambda x: int(x["ano_letivo"] or 0))[-1]
            destination["data_matricula"] = origins[-1]["data_transferencia"]
        candidates = destinations or group
        chosen = sorted(candidates, key=lambda x: int(x["ano_letivo"] or 0))[-1]
        current_rows.append(chosen)
        duplicates += max(0, len(group) - 1)
    current_rows.extend(without_code)
    return current_rows, duplicates


def prepare_import(fichas_pdf, guardians_pdf):
    students, pages = extract_students(fichas_pdf)
    guardians = extract_guardians(guardians_pdf)
    students = enrich_guardians(students, guardians)
    students, duplicate_count = deduplicate_students(students)
    return students, {
        "paginas_fichas": pages,
        "fichas_extraidas": len(students),
        "responsaveis_extraidos": len(guardians),
        "duplicados_ignorados": duplicate_count,
        "sem_codigo": sum(not x["codigo"] for x in students),
        "sem_nascimento": sum(not x["data_nascimento"] for x in students),
        "sem_matricula": sum(not x["data_matricula"] for x in students),
        "sem_mae": sum(not x["nome_mae"] or x["nome_mae"] == "CAMPO VAZIO SIGEDUCA" for x in students),
        "sem_responsavel": sum(x["vinculo_responsavel"] == "NAO_ENCONTRADO" for x in students),
    }
