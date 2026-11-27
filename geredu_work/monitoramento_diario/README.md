# Monitoramento do Diário Eletrônico — R37

O módulo agrega:
- painel de coordenação, filtros, score de consistência e notas/orientações;
- pré-cadastro/aprovação e tentativa de e-mail de ativação;
- portal do professor com pontos de atenção por turma/componente;
- checklist de conferência anual por 4 bimestres;
- chat direto com presença Disponível/Ausente/Offline.

Aplicar migrations com `python manage.py migrate`. Os e-mails usam as configurações SMTP já existentes. O score é um índice operacional baseado em inconsistências presentes na planilha, não um percentual oficial de lançamento. A conferência bimestral é manual.

## R51 — matrícula fora da importação e e-mail

A aprovação aceita matrícula não presente na importação atual, criando professor sem atribuições importadas. A configuração SMTP pode ser gerenciada na interface; a senha é criptografada usando chave derivada de `SECRET_KEY`. A tela de pré-cadastros permite disparar comunicado coletivo aos professores aprovados, com auditoria individual de tentativas.
