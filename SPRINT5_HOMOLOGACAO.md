# Sprint 5 — registro de homologação local

Estado: **homologação local executada, NO-GO para deploy**. Esta matriz distingue código e testes locais de validação jurídica, operacional e em navegador. Data: 12/12/2026.

## Matriz dos 35 requisitos

`A` = atendido no código e verificado localmente; `P` = parcial, depende de validação ou medida adicional; `E` = em avaliação; `NA` = não aplicável comprovado. Cada linha inclui a evidência, o risco remanescente e a pendência. Os testes citados integram a suíte local; não equivalem a homologação em produção.

| Item | Estado | Evidência de código e teste | Risco e pendência |
| --- | --- | --- | --- |
| L1.1 Política de Privacidade | P | `front_end/src/pages/DocumentosLegais.jsx`, `test/sprint5Documents.test.js` | Rascunho sem aprovação jurídica, contato formal e retenção definida. |
| L1.2 Termos de Serviço | P | `DocumentosLegais.jsx`, rotas em `App.jsx`, teste dos documentos | Rascunho sem aprovação e vigência. |
| L1.3 Consentimento de cookies, se aplicável | E | JWT em `front_end/src/authSession.js`; `back/sigeo_core/settings.py` desliga credenciais CORS | Revisar tecnologias de terceiros e necessidade legal antes de criar banner/aceite. |
| L1.4 Formulários adequados à LGPD | P | Avisos em `Cadastro.jsx`, `PreferenciasParticipante.jsx`, `Chatbot.jsx`; `privacyFlows.test.js` | Revisão jurídica do texto e finalidades pendente. |
| L1.5 Coleta mínima | P | `RegisterSerializer` e `UserPreference` em `back/apps/users`; testes de preferências | Necessária revisão de campos, retenção e minimização ponta a ponta. |
| L1.6 Auditoria de acessibilidade | P | `front_end/test/uiSprint4.test.js`, `useDialogFocus.js`; navegação móvel Chrome CDP em Login, Cadastro, Projetos, Perfil, Histórico, painel e administração | Sem leitor de tela, medição de contraste e verificação completa de teclado. |
| L1.7 Textos alternativos | P | Ícones decorativos com `aria-hidden`, `EventCard.jsx` | Inspecionar todas as imagens e mapas em leitor de tela. |
| L1.8 Contraste | P | Estilos Tailwind em `App.jsx` e páginas | Sem medição sistemática de contraste. |
| L1.9 Teclado | P | `useDialogFocus.js`, `uiSprint4.test.js`; diálogo de avaliação | Teste manual de teclado e foco ainda necessário. |
| L1.10 Ausência de avaliações/promessas falsas | P | Avaliação vinculada a inscrição em `events/views.py`; dados de demonstração em `preparar_demo_sprint_2e1.py` | Revisar conteúdo persistente antes da apresentação; nenhum depoimento foi criado nesta sprint. |
| L1.11 Conformidade LGPD | P | Fluxos de encerramento em `users/closure*.py`, rascunhos e avisos | Depende de análise jurídica, retenção, operadores e processos externos. |
| L1.12 Controle de acesso | A | `users/permissions.py`, `events/views.py`; `test_admin_privileges.py`, `test_permissions.py`, `tests.py` | Revalidar papéis e privilégios no ambiente de implantação. |
| L1.13 HTTPS | P | `settings.py` configura redirecionamento e cookies seguros; `test_environment.py`, `viteConfig.test.js` | Certificado, proxy e HSTS precisam de verificação no destino. |
| L1.14 Validação de inputs | A | Serializers em `users` e `events`; `test_input_validation.py`, `test_password_change.py` | Manter revisão ao criar novos campos. |
| L1.15 SQL Injection | P | ORM e parâmetros em consultas inspecionadas; teste negativo de busca literal em `test_input_validation.py` | O teste cobre a busca de eventos, não todas as consultas futuras. |
| L1.16 Rollback | A | `test_closure_migration.py` executa downgrade/upgrade em `sigeo_ps_test`; `pg_dump`/`pg_restore` ensaiados em banco descartável | Recuperação do banco persistente e janela operacional precisam ser validadas antes de deploy. |
| L1.17 Expiração de sessão | A | JWT 15 min/7 dias em `settings.py`; `test_jwt_sessions.py`, `jwtSession.test.js` | Relógio e comportamento do proxy devem ser validados no destino. |
| L1.18 Logs | P | `test_safe_logs.py` impede vazamento do erro Gemini | Revisar retenção, acesso e coleta centralizada de logs. |
| L1.19 Menor privilégio | A | `users/permissions.py`, `test_admin_privileges.py`, métricas segregadas em `events/views.py` | Conferir contas reais e permissões antes do deploy. |
| L1.20 Monitoramento | E | Falhas retornam códigos controlados; ausência de monitoramento de implantação verificado | Definir alertas, saúde, incidentes e responsáveis. |
| L2.1 Criptografia | P | Hash Django e exigência HTTPS em `settings.py` | Criptografia de banco/backup e TLS real não verificados. |
| L2.2 XSS | A | React renderiza texto; `renderSafety.test.js`; avaliação exibida sem HTML | Manter proibição de HTML executável em novos componentes. |
| L2.3 Sanitização contextual | P | Validação em serializers; saída textual React; `test_input_validation.py` | Revisar novos destinos de URL, atributos e logs caso surjam. |
| L2.4 MFA | E | Autenticação JWT atual em `users/jwt_auth.py` | Decisão de necessidade e desenho de MFA ainda pendentes. |
| L2.5 Hash de senhas | A | `set_password` e `validate_password` em `users/views.py` e `serializers.py`; `test_password_change.py` | Política de senhas exige revisão contínua. |
| L2.6 Invalidação no logout | A | `users/views.py`, `authSession.js`; `test_jwt_sessions.py`, `jwtSession.test.js` | Access emitido pode viver até expirar; troca de senha incrementa versão. |
| L2.7 Segredos fora do frontend | A | Chave Gemini no backend em `ai_integration/services.py`; `test_environment.py`, `viteConfig.test.js` | Conferir segredos do ambiente de deploy sem expô-los. |
| L2.8 Backend/banco como fonte confiável | A | Elegibilidade em `events/services.py`; recomendações em `events/recommendations.py`; testes de API | O frontend apenas usa indicadores retornados pela API. |
| L2.9 Exposição mínima por usuário | A | `MinhasAvaliacoesView`, `ImpactoSocialView`, `UserProfileSerializer`; testes de isolamento | Revisar agregados caso se tornem públicos. |
| L2.10 Validação de todos os campos | P | Serializers e `test_input_validation.py` | Auditoria exaustiva de cada entrada ainda pendente. |
| L2.11 Autenticação no backend | A | `ClosureAwareJWTAuthentication`, permissões; `test_jwt_sessions.py`, `test_permissions.py` | Validar configurações reais no destino. |
| L2.12 CORS | A | Origens explícitas em `settings.py`; `test_environment.py` | Conferir apenas origens reais antes do deploy. |
| L2.13 Rate limiting, incluindo Gemini | A | `sigeo_core/throttling.py`, escopos em `ai_integration/views.py`; `test_rate_limiting.py`, `test_recommendation_explanations.py` | Redis e proxy reais devem ser validados. |
| L2.14 RLS | E | Isolamento atual por permissão e queryset em `users` e `events` | Avaliar defesa em profundidade no PostgreSQL; não foi declarado inaplicável. |
| L2.15 Expiração e refresh no logout | A | SimpleJWT com rotação/blacklist em `settings.py`; `test_jwt_sessions.py`, `jwtSession.test.js` | Verificar rotinas de limpeza da blacklist. |

**Cobertura de auditoria:** 35/35 itens classificados. **Atendimento comprovado:** 15 A, 16 P, 4 E, 0 NA; 15/35 = **42,9%** pela definição estrita `A`. A meta de 85% não foi atingida. Os 20 itens restantes exigem validação jurídica, operacional, assistiva ou prova específica; não foram convertidos em `A` por inferência. Não há declaração de conformidade LGPD integral.

### Correção nesta etapa e dependência por requisito

As evidências de código, teste e risco de cada item constam na matriz acima. `—` significa que não houve correção de produção justificada nesta etapa; validação local não equivale a publicação.

| Item | Correção ou evidência acrescentada nesta etapa | Dependência externa ou decisão pendente |
| --- | --- | --- |
| L1.1 | Acesso público verificado no navegador local; texto segue rascunho. | Aprovação jurídica, contato e retenção. |
| L1.2 | Acesso público verificado no navegador local; texto segue rascunho. | Aprovação jurídica, versão e vigência. |
| L1.3 | Inventariados JWT/localStorage, cookies Django e serviços externos. | Análise jurídica das tecnologias e necessidade de consentimento. |
| L1.4 | Cadastro e Perfil inspecionados no navegador local. | Revisão jurídica dos avisos. |
| L1.5 | Massa E2E usa dados sintéticos e não altera preferências persistentes. | Inventário e retenção aprovados. |
| L1.6 | Navegação móvel em telas principais e testes de componentes. | Leitor de tela e auditoria assistiva. |
| L1.7 | Ícones decorativos e rótulos revistos por código. | Teste de leitor de tela em imagens/mapa. |
| L1.8 | Inspeção estática de estilos; não houve medição completa. | Medição WCAG AA em estados e temas reais. |
| L1.9 | Controles de foco e diálogos cobertos por testes de componentes. | Ensaio manual completo de teclado. |
| L1.10 | Avaliação sintética registrada só no banco de teste, identificada como tal. | Revisão editorial dos dados persistentes. |
| L1.11 | Fluxo sintético de encerramento exercitado localmente. | Avaliação jurídica e procedimentos externos. |
| L1.12 | Papéis de organizador/revisor/executor abriram telas locais; suíte de autorização passou. | Revisão de permissões de contas reais antes do deploy. |
| L1.13 | `manage.py check` e configuração local revisados. | Certificado, proxy, HTTPS e HSTS reais. |
| L1.14 | Suíte completa de serializers e validação de entradas passou. | Revisão contínua ao adicionar campos. |
| L1.15 | Busca de SQL dinâmico não encontrou consulta construída com entrada do usuário; adicionado teste negativo de busca com expressão SQL literal. | Revisão de futuras consultas e pentest externo. |
| L1.16 | Backup/restauração e smoke em banco descartável concluídos. | Plano e ensaio operacional do banco de implantação. |
| L1.17 | Testes JWT e logout no navegador local passaram. | Verificação de relógio e proxy reais. |
| L1.18 | Testes de logs seguros passaram. | Política de retenção, acesso e coleta centralizada. |
| L1.19 | Dois organizadores sintéticos não viram projetos um do outro no painel. | Revisão de contas privilegiadas reais. |
| L1.20 | Health checks locais de Postgres/Redis observados no Compose. | Monitoramento da aplicação, alertas, responsáveis e incidente. |
| L2.1 | Hash de senhas e configuração de cookies seguros inspecionados. | TLS e criptografia/guarda de backups reais. |
| L2.2 | Testes de renderização segura passaram; sem `dangerouslySetInnerHTML` encontrado. | Revisão contínua de novas saídas. |
| L2.3 | Validação de texto e saída React verificadas na suíte. | Revisão contextual de URLs/atributos novos. |
| L2.4 | Ausência de MFA documentada; nenhuma implementação parcial criada. | Decisão e desenho robusto para administradores. |
| L2.5 | Testes de cadastro e troca de senha passaram. | Revisão futura da política de senhas. |
| L2.6 | Logout real via navegador local removeu access/refresh; backend retornou 204. | Observar revogação em implantação distribuída. |
| L2.7 | Build usa URL fictícia e chave Gemini permanece no backend. | Gestão de segredos de implantação. |
| L2.8 | Recomendações e inscrição E2E usaram dados do backend isolado. | Nenhuma para comprovação local; monitorar regressões. |
| L2.9 | Fluxos por papel e testes de isolamento passaram. | Revisão de dados agregados públicos futuros. |
| L2.10 | Testes de validação passaram; não há inventário exaustivo de cada entrada. | Auditoria adicional por endpoint. |
| L2.11 | Login e APIs administrativas testados com JWT; suíte negativa passou. | Configuração de identidade de implantação. |
| L2.12 | CORS de origens explícitas confirmado por configuração/testes. | Lista final de domínios e previews. |
| L2.13 | Testes de rate limiting e proteção Gemini passaram. | Redis privado e proxies reais. |
| L2.14 | Isolamento pelo ORM demonstrado; RLS não foi ativado. | Decisão sobre roles/políticas/conexões se RLS for adotado. |
| L2.15 | Rotação/revogação cobertas por testes; logout E2E passou. | Limpeza periódica da blacklist em operação. |

## Operação e migrations

- As migrations existentes `events.0010` e `users.0004` a `0007` constaram aplicadas no banco local `127.0.0.1/sigeo_ps` em consulta de leitura. Esta sprint não aplicou migrations ao banco persistente e não gerou novas migrations.
- `back/sigeo_core/test_settings.py` fixa `sigeo_ps_test`, exige modo de teste e isola caches; `test_closure_migration.py` faz rollback/upgrade somente nesse banco.
- Plano para uma futura aplicação controlada: confirmar host e nome do banco, registrar estado de `showmigrations`, obter backup validado com `pg_dump` e teste de recuperação em banco descartável, agendar janela, aplicar migrations em ordem, executar checks e smoke tests, e manter procedimento de recuperação documentado. Nenhum passo dessa aplicação foi autorizado nesta sprint.
- Os dados demonstrativos persistentes não foram criados, editados ou apagados. Uma revisão de sua qualidade exige inspeção específica com autorização e registro dos identificadores.

## Homologação ponta a ponta local

O comando `preparar_homologacao_predeploy` exige `SIGEO_ENV=test`, PostGIS local `sigeo_ps_test` e, para aplicar, senha sintética temporária de pelo menos 20 caracteres. O modo padrão é dry-run. Ele é idempotente, identifica todos os registros com `[SIGEO-PS PREDEPLOY E2E]`, recusa banco remoto/persistente e não sobrescreve registros existentes. O teste `test_predeploy_demo.py` cobre as guardas e a repetição. A aplicação ocorreu exclusivamente no banco descartável `127.0.0.1/sigeo_ps_test`, com seis contas sintéticas e oito eventos: compatibilidade alta, parcial e baixa, espera, inscrição cancelada, histórico, outro organizador e evento cancelado. Foram criadas três inscrições iniciais: histórica confirmada, lotação confirmada por outra conta e inscrição cancelada. Nenhuma senha fixa foi gravada em código. Eventos antigos do banco persistente não foram usados como prova de recomendação.

O navegador integrado falhou no ambiente Windows (`CreateProcessWithLogonW failed: 1920`). Foi utilizado Chrome headless local via CDP, com Django em `sigeo_core.test_settings` e Vite ligado somente a `http://127.0.0.1:8000/api`. O script `front_end/scripts/predeployE2E.cjs` fez pré-checagem dos oito eventos marcados antes de qualquer escrita. Resultado positivo no viewport móvel de 390 px para páginas públicas, login, recomendações futuras e pontuação, Perfil/preferências, avaliação de evento histórico, inscrição seguida de cancelamento, lista de espera, solicitação de encerramento, logout com remoção de tokens, painéis de dois organizadores, isolamento visual de seus projetos, criação de evento como formulário, indicadores próprios e abertura do painel de encerramentos por revisor/executor. As escritas E2E ficaram no banco de teste: uma avaliação, uma inscrição confirmada depois cancelada, uma inscrição pendente e uma solicitação de encerramento. O roteiro de mutações foi feito uma vez; repetição posterior encontrou estados já alterados, por isso não constitui nova falha funcional. O primeiro teste de logout tinha asserção restrita para a rota final; o backend retornou 204 e o navegador removeu tokens, e a asserção foi corrigida. O modo `--logout-only` passou depois.

**Ainda não homologados visualmente:** cadastro efetivo, troca de senha, criação/edição/exclusão de projeto, busca detalhada, ações de análise/preparação/autorização/execução do encerramento, comunicação, navegação desktop, teclado completo, leitor de tela e explicação Gemini real/fallback. Testes backend cobrem transições administrativas, bloqueios, concorrência, rollback e revogação; isso é evidência de API, não de interação visual. Não foram enviados e-mails ou notificações reais, nem desativadas contas persistentes.

## Segurança, privacidade e acessibilidade

- **Segurança:** revisão local encontrou ORM nas consultas com entrada de usuário e nenhum `dangerouslySetInnerHTML`; serializers, autorização, segregação por organizador, rate limiting, erros controlados e logs seguros possuem testes. JWT de acesso e refresh ficam em `localStorage`, logo um XSS futuro poderia capturá-los; manter CSP e revisão de dependências/saídas é importante. Expiração curta, rotação e blacklist reduzem a janela, mas não tornam o armazenamento imune. Nenhum ataque de injeção sistemático ou pentest externo foi executado.
- **Cookies/terceiros:** a SPA guarda JWT e dados básicos de sessão em `localStorage`; não usa cookies para autenticação da API (`CORS_ALLOW_CREDENTIALS=False`). O Django admin pode usar cookies de sessão e CSRF. Mapa usa tiles OpenStreetMap; autocomplete usa Nominatim; Gemini pode receber texto e resumo de compatibilidade em ações específicas. Os avisos de interface descrevem esses fluxos. A necessidade de consentimento depende da análise jurídica e da configuração real de terceiros; não foi criado banner presumindo essa conclusão.
- **MFA:** não existe segundo fator. Para contas administrativas capazes de autorizar e executar encerramento, recomenda-se desenhar MFA completo com recuperação, enrolamento, revogação e testes antes de liberar a operação real. Não se implementou fator parcial.
- **RLS:** o isolamento atual ocorre nas permissões e querysets Django, com testes negativos. Adotar Row-Level Security exigiria roles, contexto por conexão, políticas, tratamento de conexões reutilizadas e testes; ativação pontual sem isso poderia quebrar ou contornar o isolamento. Decisão permanece em avaliação.
- **Acessibilidade:** telas principais foram abertas em viewport móvel, com largura sem rolagem horizontal nos documentos públicos. Labels, `role=alert/status`, foco visível e diálogos têm evidência em código/testes. Não houve medição sistemática de contraste AA, teste assistivo com leitor de tela, auditoria completa da ordem de foco ou ensaio desktop. Esses itens seguem parciais.

## Backup, infraestrutura e validação

Foi realizado `pg_dump -Fc` do banco sintético `sigeo_ps_test` em `/tmp/sigeo-predeploy-e766066d87.dump` no contêiner PostGIS. O arquivo tinha 92.696 bytes e SHA-256 `4263c6976375f2284d5a6785ccf88443bb17e8b444f25b4d34afaa57ef38de57`. `pg_restore --no-owner --no-privileges` terminou sem erro no banco separado e descartável `sigeo_ps_restore_e766066d87`. Contagens origem/restauração coincidiram: 6 usuários, 8 eventos, 5 inscrições, 1 avaliação e 47 migrations. Smoke confirmou PostGIS 3.5, geometrias SRID 4326, vagas positivas, uma inscrição pendente e migrations `users.0007`/`events.0010`. Apenas o banco descartável de restauração foi removido após o ensaio; o banco persistente `sigeo_ps` não foi alterado. A cadeia de migrations também passou em `makemigrations --check --dry-run`; nenhuma migration foi gerada ou aplicada ao banco persistente.

Configuração prevista: produção exige segredo forte, DEBUG desligado, hosts/CORS explícitos, Redis e PostGIS configurados, cookies seguros, redirecionamento HTTPS e cabeçalhos. `SECURE_HSTS_SECONDS` permanece 0 até validar TLS/proxy real. O Compose local publica Postgres e Redis somente em loopback e possui health checks desses serviços; não demonstra saúde/alertas da aplicação implantada. Nenhum domínio, certificado, monitoramento, alerta, política de backup criptografado ou resposta a incidente foi verificado. Documentos legais continuam rascunhos, sem aprovação, vigência ou contato formal. Recuperação de acesso por e-mail não foi encontrada como fluxo implementado e depende de decisão de produto.

**Validações desta etapa:** 301 testes backend aprovados, 112 subtestes aprovados, uma advertência de depreciação de dependência; 59 testes frontend aprovados, nenhum falho/ignorado. `npm run lint`, `npm run build`, `manage.py check`, `makemigrations --check --dry-run`, `pip check`, `docker compose config --quiet` e `git diff --check` passaram. O primeiro comando frontend `npm test -- --run` foi inválido para `node --test`; repetido corretamente como `npm test`, passou. O build usou `VITE_API_URL=https://api.example.invalid/api`, apenas valor fictício para validar a configuração sem contato externo. O Vite avisou que a base Browserslist tem sete meses; não houve atualização de dependência. O teste backend recriou exclusivamente `sigeo_ps_test` após o E2E, como banco de teste descartável.

**Parecer: NO-GO para publicação.** Antes de uma liberação: (1) aprovação jurídica dos documentos e finalidades/retenção; (2) validação de domínio, TLS, proxy, HSTS, CORS, segredos e Redis/PostGIS privados no destino; (3) plano de monitoramento, incidentes e backup protegido com ensaio operacional; (4) decisão e implementação segura de MFA para funções críticas de encerramento ou bloqueio dessas funções até existir controle equivalente; (5) auditoria assistiva/contraste e E2E desktop, além dos fluxos visuais ainda não executados; (6) avaliação de cookies/terceiros e de RLS com decisão documentada; (7) revisão dos dados persistentes que serão apresentados. A meta de 85% depende dessas provas e não foi declarada atingida.
