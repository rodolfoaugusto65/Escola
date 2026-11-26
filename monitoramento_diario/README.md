# Monitoramento do Diário Eletrônico — R37

O módulo agrega:
- painel de coordenação, filtros, score de consistência e notas/orientações;
- pré-cadastro/aprovação e tentativa de e-mail de ativação;
- portal do professor com pontos de atenção por turma/componente;
- checklist de conferência anual por 4 bimestres;
- chat direto com presença Disponível/Ausente/Offline.

Aplicar migrations com `python manage.py migrate`. Os e-mails usam as configurações SMTP já existentes. O score é um índice operacional baseado em inconsistências presentes na planilha, não um percentual oficial de lançamento. A conferência bimestral é manual.
