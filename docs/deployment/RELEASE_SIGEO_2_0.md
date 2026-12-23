# SIGEO-PS 2.0 — runbook de atualização da instalação existente

**Estado:** plano para revisão humana; nenhuma etapa de publicação está autorizada por este documento.
**Base anterior:** `evolucao/sigeo-ps-2.0` em `cf028878c15670d4c7e6105fbf92f39c0c2eee28`. Para publicar, identificar e revisar o commit de fechamento que contém este runbook e o middleware; nunca implantar somente o SHA anterior.
**Destino:** Render (backend Docker, raiz/contexto `back`), Vercel (frontend), Neon (`SIGEO-PS` / `production` / `neondb`) e Render Key Value (Redis).
**Fuso dos registros de mudança:** America/Fortaleza; registrar também UTC nos logs de infraestrutura.

## 1. Estado conhecido e limites da evidência

- A comparação local `main...HEAD` tem 6 commits exclusivos da evolução e 144 arquivos diferentes. A `main` local parte de `133e15ba7d8ef6d691e5649e3e25d3c872af8d54`; confirmar no provedor Git o SHA do PR, proteções e eventual atualização remota antes de aprovar o merge. O `requirements.txt` da raiz foi removido na evolução; o Render informado usa `back/requirements.txt` por meio de `back/Dockerfile`. Revisar explicitamente essa exclusão no PR.
- O Dockerfile usa Python 3.13, GDAL/GEOS/PROJ, `collectstatic` no build e Gunicorn em `${PORT:-10000}`. Não roda migrations no build/start. Vite exige `VITE_API_URL` HTTPS terminada em `/api`; `front_end/src/api.js` acrescenta os caminhos da API a essa base.
- A auditoria pré-merge registrou 305 testes backend, 59 frontend, lint, build, checks e imagem Docker aprovados em ambiente isolado. São evidências históricas, a repetir no artefato candidato se o SHA mudar. A simulação de `production` não verifica a configuração efetiva de Render/Vercel.
- Nesta adequação, `pytest.ini` passou a coletar `back/sigeo_core`: a suíte local atual executou **309 testes backend e 119 subtestes aprovados**. Os 59 testes frontend, lint e `manage.py check` também passaram. Isso não valida a pausa no Render real nem substitui o ensaio operacional da borda.
- O ensaio real anterior na branch Neon `homologacao-sigeo-v2` aplicou as cinco migrations próprias com preservação dos dados. O backup anterior de `production/neondb` foi restaurado em `restore-production-backup-20261212-0233` / `sigeo_restore_premerge`; contagens e assinaturas coincidiram. O backup em `C:\Users\enioj\AppData\Local\SIGEO-Backups\production-neondb-20261212-023334-01a268be\` deve ser preservado. **Ele não substitui um backup atualizado imediatamente antes da janela.** O dump exige restauração em Neon compatível: a tentativa em PostgreSQL comunitário falhou no parâmetro `pg_attver`.
- O banco publicado tinha, no último inventário, 9 usuários, 8 eventos, 3 inscrições, 1 avaliação, 0 preferências, 42 migrations, `users.0003` e `events.0009`. Essas contagens são referência histórica, não critério para exigir números imutáveis na janela.

## 2. Decisão GO/NO-GO antes de agendar

| Condição | Responsável pela aprovação | Estado atual / critério |
| --- | --- | --- |
| PR revisado, SHA fixado, testes e imagem revalidados; Auto-Deploy Render e publicação Vercel sob controle | Líder técnico e responsável pelo repositório | Confirmar no Git e nos painéis reais. Não presumir que o Auto-Deploy segue desligado. |
| Domínio, TLS, proxy, `X-Forwarded-Proto`, HSTS, hosts, CORS e CSRF verificados no destino | DevOps e segurança | Pendência de verificação real; não ligar confiança no proxy sem comprovar topologia e bloqueio de acesso direto. |
| `DATABASE_URL` de `production/neondb`, PostGIS, estado de migrations, Redis privado/TLS e segregação de ambientes conferidos sem expor segredos | DBA e DevOps | Confirmar IDs de projeto/branch/endpoint por canal administrativo separado da URL de conexão. Abortar se houver ambiguidade. |
| Política de Privacidade, Termos, finalidades, retenção, contato, operadores e dados enviados a terceiros aprovados | Jurídico/encarregado e responsável pelo produto | **Bloqueio de publicação:** os documentos em `DocumentosLegais.jsx` declaram ser rascunhos. Não afirmar conformidade LGPD sem parecer formal. |
| Fluxos críticos de encerramento administrativo avaliados; MFA ou controle equivalente aprovado; comunicação real definida | Segurança, produto e jurídico | Manter autorização/execução de encerramento **bloqueadas** até decisão formal, com permissões não concedidas e operação desabilitada por processo. Não usar marcação fictícia de comunicação. |
| Homologação assistiva/contraste, E2E de fluxos ainda pendentes, dados legados visíveis e critérios de incidente aceitos | QA, acessibilidade e produto | `SPRINT5_HOMOLOGACAO.md` mantém NO-GO de publicação; evidência parcial não vira aprovação automática. |
| Backup novo, checksum, lista e restauração em destino isolado; tempo de recuperação aceito | DBA e responsável pelo incidente | Restauração anterior prova viabilidade, mas o ponto de recuperação deve ser renovado na janela. |
| Janela de manutenção, pausa efetiva de gravações, responsáveis disponíveis e comunicação aos usuários | Release manager e operações | Sem mecanismo de pausa validado, **NO-GO**. Não confiar apenas em aviso visual se a API continuar gravando. |

**GO para executar a janela** requer aprovação nominal de cada responsável acima, evidência anexada ao registro de release e autorização separada para escrita em produção. **NO-GO atual para publicação:** aprovações jurídicas e verificações operacionais listadas seguem pendentes. Preparar o runbook não as supre.

## 3. Configuração e compatibilidade a conferir

No Render, verificar por nomes e comportamento, sem copiar valores secretos para tickets ou logs: `SIGEO_ENV=production`, `DEBUG=False`, `SECRET_KEY` forte e estável, `DATABASE_URL` com TLS para a branch correta, `REDIS_URL` privado (preferir TLS quando suportado), `ALLOWED_HOSTS` explícitos, `CORS_ALLOWED_ORIGINS` com a origem Vercel final, `CSRF_TRUSTED_ORIGINS` somente quando aplicável, `GEMINI_API_KEY`, `GEMINI_MODEL`, `NOMINATIM_USER_AGENT`, `RATE_LIMIT_TRUSTED_PROXY_HOPS`, `SIGEO_TRUST_PROXY_HTTPS`, `SECURE_SSL_REDIRECT` e `SECURE_HSTS_SECONDS`. Confirmar health check `GET /api/health/`, `PORT`, domínio e certificado. Não rotacionar `SECRET_KEY` incidentalmente: ela assina JWTs. Conferir política e cota do Nominatim/Gemini e privacidade de dados enviados.

No Vercel, o build deve conter `VITE_API_URL=https://<api-publica>/api`; não colocar segredo em `VITE_`. Validar o rewrite SPA, o domínio final e se previews estão autorizados no CORS. O JWT é enviado como Bearer; a API não usa cookies cross-origin. Confirmar Redis compartilhado entre instâncias para cache, geocodificação e rate limiting; a blacklist JWT usa tabelas do PostgreSQL. `/api/health/` só retorna 200 com banco e Redis acessíveis. Verificar em infraestrutura real que logs não exponham tokens, credenciais nem conteúdo pessoal.

### Pausa de gravações: controles distintos e prova exigida

O repositório não tinha modo de manutenção nem worker, fila ou agendador configurado; os comandos de gerenciamento existentes não são tarefas agendadas pelo código. O Django 2.0 agora possui `SIGEO_MAINTENANCE_MODE`, **desativado por padrão**. Quando `true`, o middleware devolve 503 para API (inclusive login, refresh e logout), Admin e demais caminhos, independentemente de autenticação ou método; só `GET`/`HEAD /api/health/` alcançam a verificação real de banco e Redis. A resposta 503 é genérica, sem cache e com `Retry-After`. O middleware não bloqueia ORM, comandos Django, conexão direta ao PostgreSQL, workers externos nem instâncias antigas que ainda executem código sem ele. Mudar a variável no Render pode provocar novo deploy/restart; nunca usar sua alteração isolada como início da pausa.

O controle primário proposto é o [Maintenance Mode do Render](https://render.com/docs/maintenance-mode), **se** o serviço for pago e essa opção estiver disponível no painel real. Ele bloqueia tráfego público com 503, inclusive o health check público; o serviço continua acessível por rede privada/SSH. A manutenção no frontend Vercel, sozinha, não protege a API. Se o serviço não oferecer o modo, é obrigatório preparar e ensaiar outro bloqueio **na borda da API** com cobertura do domínio próprio e do `onrender.com`. Sem controle de borda demonstrado, **NO-GO**. O middleware 2.0 é defesa complementar após a troca do backend, não substituto para a versão antiga.

O middleware não consta do SHA anterior `cf02887...`. O runbook **não pode contar com ele** até que o commit de fechamento esteja revisado e presente na imagem candidata. Confirmar sua presença por teste e inspeção do SHA, além de verificar o estado da variável em todas as instâncias.

Antes da janela, operações deve inventariar no Render e demais integrações reais: web services/instâncias, workers, cron jobs, webhooks, scripts de suporte, shells, integrações com escrita no banco e qualquer cliente da rede privada. Suspender cada escritor externo por procedimento aprovado e impedir chamadas privadas não autorizadas. Não há prova, apenas pelo repositório, de que nenhum deles exista. Observar logs e transações abertas após o tempo máximo de requisição; contagens estáveis isoladas **não provam** ausência de writes. O DBA é a única exceção de escrita durante a aplicação das migrations, com conexão e comando identificados.

**Ativação e prova, na ordem:** (1) confirmar Auto-Deploy Render `Off` e o controle de domínios Vercel; (2) ativar o bloqueio de borda Render e registrar horário; (3) testar sem credenciais `GET /api/health/`, `POST /api/users/login/` com corpo inválido e `POST /admin/login/` nos domínios público e `onrender.com`: todos devem retornar 503 da borda, não a resposta normal da aplicação; (4) aguardar requisições em curso terminarem e suspender/verificar escritores privados e agendados; (5) pela rede privada/SSH autorizada, testar `GET /api/health/` no serviço: 200 apenas se banco e Redis estiverem acessíveis. Com `SECURE_SSL_REDIRECT=True`, um probe local HTTP pode receber 301; no shell privado, enviar `X-Forwarded-Proto: https` **somente se** `SIGEO_TRUST_PROXY_HTTPS=true` e a confiança nesse cabeçalho tiver sido verificada, ou usar um caminho privado HTTPS aprovado. Não tratar 301 como health aprovado. Se a borda devolver 503 nessa rota pública, isso é **esperado**, não indisponibilidade da aplicação. Se faltar acesso privado seguro para o probe ou algum escritor não puder ser pausado, parar.

**Após publicar o backend 2.0:** ativar `SIGEO_MAINTENANCE_MODE=true` **na implantação controlada**, mantendo a borda fechada; conferir 503 em login, Admin e APIs pela rede privada e 200 no health privado. Confirmar que instâncias antigas saíram de serviço. Para reabrir, manter a borda fechada enquanto `SIGEO_MAINTENANCE_MODE=false` é implantado de forma controlada; confirmar todas as instâncias novas, health privado 200 e resposta normal para pedido inválido de login (sem autenticar conta real). Só então retirar a manutenção de borda e verificar health público 200, CORS e fluxos aprovados. Uma resposta mista 503/normal entre instâncias é critério de parada. Nunca retirar a borda antes da convergência.

### Verificações concretas de infraestrutura

- **TLS/proxy:** com a borda aberta em uma etapa autorizada, inspecionar certificado válido e cadeia no domínio API/SPA, resposta HTTP→HTTPS sem loop, `SECURE_SSL_REDIRECT`, cookies `Secure` do Admin e CORS somente para a origem Vercel esperada. Comparar a configuração efetiva `SIGEO_TRUST_PROXY_HTTPS` e `RATE_LIMIT_TRUSTED_PROXY_HOPS` à topologia Render comprovada; confirmar que não há acesso público direto ao Gunicorn que aceite `X-Forwarded-Proto` ou `X-Forwarded-For` forjado. HSTS começa em 0 e só aumenta após teste do domínio real. Registrar status/headers sem tokens ou cookies. Durante o Maintenance Mode, o 503 público impede avaliar esses itens pela resposta Django; usar evidência anterior ou esperar a reabertura controlada.
- **Redis:** confirmar instância privada, TLS/autenticação quando aplicável e separação de ambientes sem exibir `REDIS_URL`; verificar `PING` no processo Render com a URL já injetada, health privado 200 e leitura/gravação de uma chave de probe curta e sem dados pessoais em `ratelimit` por duas instâncias, com TTL e sem alterar limites. Falha de Redis, divergência entre instâncias ou health 503 impede reabertura. A blacklist JWT permanece no PostgreSQL.
- **Banco:** identificar projeto, branch, endpoint e `neondb` por canal administrativo e conexão; conferir TLS, PostGIS, migrations e transações abertas antes/depois. Nenhum probe deve exibir registros pessoais ou URL de conexão. O health faz `SELECT 1` e leitura do cache; ele não certifica, sozinho, schema, capacidade nem ausência de gravações.

### Controle manual dos deploys

No Render, a [opção `Auto-Deploy: Off` e o deploy manual de SHA específico](https://render.com/docs/deploys) devem ser conferidos no serviço real e no histórico de deploy; deploy por API/CLI não necessariamente desativa Auto-Deploy. Verificar também jobs em espera e política de deploys sobrepostos. Na Vercel, conferir em **Settings → Environments → Production → Branch Tracking** que `Auto-assign Custom Production Domains` está desativado para manter o build em estágio; [promover manualmente](https://vercel.com/docs/deployments/promoting-a-deployment) somente o deployment cujo SHA e `VITE_API_URL` foram revisados. Confirmar no painel o domínio realmente atribuído após promoção. Nenhuma dessas configurações reais foi consultada nesta etapa.
Verificar também qualquer alias público `vercel.app` ou domínio não coberto pelo controle de atribuição de domínios personalizados. Se o commit puder chegar a um endereço de produção antes da promoção aprovada, **NO-GO** até existir um bloqueio de publicação demonstrado.

### Mudança de esquema e coexistência de versões

Estado esperado da origem: `events.0009`, `users.0003`. Alvos próprios: `events.0010` e `users.0004`, `0005`, `0006`, `0007`; `users.0006` depende de `events.0010`. A aplicação `rest_framework_simplejwt.token_blacklist` possui migrations próprias e deve estar no plano completo antes do logout 2.0. Registrar **todas** as migrations planejadas; não supor que o total será exatamente cinco operações Django.

As novas tabelas/colunas com defaults são predominantemente aditivas, mas `users.0005` troca a constraint condicional de pedidos abertos e `users.0007` a troca novamente para incluir `autorizada`; há mudanças de escolhas/status e de permissão. Isso requer verificação de dados legados e locks/tempo de aplicação. A versão antiga desconhece os novos estados, contratos e a semântica de sessão JWT; a versão nova exige colunas/tabelas ainda inexistentes antes do `migrate`. Portanto **não servir as versões antiga e nova com gravações simultâneas**, nem expor frontend 2.0 antes do backend 2.0. Manter o bloqueio de escritas e, se necessário, da aplicação inteira entre migrations e validação conjunta. Se não houver pausa operacional eficaz, interromper e redesenhar a janela.

## 4. Comandos previstos — exemplos, não executar antecipadamente

As credenciais ficam no gerenciador de segredos e fora do shell history, repositório e relatórios. `<...>` são placeholders; o operador não deve colar uma URL completa com senha em comando registrado. Usar ferramenta aprovada com acesso ao banco/serviço e imagem **do SHA fixado**. Antes de qualquer comando com escrita, conferir projeto, branch, endpoint, banco, SHA e modo do serviço por dois operadores. Não reutilizar a `DATABASE_URL` do Render para backups sem validar seu destino.

```text
# Terminal de leitura, conexão preparada fora do repositório e identificada por serviço seguro.
git branch --show-current
git rev-parse HEAD
git status --short
git diff --check main...HEAD
pg_dump --version
pg_restore --version
psql "service=<producao-somente-leitura>" -X -v ON_ERROR_STOP=1 -c "SELECT current_database(), current_setting('transaction_read_only'), (SELECT extversion FROM pg_extension WHERE extname='postgis');"
pg_dump -Fc --file="<caminho-protegido-fora-do-git>/<arquivo>.dump" "service=<producao-somente-leitura>"
sha256sum "<caminho-protegido-fora-do-git>/<arquivo>.dump"
pg_restore --list "<caminho-protegido-fora-do-git>/<arquivo>.dump" > "<caminho-protegido-fora-do-git>/<arquivo>.toc"

# Com o bloqueio de borda ativo: os três probes públicos devem retornar 503.
curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' 'https://<api-publica>/api/health/'
curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' --request POST --header 'Content-Type: application/json' --data '{}' 'https://<api-publica>/api/users/login/'
curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' --request POST 'https://<api-publica>/admin/login/'
# Repetir contra o endereço onrender.com do mesmo serviço; não usar credenciais.
# No shell privado e somente após validar SIGEO_TRUST_PROXY_HTTPS e o proxy:
curl --silent --show-error --header 'X-Forwarded-Proto: https' 'http://127.0.0.1:<PORT>/api/health/'
# PING sem imprimir REDIS_URL, executado apenas no processo autorizado do Render:
python manage.py shell -c "from django.conf import settings; import redis; print(redis.Redis.from_url(settings.REDIS_URL).ping())"

# Executar somente após autorização da janela, no código/imagem 2.0 e no alvo conferido.
python manage.py showmigrations --plan
python manage.py migrate --plan
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py showmigrations --plan
python manage.py check
```

O nome `<producao-somente-leitura>` designa uma configuração de conexão que força sessão de leitura e TLS; na verificação anterior havia somente o papel `neondb_owner`, portanto **não presumir a existência de role dedicada de leitura**. Confirmar o modo somente leitura na sessão do dump. Os comandos Django acima são instruções futuras para um processo controlado com `SIGEO_ENV=production`, secrets injetados de forma segura e conexão explicitamente conferida. Não usar `--fake`, `--clean`, `--create` nem migrar no startup do Gunicorn. Registrar saída sem segredos; interromper se `migrate --plan` divergir da cadeia aprovada.

## 5. Ordem da janela de publicação

| Etapa | Ação e evidência | Responsável / parada |
| --- | --- | --- |
| 0 | Registrar ticket, aprovações, SHA de PR/imagem/build, releases atuais, estado do Auto-Deploy, domínios, responsáveis e horários. Confirmar plano de comunicação e retorno. | Release manager. Parar se qualquer aprovação obrigatória faltar. |
| 1 | Conferir ambiente real por canal administrativo: projeto Neon `SIGEO-PS`, branch `production`, banco `neondb`, endpoint/host versus homologação e restauração; Render/Vercel corretos; PostGIS; `showmigrations` e `migrate --plan` em código 2.0 **sem aplicar**. Registrar contagens agregadas e checks de integridade, sem exibir dados pessoais. | DBA + DevOps em dupla. Parar em identidade ambígua, drift de esquema ou plano inesperado. |
| 2 | Executar a sequência de ativação e prova da seção 3: bloqueio de borda antes da troca de código, 503 público em API/Admin, health 200 privado, requisições em curso encerradas e todos os escritores externos suspensos. Manter Auto-Deploy desativado e impedir concorrência de deploys. | Operações. Parar se a pausa não for comprovável. |
| 3 | Fazer backup customizado **atualizado**, guardar fora do Git com ACL restrita, registrar horário UTC/local, tamanho e SHA-256, conferir TOC, testar restauração em banco Neon isolado compatível e comparar estrutura, migrations, contagens e assinaturas. Marcar o último ponto de recuperação e a janela máxima de perda de dados aceita. Preservar também o backup e as branches anteriores. | DBA. Parar se arquivo, checksum, restauração ou comparação falhar. |
| 4 | Confirmar novamente SHA do migrador e destino. Executar `migrate --noinput` **uma vez** no código 2.0, com operador observando logs e plano. Conferir `showmigrations`/`check`, constraints, tabelas, índices e permissões esperados. | DBA + líder técnico. Parar imediatamente em erro; não repetir às cegas ou aplicar `--fake`. |
| 5 | Publicar manualmente a imagem backend do SHA aprovado no Render, com `SIGEO_MAINTENANCE_MODE=true`, sem migrations no build/start. Aguardar instâncias antigas saírem de serviço; validar 503 privado para rotas de aplicação, `/api/health/` privado 200, estáticos do admin após reabertura, banco, Redis, logs e erros. | DevOps. Manter borda fechada se falhar. |
| 6 | Publicar manualmente o build frontend do mesmo release no Vercel, com `VITE_API_URL` terminada em `/api`; conferir CORS, navegação SPA e compatibilidade com backend. | DevOps + frontend. Manter manutenção se falhar. |
| 7 | Com borda ainda fechada, implantar `SIGEO_MAINTENANCE_MODE=false`, confirmar convergência das instâncias e health privado. Pela rede privada, executar smoke técnico de leitura e respostas controladas sem dados reais de teste; se não houver acesso privado seguro, registrar a limitação e manter a borda fechada até decisão do release manager. | DevOps + QA. Parar em resposta mista entre instâncias ou erro crítico. |
| 8 | Retirar o bloqueio de borda somente com aceite prévio, conferir health público, TLS/CORS e smoke funcional em contas **existentes e autorizadas**. Para ações de escrita, usar somente caso operacional previamente aprovado, com efeito registrado e reversível por fluxo normal; sem esse caso, registrar a lacuna. Se houver falha, reativar imediatamente a borda. Registrar métricas, plantão e decisão sobre Auto-Deploy (não reativar por inércia). | Release manager + operações + produto. |

### Smoke tests e aceite

- `GET /api/health/` = 200 de forma estável; 503 é falha de banco/Redis até diagnóstico. Conferir HTTPS sem loop, certificado e headers esperados; HSTS somente após validar domínio/proxy, com elevação gradual.
- Abrir frontend final em desktop e móvel; recarga de rota interna da SPA; sem falhas de console/rede, CORS ou conteúdo misto.
- Login, refresh e logout com conta autorizada; verificar perfil correto e bloqueio de rotas administrativas para conta sem permissão. Não inspecionar tokens em logs.
- Listar projetos, filtros, detalhe e mapa; observar chamadas Nominatim/tile sem tráfego excessivo. Inscrição, cancelamento, lista de espera e avaliação apenas com caso de negócio previamente aprovado; conferir consistência de vagas e efeitos. Sem caso autorizado, documentar que a validação de escrita em produção ficou pendente.
- Conferir recomendações e chatbot com usuário autorizado apenas se uso de Gemini e tratamento de dados estiverem aprovados; fallback e 429/503 conforme critérios definidos, sem gerar carga excessiva.
- Confirmar que ações administrativas de autorização/execução de encerramento permanecem bloqueadas enquanto MFA, comunicação e base jurídica estiverem pendentes. Não desativar contas para smoke test.
- Aceite: nenhuma falha crítica nos fluxos liberados, migrations/health confirmados, latência e taxa de erro dentro dos limites previamente fixados, logs sem segredos, aprovação registrada por QA/produto/DevOps/DBA. Não inventar limiares depois do incidente.

## 6. Recuperação por ponto de falha

| Momento | Ação controlada | Limite |
| --- | --- | --- |
| Antes das migrations | Não publicar. Manter versão anterior, diagnosticar; remover manutenção somente após confirmar esquema e saúde originais. Backup permanece guardado. | Nenhuma restauração necessária se não houve mudança. |
| Durante migrations | Parar a janela e manter escritas pausadas. Registrar erro, `showmigrations`, estado de constraints e logs; avaliar se a migration foi revertida transacionalmente. Corrigir/continuar **somente** com plano específico aprovado por DBA e líder técnico. | Não executar rollback automático nem `--fake`; nunca restaurar sobre produção sem análise. |
| Backend falha após migrations | Manter manutenção. Diagnosticar configuração, Redis, imagem e banco; corrigir ou implantar nova revisão compatível com o esquema migrado. Voltar ao backend antigo **somente** após prova explícita de compatibilidade, que hoje não está demonstrada. | Não pressupor que schema 2.0 aceita writes da aplicação antiga. |
| Frontend falha | Manter manutenção ou servir build anterior apenas se testado contra backend 2.0; preferir corrigir/republicar build do SHA aprovado. | Frontend antigo com API nova requer smoke específico; frontend novo com API antiga não é estratégia de recuperação. |
| Erro após reabertura | Reativar pausa de escritas, registrar horário e escopo das mudanças posteriores ao backup, preservar logs e avaliar correção progressiva versus recuperação em nova branch/banco isolado. Elaborar reconciliação de inscrições, avaliações e contas antes de qualquer troca de banco. | Restaurar snapshot anterior pode descartar gravações válidas posteriores. Nenhuma troca/restauração de produção é automática. |

O backup e as branches `homologacao-sigeo-v2` e `restore-production-backup-20261212-0233` permanecem preservados até decisão humana após estabilização. Se restauração de produção vier a ser necessária, abrir incidente, calcular perda potencial de dados, obter aprovações de DBA, produto, segurança e responsável pelo incidente, restaurar **primeiro em destino isolado** e ensaiar a reconciliação. Proibir exclusão de branches e backups como parte automática do rollback.

## 7. Observação e encerramento

Durante a janela e período inicial de observação definido no ticket, acompanhar: disponibilidade e tempo do `/api/health/`; 5xx/4xx anômalos e latência no Render; erros de conexão/locks no Neon; disponibilidade e recusas do Redis; 429 de rate limiting por endpoint; falhas de login/refresh/logout; erros de inscrição e divergência de vagas; erros do build e navegador Vercel; chamadas externas Nominatim/Gemini e seus fallbacks. Definir antes da janela quem recebe alertas, canal de incidente, frequência de revisão, limiares e prazo de plantão. Não inserir payloads pessoais, JWTs ou URLs com credenciais nos registros.

Encerrar a janela somente com evidências anexadas: SHA e versões efetivamente publicados, migrations completas, backup novo e restauração conferida, checks/health, smoke, métricas, decisão sobre funcionalidades bloqueadas, aprovações e horário de reabertura. A publicação permanece **NO-GO** enquanto os bloqueios jurídicos e operacionais da seção 2 não forem resolvidos formalmente.

## 8. Demonstração acadêmica de 16/12/2026 — etapa separada

A carga de demonstração é **posterior** à atualização coordenada do esquema, backend e frontend; não integra o comando de migrations nem o startup do Render. Usar `preparar_demo_producao`, que reaproveita as especificações dos 16 eventos do comando local `preparar_demo_apresentacao`, mas possui proteção independente para `SIGEO-PS` / `production` / `neondb`. A carga não está autorizada por este runbook. Preservar os registros antigos e os bloqueios administrativos/jurídicos acima.

Antes de qualquer gravação demonstrativa, o release manager e o DBA devem registrar nova aprovação específica e conferir: SHA do backend 2.0 publicado, `/api/health/` 200, cinco migrations próprias aplicadas, Redis íntegro, backup atualizado e ponto de recuperação, projeto/branch/endpoint do Neon por canal administrativo, e ausência de colisões dos nomes de conta reservados. O operador deve preparar uma pasta privada fora do repositório para o arquivo de credenciais (`%LOCALAPPDATA%\SIGEO-Backups\demo-16dez-production-private\demo-16dez-credentials.json` no Windows), com permissões restritas ao operador. O segredo `NEON_API_KEY` é usado pelo comando apenas para consultas GET de identidade e não deve aparecer em comandos, logs ou relatórios.

Com `SIGEO_ENV=production`, `DEBUG=False`, conexão TLS **direta** ao endpoint aprovado com `sslmode=verify-full` e código do SHA liberado, executar primeiro `python manage.py preparar_demo_producao` (dry-run). Conferir destino e plano impresso. Somente depois da aprovação específica, executar `python manage.py preparar_demo_producao --apply --confirm-production-demo "APLICAR DEMO SIGEO 16DEZ EM PRODUCTION/NEONDB"`. A segunda chamada é uma **instrução futura**, não uma autorização atual. Não usar `preparar_demo_apresentacao --apply` no Neon; esse comando aceita somente o banco de teste local.

Após uma carga autorizada, conferir por consultas agregadas e contas demonstrativas: quatro usuários sem privilégios administrativos, 16 eventos identificados persistentemente, oito por organizador e duas por categoria, duas preferências, dez inscrições (oito confirmadas, uma pendente e uma cancelada), duas avaliações fictícias, recomendações elegíveis para ambos os participantes e ausência de eventos passados/cancelados nelas. Verificar que o arquivo de credenciais foi gravado fora do Git sem revelar senhas. Testar os logins apenas com procedimento aprovado, sem usar contas reais para a demonstração. Registrar o número de registros preexistentes antes/depois para comprovar preservação. A execução repetida deve manter os mesmos registros e estados.
