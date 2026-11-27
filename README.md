# GerEdu — Gestão Escolar

Sistema Django para gestão escolar.

## Atualização R36

Esta versão adiciona o módulo **Monitoramento do Diário Eletrônico**, integrado ao GerEdu, com:

- Dashboard da coordenação e filtros;
- Importação XLSX e histórico de lotes;
- Pré-cadastro público de professores;
- Aprovação e ativação de acesso pela coordenação;
- Perfil restrito `MONITORAMENTO`;
- Portal individual e alertas de inconsistência;
- Histórico de acompanhamento e acesso;
- Melhorias de compatibilidade e fallback das animações do duende.

Antes do deploy, faça backup do banco. Consulte `LEIA-ME_R36.txt` e `monitoramento_diario/README.md`.

## Atualização R37 — Monitoramento ampliado

A R37 acrescenta notas/orientações da coordenação, envio opcional de e-mail, confirmação de ativação por e-mail, índice de consistência (não percentual oficial), conferência/fechamento anual por 4 bimestres, chat interno com presença e revisão da animação do duende. Aplicar `python manage.py migrate`. Consulte `LEIA-ME_R37.txt` e `busca_ativa/atualizacoes/NOTAS_VERSAO_2026-11-26-r37.txt`.


R38: chat flutuante estilo Messenger, melhorias responsivas para professores, fechamento anual em cartões, cadastro com matrícula funcional opcional e alerta/correção posterior, e fallback animado do Duende. Execute `python manage.py migrate` após aplicar a atualização.

R39: Chat próximo à barra superior e janela arrastável/minimizável/maximizável; monitoramento em abas com Dashboard inicial, Professores e Registros/Filtros.

R40: chat acessível pelo ícone de conversas junto ao menu de usuário, contador de não lidas, emoticons e janela arrastável; painéis de professores em grade responsiva; Duende com animação CSS compatível, sem WebGL na apresentação principal. Execute `python manage.py migrate`.


## R41 — 26/11/2026
Cadastro de professores modernizado com foto opcional, monitoramento individual refinado e remoção do Chat na sidebar, mantendo o atalho na barra superior. Consulte NOTAS_VERSAO_2026-11-26-r41.txt.


GerEdu R49 (26/11/2026): chat corrigido para isolamento entre conversas e atualização incremental; professores com matrícula validada permanecem visíveis sem registros na importação atual; painel otimizado para reduzir consultas repetidas.


GerEdu R52 (26/11/2026): corrigido o argumento `evento` no disparo coletivo de e-mails aos professores validados.


GerEdu R54: para Railway Hobby, use Resend API HTTPS na configuração de e-mail; SMTP está bloqueado no plano. Consulte LEIA-ME_R54.txt.


GerEdu R56: matrícula funcional fora da planilha é aceita no pré-cadastro e professores com zero registros recebem mensagem positiva de ausência de alertas. Consulte LEIA-ME_R56.txt.

GerEdu R55: corrigido o cliente Resend API HTTPS com User-Agent explícito e diagnóstico de HTTP 403/1010. Consulte LEIA-ME_R55.txt. Teste real de envio no ambiente Railway ainda é necessário.


### R57 — Alertas complementares de diário
Importação CSV de coordenadores gera alertas e avisos no painel dos professores. Veja `LEIA-ME_R57.txt`.

### R58 — Correção da migração R57 (27/11/2026)
Correção do `model_name` da constraint na migration 0029, evitando `KeyError` ao aplicar migrações. Consulte `NOTAS_VERSAO_2026-11-27-r58.txt`.
