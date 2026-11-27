

## r26 — 17/11/2026
- Criado o módulo Mapeamento da Aprendizagem, com seleção de ano e turma e identificação automática dos estudantes pelo cadastro do GerEdu.
- Formulário por estudante para PAEDE, situação, professor, diagnóstico, níveis bimestrais de Língua Portuguesa e Matemática e observações.
- Seleção individual ou em lote e persistência por estudante/ano letivo.
- Exportação XLSX baseada no modelo oficial fornecido, preenchendo a aba Mapeamento e mantendo as demais abas.
- A integração direta com Google Drive fica para a próxima etapa; nesta versão o GerEdu gera o arquivo para revisão e envio.
- Nota TXT: `mapeamento_aprendizagem/atualizacoes/NOTAS_VERSAO_2026-11-17-r26.txt`.

## R59 — 27/11/2026 — Monitoramento detalhado da segunda planilha
- Histórico persistente de importações CSV e de cada linha analisada.
- Identificação de professores vinculados, não cadastrados e ambíguos; vínculo ambíguo é bloqueado.
- Status individual da notificação interna e alerta explícito de que a rotina CSV não envia e-mail.
- Painel com filtros por professor, turno, turma, vínculo, notificação e gravidade; exportação CSV.
- Integração aditiva do módulo Monitoramento Diário no menu e perfil MONITORAMENTO.
