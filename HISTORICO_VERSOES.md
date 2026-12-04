## R60.1 — 30/11/2026 — Correções finais da consolidação
- E-mail do usuário opcional: string vazia/espaços normalizados para NULL, preservando unicidade de e-mails reais.
- Manager de usuários permite sobrenome omitido.
- Migration `usuarios/0008_email_opcional_unico.py` normaliza e altera o campo email.
- Migration `busca_ativa/0023_publicar_atualizacao_r60_1.py` publica a nota R60.1 com confirmação de leitura no sistema.
- Testes de importação recarregam o estado do banco; testes de staticfiles não exigem manifest; SMTP/Resend mocks corrigidos.
- Mantidas as correções R60 de importação CSV, lotes de 50, logging e segurança das views.
- Compilação Python aprovada; Django check, migrations e testes não executados neste ambiente por ausência de Django e indisponibilidade de rede.
- Nota TXT: `NOTAS_VERSAO_R60.1.txt`.

## R60 — 30/11/2026
- Consolidação de merge R59.3/R59.4 e correção de conflito da importação CSV em lotes.
- Logging em falhas de upload/processamento.
- Migrations `usuarios` 0006 merge e 0007 alinhamento de estado.
- Preservação dos índices de chat no modelo.
- Pacote sem `.git` e sem arquivo de credenciais R2.
- Validação Django/tests pendente localmente.

## R55 — 26/11/2026 — Correção Resend API HTTP 403/1010
- Requisição Resend inclui User-Agent identificável do GerEdu e Accept application/json.
- Timeout HTTPS ajustado para 25 segundos.
- Diagnóstico específico para HTTP 403 / código 1010, mantendo corpo de resposta no histórico.
- Não há repetição automática de envio, para evitar mensagens duplicadas em resultados de rede ambíguos.
- Testes adicionados para cabeçalhos e diagnóstico de erro.
- Migration `0028_publicar_atualizacao_r55` publica o aviso de atualização.
- Nota TXT: `busca_ativa/atualizacoes/NOTAS_VERSAO_2026-11-26-r55.txt`.
- Teste real no Railway permanece necessário.

# Histórico de versões do GerEdu

## R48 — 26/11/2026 — Monitoramento sem alertas e chat corrigido
- Painel individual exibe mensagem de parabéns quando há registros, matrícula informada e nenhuma inconsistência identificada na importação atual.
- Diferencia ausência de alertas de ausência de registros; sem atribuições, informa que não há dados suficientes para avaliação.
- Pré-cadastros aprovados com matrícula ausente ou divergente da matrícula da importação são sinalizados para conferência.
- Chat corrigido para impedir vazamento visual de mensagens entre conversas ao trocar de contato; respostas de requisições atrasadas são ignoradas.
- Estado de carregamento explícito ao selecionar contato e reinício do marcador incremental por conversa.
- Migration `0019_publicar_atualizacao_r48` publica comunicado de atualização.
- Nota TXT: `busca_ativa/atualizacoes/NOTAS_VERSAO_2026-11-26-r48.txt`.
- A mensagem de ausência de alertas também aparece no painel próprio do professor; a identificação da turma inclui série (ex.: 7ºA).
- Corrigida uma tag condicional malformada no template do painel próprio.


## R46 — 26/11/2026 — Hotfix de migrações
- Corrigido conflito de árvore entre `0015_publicar_atualizacao_r44` e `0015_publicar_atualizacao_r45`.
- Criada migração de união `0016_merge_r44_r45`, sem operações de schema/dados.
- Criada `0017_publicar_atualizacao_r46` para comunicar a correção.
- Preservadas as funcionalidades e migrações de R44/R45.

# Histórico de versões do GerEdu


## r27 — 17/11/2026
- Corrigido o registro do app e da rota do Mapeamento da Aprendizagem no projeto principal.
- Link do módulo incluído diretamente na barra lateral para todos os usuários autenticados.
- Nota de atualização publicada pelo mecanismo existente de comunicados com confirmação de leitura.
- Exportação conferida com o modelo original: aba Mapeamento, colunas A:S e campos na ordem exata do cabeçalho.
- Valores de PAEDE, situação, níveis, ano e turno alinhados às listas da planilha; turno Noturno foi acrescentado à validação para compatibilidade com o cadastro do GerEdu.
- Abas auxiliares, formatação e validações originais preservadas.
- Nota TXT: `busca_ativa/atualizacoes/NOTAS_VERSAO_2026-11-17-r27.txt`.
# Histórico de versões

## r13 — Correção do módulo de atualizações
- Corrigida a herança do template de atualização, substituindo a variável `base_template` sem valor por `core/base.html`.
- Movido o acesso **Atualizações do sistema** para o grupo **Administração** da barra lateral.
- Restaurada a publicação via TXT, com criação/atualização do comunicado e confirmação de leitura.
- Cada TXT publicado passa a ser arquivado em `busca_ativa/atualizacoes/` com nome `NOTAS_VERSAO_<versao>.txt`.
- Reunidas nessa pasta as notas históricas existentes no pacote (r3 a r10).
- Incluída listagem e download das notas de versão na tela administrativa.
- Melhorado o layout responsivo da tela e a leitura de nomes longos na barra lateral.
- Sem novas migrations.

## r14 — 13/11/2026
- Reforçado o ciclo de notificação: cada usuário recebe cada comunicado ativo até confirmar a leitura.
- A fila apresenta comunicados pendentes em sequência; após confirmar um, o próximo é exibido.
- Republicar uma versão com título/texto alterado invalida confirmações antigas.
- A migration `0012_comunicado_assistente_r14` publica automaticamente a nota r14 no banco.
- Substituído o assistente sazonal por um Duende GerEdu permanente com corpo ilustrado, gestos animados, janela de diálogo e atalhos contextuais.
- Movimento discreto de esquiva do cursor; respeita `prefers-reduced-motion`.
- Incluída a nota `NOTAS_VERSAO_2026-11-13-r14.txt` na pasta `busca_ativa/atualizacoes`.

## r15 — 13/11/2026
- Adicionada consulta automática de comunicados pendentes por endpoint JSON, com verificação imediata e a cada 10 segundos em todas as telas autenticadas.
- Confirmação assíncrona de leitura; após confirmar, a próxima atualização pendente aparece sem trocar de página.
- Mantida a exigência de rolar até o final e marcar ciência.
- Mascote redesenhado como super-herói original do GerEdu, com corpo, capa, uniforme e gestos.
- Mascote pode ser arrastado e sua posição fica salva no navegador.
- Diálogo do assistente exibe dias letivos restantes e data de encerramento do calendário ativo.
- Incluída nota TXT `2026.11.13.15.txt` e migration `0013_comunicado_global_mascote_r15`.

## r16 — 13/11/2026
- Mascote redesenhado com aparência de criatura fantástica doméstica original, inspirada na referência enviada, sem reproduzir personagem protegido.
- Animação de portal: desaparece periodicamente e retorna com efeitos de energia.
- Balão de fala pode ser fechado pelo botão ou clicando no próprio balão.
- Janela de diálogo fecha pelo botão, tecla Esc ou clique fora.
- Mantida a interação de arrastar e posicionar o mascote.
- Incluída nota TXT `NOTAS_VERSAO_2026-11-13-r16.txt` e migration `0014_comunicado_portal_duende_r16`.

## r17 — 13/11/2026
- Mascote redesenhado com proporções mais harmoniosas, expressão amigável, túnica clara e chapéu pontudo verde.
- Refeito o ciclo do portal com temporização sequencial explícita para corrigir falhas de desaparecimento/reaparecimento.
- Balão de boas-vindas e janela de diálogo possuem botões próprios de fechar.
- Boas-vindas personalizadas com primeiro nome; fallback para username.
- Mantidas a arrastabilidade, posição salva, ajuda e informação do calendário letivo.
- Incluída nota TXT `NOTAS_VERSAO_2026-11-13-r17.txt` e migration `0015_comunicado_duende_boas_vindas_r17`.

## r18 — 13/11/2026
- Mascote ganhou dança contínua, com balanço corporal, pequenos saltos, gestos e movimento de braços e cabeça.
- Portal redimensionado para acompanhar a área ocupada pelo mascote.
- Efeito de moedas douradas durante entrada e saída do portal.
- Seletor de tempo de visibilidade: sempre, 5, 15, 30 minutos, 1 ou 2 horas.
- Ao atingir o limite escolhido, mascote se recolhe e deixa botão mágico para reaparecer.
- Preferência salva localmente por usuário/navegador.
- Calendário apresenta dias letivos restantes e dias corridos até a data final cadastrada.
- Nota TXT `NOTAS_VERSAO_2026-11-13-r18.txt` e migration `0016_comunicado_duende_danca_r18`.

## r19 — 13/11/2026
- Substituído o desenho vetorial anterior por GIF animado original de 16 quadros, em estilo 3D, com dança em loop.
- Adicionada reação ao cursor com inclinação em perspectiva 3D, resposta ao clique e suporte a arrastar.
- Mantidos portal e moedas douradas, preferências de visibilidade, boas-vindas e calendário.
- Mídia: `core/static/img/duende_geredu_danca.gif`.
- Nota TXT `NOTAS_VERSAO_2026-11-13-r19.txt` e migration `0017_comunicado_duende_3d_r19`.

## r20 — 13/11/2026
- Substituído GIF por modelo 3D GLB/GLTF renderizado com Three.js.
- Modelo dividido em partes para animação procedural articulada de cabeça, braços, pernas e pés.
- Interação com cursor, inclinação em perspectiva, olhar direcionado, clique e arraste.
- Rotinas manhã/tarde/noite com iluminação e ritmos de movimento distintos.
- Após inatividade, o mascote passeia pela parte inferior da tela, muda de posição gradualmente e depois descansa/deita; desperta com interação.
- Mantidos portal, moedas, temporizador, boas-vindas, diálogos e calendário.
- Incluídos `core/static/models/duende_geredu.glb`, nota TXT r20 e migration `0018_comunicado_duende_3d_rotinas_r20`.


## r21 — 16/11/2026
- Mascote 3D ampliado com novo enquadramento para evitar corte do personagem e balão de boas-vindas mais largo.
- Boas-vindas agora combinam nome do usuário, dias letivos e dias corridos restantes até o fim do calendário.
- Botão para desaparecer com passe mágico e permanecer como trevo de quatro folhas; trevo reativa o mascote com animação.
- Atalho para convidar o duende a dançar.
- Painel Busca Ativa organizado em abas internas com fila, prazos, prioridade e importações/backup.
- Último upload destacado no painel com arquivo, data, ano letivo e totais de vínculo.
- Fila principal reduzida para 15 estudantes por página.
- Nota TXT `NOTAS_VERSAO_2026-11-16-r21.txt` e migration `0019_comunicado_mascote_busca_ativa_r21`.


## r22 — 16/11/2026
- Reduzido o tamanho do mascote e redesenhado como um guardião da floresta 3D original, mais compacto e arredondado, com chapéu de folha e cachecol.
- O trevo de retorno agora fica no canto inferior direito e mede aproximadamente 30 px.
- Criado dashboard independente da Busca Ativa, com filtros por ano, turno e turma, indicadores de infrequência e providências, distribuição por turma, último upload e filas prioritárias.
- Atalho para o dashboard adicionado ao cabeçalho do painel atual.
- Preservadas as rotinas operacionais e não foram criadas migrations de banco.
- Nota TXT: `NOTAS_VERSAO_2026-11-16-r22.txt`.


## r23 — 16/11/2026
- Dashboard: adicionado comparativo histórico por ano letivo e ano explícito na tabela de turmas.
- Mascote: palco 3D reduzido, câmera reenquadrada e passeio limitado ao palco para impedir que o personagem saia da área visível.
- Ao desaparecer, o trevo fica fixo no extremo inferior direito e foi reduzido para aproximadamente 22 px.
- Busca Ativa: unificação visual de cabeçalho, navegação por abas, cartões, tabelas e controles.
- Sem mudanças no banco de dados; sem migration.
- Nota TXT: `NOTAS_VERSAO_2026-11-16-r23.txt`.


## r24 — 16/11/2026
- Fila de trabalho do relatório 25%+ passou para a primeira posição e recebeu destaque visual.
- Primeira aba interna do painel operacional agora é a fila prioritária 25%+.
- Regra da fila ajustada: somente providências abertas com prazo vigente retiram temporariamente o estudante; ações vencidas ou sem prazo permanecem visíveis para revisão.
- Conclusão posterior à última importação continua sendo respeitada; nova sinalização em importação posterior recoloca o estudante.
- Mascote reduzido e reenquadrado no canvas 3D; removida restauração de posição antiga que causava corte; início fixo no canto inferior direito e arraste preservado.
- Nota TXT: `NOTAS_VERSAO_2026-11-16-r24.txt`.
- Migration `0021_comunicado_fila_prioritaria_r24.py` publica a nota no sistema.


## r24 — 16/11/2026
- Fila de trabalho do relatório 25%+ passou para a primeira posição e recebeu destaque visual.
- Primeira aba interna do painel operacional agora é a fila prioritária 25%+.
- Regra da fila ajustada: somente providências abertas com prazo vigente retiram temporariamente o estudante; ações vencidas ou sem prazo permanecem visíveis para revisão.
- Conclusão posterior à última importação continua sendo respeitada; nova sinalização em importação posterior recoloca o estudante.
- Tela 25%+ reorganizada como central de trabalho, com filtros, status da providência e acesso direto à ficha.
- Mascote reduzido e reenquadrado no canvas 3D; removida restauração de posição antiga que causava corte; início fixo no canto inferior direito e arraste preservado.
- Nota TXT: `NOTAS_VERSAO_2026-11-16-r24.txt`.
- Migration `0021_comunicado_fila_prioritaria_r24.py` publica a nota no sistema.


## r25 — 16/11/2026
- Nova aba "Conferir últimos lançamentos" ao lado da fila 25%+.
- A fila acompanha todos os estudantes vinculados da importação mais recente, independentemente do percentual.
- Cada aluno sai da fila após uma ação não cancelada ser registrada depois do upload atual; ações antigas ou canceladas não contam.
- Nova importação abre uma nova rodada de conferência sem apagar histórico.
- Mascote ampliado após o ajuste excessivo de redução da r24; corpo inteiro continua enquadrado.
- Nota TXT: `NOTAS_VERSAO_2026-11-16-r25.txt`.
- Migration `0022_comunicado_fila_ultimos_lancamentos_r25.py` publica a nota no sistema.

## 2026.11.17-R31 — Dashboard inicial e importação de avaliações diagnósticas
- Tela inicial com indicadores gerais e atalhos de navegação.
- Importação de planilhas diagnósticas LP/MT em lote, com filtro da unidade e correspondência pela matrícula institucional.
- Persistência dos grupos originais e atualização sem duplicidade por estudante/ano/disciplina.
- Comunicado de versão publicado por migração de banco.

## R36 — 2026-11-26 — Monitoramento do Diário Eletrônico e compatibilidade do duende
- Adicionado módulo de monitoramento por planilha, com importações versionadas, painel de coordenação, filtros, detalhamento e alertas de inconsistências.
- Adicionado pré-cadastro de professor, aprovação pela coordenação e perfil restrito MONITORAMENTO.
- Adicionado histórico de providências e publicação de nota de atualização para confirmação de leitura.
- Incluída planilha inicial (328 registros/39 professores); percentual individual de 75% não é inferido sem dados suficientes.
- Reforçadas animações de moedas/brilhos e fallback visual 2D para WebGL/Three.js indisponível; respeitada preferência de movimento reduzido.
- Preservação de funcionalidades existentes e histórico de importações.

## 2026-11-26 — R37
- Monitoramento: notas/orientações individuais da coordenação, com vínculo opcional a turma/componente e opção de e-mail.
- Pré-cadastro aprovado: tentativa de envio de e-mail simples de ativação; falha SMTP não desfaz a aprovação.
- Portal do professor: cartões e explicações didáticas, alertas específicos, ações sugeridas, notas da coordenação e índice de consistência 0–100.
- Novo checklist de conferência/fechamento anual por professor, turma, componente e quatro bimestres; status confirmado manualmente pela coordenação.
- Chat interno com mensagens diretas e presença Disponível/Ausente/Offline.
- Duende: moedas/brilhos acionados por Web Animations API, camada de renderização ajustada e tratamento de movimento reduzido.
- Preservação: mudanças aditivas, mantendo módulos, dados e históricos existentes.


## R38 — 26/11/2026

- Chat global flutuante estilo Messenger, minimizável/maximizável e responsivo.
- Painéis de professores em cartões, matrícula pendente com alerta e correção.
- Portal do professor e fechamento anual redesenhados para uso móvel.
- Duende com fallback animado independente de WebGL/CDN.
- Pré-cadastro de professor permite matrícula ausente; correção posterior pela coordenação.

## R39 — 26/11/2026
Chat reposicionado junto à barra superior com janela arrastável em desktop e minimizável/maximizável. Monitoramento organizado em abas Dashboard, Professores e Registros/Filtros; dashboard inicial e painéis individuais agrupados.

## R40 — 26/11/2026
- Chat com acesso superior junto ao menu de usuário, badge de não lidas, painel reposicionado e emoticons.
- Janela de conversa arrastável/minimizável/maximizável/restaurável.
- Painéis de professores com grade responsiva e cartões mais largos.
- Duende: apresentação principal passa a usar fallback CSS animado estável, evitando inconsistências do WebGL no Chrome.
- Atualização visual/usabilidade; sem alteração de regras de negócio.


## R41 — 26/11/2026
Cadastro de professores modernizado com foto opcional, monitoramento individual refinado e remoção do Chat na sidebar, mantendo o atalho na barra superior. Consulte NOTAS_VERSAO_2026-11-26-r41.txt.

## R42 — 26/11/2026
- Monitoramento exibe série + turma (ex.: 7ºA), extraída da EtapaEducacenso e combinada com a turma original.
- Painel individual refinado com navegação Resumo/Orientações/Atribuições e melhor adaptação móvel.
- Chat: notificações de novas mensagens via navegador (com permissão) e duas marcas estilo WhatsApp: cinzas para entregue e azuis para lida.
- E-mails para eventos do pré-cadastro: recebido, análise, rejeição, aprovação/ativação, suspensão e correção de matrícula.
- Migration R42 publica nota de atualização; sem alteração de regras de acesso ou dados existentes.

## R43 — 26/11/2026
- Correção de TemplateSyntaxError na tela de monitoramento individual do professor.
- Separação e formatação das tags condicionais na área de alertas/acompanhamento.
- Mantidas funcionalidades anteriores.

## R44 — 26/11/2026
- Chat: presença automática para usuários com atividade recente (90 segundos), heartbeat a cada 20 segundos e status Disponível reativado por interação.
- Lista de contatos: Disponíveis primeiro; conversas mais recentes e não lidas priorizadas.
- Polling reduzido: mensagens 6s, contatos 45s, heartbeat 20s, comunicado pendente 45s.
- Consultas de presença otimizadas com criação em lote e subqueries para última mensagem; índice adicional para mensagens recebidas.
- Fechamento anual: sincronização de checklist em lote e paginação de 40 registros por página.
- Nota TXT: `busca_ativa/atualizacoes/NOTAS_VERSAO_2026-11-26-r44.txt`.

## R45 — 26/11/2026
- Chat: contatos online/ausentes em primeiro; remetentes recentes destacados no topo; demais offline ocultos em grupo recolhido. Busca expande o grupo Offline.
- Pré-cadastro: coordenação pode revisar e corrigir dados, matrícula funcional e foto antes da aprovação; correções registradas no histórico.
- Usuários: fotos de perfil adicionadas em criação/edição administrativa e edição dos próprios dados; avatar superior exibe a foto quando disponível.
- Foto do pré-cadastro transferida para a conta no momento da aprovação.
- Migration `usuarios.0005_usuario_foto` e comunicado R45.
- Alterações aditivas; preserva atribuições e históricos.


## R47 — 26/11/2026
- Matrícula editável a qualquer momento, inclusive após aprovação, com unificação segura de registros.
- Professores importados sem acesso permanecem visíveis na tela de pré-cadastros para revisão/correção.
- Chat com atualização incremental e envio otimista para reduzir espera percebida.
- Mascote 3D limitado a ~15 FPS e suspenso com aba oculta.

## R49 — 26/11/2026
- Matrícula validada em pré-cadastro aprovado mantém o professor visível na coordenação, mesmo sem registros na importação atual; indicação explícita de sem registros/sem alertas registrados.
- Chat: correção de race condition entre conversas, atualização incremental, recibos de leitura incrementais e envio otimista. Polling de mensagens em 8 segundos e pausado quando a aba está oculta.
- Monitoramento: elimina consultas repetidas por professor ao calcular scores.
- Migration `0020_publicar_atualizacao_r49` publica comunicado; sem alteração de schema.

## R50 — 26/11/2026
- Confirmação de ativação enviada durante aprovação, com auditoria de tentativa, destinatário, evento, sucesso e erro SMTP.
- Novo registro administrativo de e-mails do Monitoramento no Django Admin.
- Botão de reenvio do e-mail de ativação para cadastros aprovados.
- Configuração SMTP com timeout de 15s e variáveis de ambiente para porta/TLS.
- Migration `0021_email_notificacao_monitoramento` cria log de envios; `0022_publicar_atualizacao_r50` publica comunicado.
- SMTP deve estar configurado com `EMAIL_HOST_USER` e `EMAIL_HOST_PASSWORD` (Gmail App Password). A aprovação não é cancelada por falha de e-mail.


## R51 — 26/11/2026
- Matrículas funcionais fora da planilha aceitas na inscrição e validação; cria ficha sem atribuições importadas.
- Configuração SMTP na interface administrativa, senha criptografada.
- Disparo de alerta coletivo para professores validados, com auditoria de envio.


## R52 — 26/11/2026
- Corrige o disparo de alertas coletivos aos professores aprovados: argumento `event` corrigido para `evento`, compatível com `email_professor_evento()`.
- Evita TypeError na view `disparar_alerta_professores_validados`; mantém auditoria e contagem individual de envio/falha.

## R53 — 26/11/2026
- Histórico de e-mails com busca e filtros de sucesso/falha.
- Armazena conteúdo de mensagem para reenvio controlado de tentativas falhas.
- Tela de reenvio individual de falhas.
- Botão de teste SMTP para o remetente configurado.
- Diagnóstico técnico por tentativa e timeout de 20s.
- Migration `0026_historico_email_conteudo_r53` adiciona conteúdo ao log e publica comunicado.

## R54 — Envio de e-mail via API HTTPS para Railway Hobby
- Diagnóstico: Errno 101 ao conectar smtp.gmail.com é restrição de saída SMTP do Railway Hobby, não erro de senha.
- Configuração permite selecionar SMTP ou Resend API (HTTPS).
- Chave Resend criptografada no banco; nunca exibida novamente.
- Teste de provedor respeita opção selecionada.
- Registro histórico de tentativas preservado e diagnóstico HTTP/API registrado sem expor chave.
- Remetente deve ser domínio verificado no serviço.
- Migration 0027 e comunicado de atualização R54 incluídos.
- Testes SMTP/API reais não executados sem credenciais e acesso ao Railway.

## R56 — 27/11/2026 — Matrículas externas e painel sem registros
- Pré-cadastro aceita matrícula funcional ausente da planilha atual; vínculo com ficha existente é reaproveitado quando disponível.
- Matrícula desconhecida segue fluxo de aprovação que cria ficha sem atribuições.
- Painel do professor com zero registros apresenta mensagem positiva de ausência de alertas, com esclarecimento de que novas atribuições aparecerão após importação.
- Sem migrações.
- Validação sintática; runtime/testes Django não executados.


## R57 — 27/11/2026 — Alertas complementares do Diário Eletrônico
- Importação CSV separada para a tabela de coordenadores do SigEduca.
- Notificações persistentes no painel dos professores para campos ausentes, dias sem lançamento e elegibilidade Pé de Meia.
- Faixas padrão: 7–14 dias informativo, 15–29 atenção, 30+ urgente.
- Deduplicação por assinatura do alerta; nomes não vinculados são reportados à coordenação.
- Migration 0029 e comunicado 0030.
- Validação sintática/ZIP; runtime Django e migração em banco não executados.

## R58 — 27/11/2026 — Correção da migração dos alertas R57
- Corrigido `model_name` da operação AddConstraint na migration `0029_alerta_campos_diario_r57`: `alertacampodiario`.
- Corrige o KeyError durante `python manage.py migrate`.
- Não requer nova migration nem uso de `--fake`; a migration 0029 original deve ser reaplicada após substituir o arquivo corrigido.
- Validação sintática e ZIP; aplicação em banco Railway não executada.


## R59 — 27/11/2026 — Monitoramento detalhado do CSV do Diário
- Persistência das importações e linhas do CSV.
- Status de vínculo/notificação interna, sem cadastro e ambiguidades.
- Filtros e exportação CSV por professor, turno, turma, gravidade e status.
- Menu de coordenação com acesso ao painel de monitoramento da segunda planilha.


## R60.30 — Catálogo, distribuição e atribuição docente

- Cadastro/edição de disciplinas por etapa; desativação e reativação preservando histórico.
- Distribuição de aulas por turma antes da designação do professor.
- Atribuição e edição posterior do professor, listagem agrupada por docente e pendências sem docente.
- Filtro por professor no monitoramento dos diários.
- Migration `0043_professor_opcional_atribuicao`.
