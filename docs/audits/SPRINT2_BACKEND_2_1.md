# Sprint 2 — Arquitetura backend SIGEO-PS 2.1

## Estado e escopo

Pasta exclusiva: `C:/Users/enioj/Downloads/Projetos/SIGEO`. Branch `refactor/sigeo-ps-2.1-architecture`, HEAD `0c695a5ac6edb2b28627827fb58d66a627a821a4`. O working tree estava limpo ao iniciar e permanece com as mudanças desta sprint disponíveis para revisão, sem commit nem stage de mudanças de conteúdo. Há uma única worktree. A branch `safety/sigeo-original-before-2-1-consolidation` continua em `13faa4fd959051020004c85c8a9cd5b3941961dc`, sem alteração.

Não foram executados commit, push, merge, deploy ou operações em bancos persistentes. Os testes criaram dados e executaram as migrations históricas somente no contêiner descartável desta sprint. Nenhuma migration foi criada, editada ou removida; o schema dos modelos continua idêntico.

## Diagnóstico inicial

- Usuários já tinham uma camada de serviços de privacidade, mas os três arquivos de solicitações, preparação e execução ficavam diretamente no app. `views.py` reunia autenticação, perfil, preferências e privacidade.
- A exclusão direta de contas misturava coordenação HTTP, verificação de relações e transação. O hook DRF `perform_destroy` precisava continuar sob a mesma transação para preservar rollback e extensibilidade.
- Inscrições já utilizavam serviços transacionais com locks adequados; estes foram movidos sem reimplementar as regras. As views de eventos ainda concentravam agregações de impacto e consultas geográficas/de inscrições recebidas.
- `ai_integration/services.py` tinha 604 linhas com transporte Gemini, erros, prompts, sanitização e três casos de uso/fallbacks.
- Os testes ficavam distribuídos entre apps e core. Pytest coletava 319 testes, mas o DiscoverRunner padrão Django só descobria 7.
- `apps/impact` era registrado, porém seus quatro arquivos estavam vazios, sem modelos, migrations ou rotas incluídas. O endpoint efetivo de impacto já pertencia a events.
- Os documentos operacionais e auditorias ficavam na raiz. O relatório histórico da Sprint 1 estava em front_end.

## Estrutura e responsabilidades finais

Consulte a [arquitetura consolidada](../architecture/ARCHITECTURE.md) para a árvore completa e os fluxos. A solução continua sendo um monólito modular com serviços e ORM direto; nenhuma camada de repository, microsserviço ou framework novo foi introduzido.

| Responsabilidade | Destino |
|---|---|
| Adaptadores HTTP de usuários | `users/views/authentication.py`, `profile.py`, `preferences.py`, `privacy.py` |
| Exclusão direta protegida | `users/services/accounts.py`, mantendo locks, 409 e perform_destroy dentro do atomic |
| Máquina de estados, versão e auditoria | `users/services/privacy/requests.py` |
| Inventário, comunicação e preparação | `users/services/privacy/preparation.py` |
| Elegibilidade, autorização, execução e reativação | `users/services/privacy/execution.py` |
| Inscrições, cancelamento, vagas e espera | `events/services/enrollments.py`, com interface pública no pacote services |
| Filtro geográfico, inscrições recebidas e indicadores | `events/selectors.py`, sem mudar escopo/permissões/erros |
| Cliente/configuração/fechamento Gemini | `ai_integration/services/client.py` |
| Categorias de falha | `ai_integration/services/exceptions.py` |
| Chatbot, descrições e explicações | módulos próprios no mesmo pacote services |
| Todos os testes | `back/tests/{users,events,ai_integration,core}` |

JWT e `session_version`, as validações de senha sob lock, as atualizações parciais de preferências, os decorators transacionais de privacidade, a ordem de locks de inscrição, o preenchimento da espera e as invariantes dos models foram preservados. Os checks de autorização continuam em permissions e nos serviços já existentes. As pontuações e a elegibilidade determinísticas continuam independentes da IA.

## Comparação e validações

| Verificação | Antes | Depois |
|---|---|---|
| Pytest coletados | 319 | 324 |
| Pytest execução completa | 313 aprovados, 6 falhas | 324 aprovados, 0 falhas, 0 ignorados |
| Subtestes aprovados | 133 | 133 |
| Django DiscoverRunner padrão | 7 | 324 |
| Paridade de IDs pytest/Django | não existia | mesmos 324 IDs |
| Frontend completo | referência Sprint 1: 66 | 66 aprovados, sem falhas |
| Lint/build frontend | referência aprovada | aprovados |
| Django check | — | sem problemas |
| makemigrations --check --dry-run | — | No changes detected |
| pip check (Windows e imagem) | — | No broken requirements found |
| Docker Compose | — | configuração válida |
| Build Docker backend | — | imagem local sigeo-sprint2-backend:validation construída |
| git diff --check | — | aprovado |

Os 319 métodos originais e **todas as suas asserções** foram comparados por AST com HEAD e preservados. Cinco novos testes cobrem escopo de indicadores para admin sem staff, agregação global autorizada com pendentes, fechamento do cliente Gemini em sucesso e timeout, e recusa de demonstração vencida antes de escrever credenciais.

A baseline foi executada na porta local isolada 55432. Quatro falhas eram causadas pelas datas acadêmicas fixas, agora passadas. Os testes históricos passaram a congelar explicitamente o relógio em 13/12/2026; as datas dos comandos e suas recusas de planos vencidos não foram alteradas. Duas falhas adicionais eram de guard de comando, que exige porta 5432. O runner final usa o alias interno `db:5432` na rede descartável, sem flexibilizar guards nem conectar ao cluster de desenvolvimento.

A execução final teve 253 avisos de WhiteNoise porque o bind mount do runner não contém `back/staticfiles/`. A imagem em si executou `collectstatic` no build com sucesso. Esses avisos foram registrados, sem ocultar ou reduzir a suíte. A baseline Windows também apresentou um aviso de depreciação do SDK Google. Não há alegação de cobertura percentual ou de ganho de performance.

## Isolamento comprovado

Foram criados exclusivamente para esta sprint `sigeo-sprint2-postgis` e `sigeo-sprint2-redis`, com `--rm`, portas 127.0.0.1:55432/56379 e sem montagem de volumes de desenvolvimento. A rede `sigeo-sprint2-isolated` forneceu os aliases `db` e `redis` ao runner. O banco usado foi somente `sigeo_ps_test` desses recursos descartáveis; o runner final utilizou `--create-db`. Os dois serviços existentes `sigeo-ps-local-db-1` e `sigeo-ps-local-redis-1` não foram parados nem alterados. O procedimento de limpeza remove somente os recursos criados nesta sprint.

Os testes externos usam mocks. Nenhum endpoint Neon, Render ou Vercel foi acessado para operações de produção. O build frontend usou a URL pública da API como string de configuração, sem chamadas remotas. A imagem de validação local permanece disponível para revisão.

## Revisão da branch de segurança e comandos

A comparação da branch safety com a main encontrou sete arquivos backend exclusivos, incluindo novos comandos de renomeação de contas, reconhecimento dos novos usernames demo, testes e correções de guard TLS/migrations. Esses arquivos continuam preservados na branch safety e não foram restaurados nesta sprint.

- Os utilitários de TLS efetivo e comparação de migrations completas continuam úteis se houver novo trabalho explicitamente autorizado sobre comandos operacionais. Não foram necessários à refatoração.
- Os comandos de renomeação foram feitos para identidades e contagens específicas de uma operação já executada. Não são uma fundação genérica para contas; permanecem exclusivamente na branch de segurança.
- `popular_eventos` continua desabilitado para impedir reaplicação de uma rotina historicamente destrutiva. Seu arquivo não é código morto a ser removido indiscriminadamente.
- Os comandos demonstrativos e de homologação existentes continuam referenciados por testes ou importados entre si. Foram preservados; apenas seus imports de serviços foram atualizados.
- O guard da versão de produção na main ainda compara nomes abreviados de migrations. Esse problema conhecido não foi corrigido por restauração parcial de código antigo. Sua operação permanece fora do escopo e documentada como inadequada para reutilização sem revisão específica.

## Exclusões e dependências

Os quatro arquivos de `apps/impact` foram excluídos por estarem vazios e sem consumidores. Seu registro em INSTALLED_APPS foi retirado. Não havia modelos/permissões próprios ou dependências nas migrations, e a consulta em `django_content_type` do banco descartável confirmou zero entradas para esse app. Não foi feita qualquer limpeza de content types em bancos persistentes.

Os antigos módulos substituídos por pacotes e os testes/documentos movidos não representam remoção de funcionalidades. Nenhuma migration, documentação histórica, crédito acadêmico ou licença foi excluída. Nenhuma dependência foi adicionada, atualizada ou removida: o grafo de pacotes congelados inclui transitivas cujo uso não deve ser decidido apenas pela ausência de imports diretos.

## Inventário de movimentações e consolidações

| Origem | Destino / motivo |
|---|---|
| `PREMERGE_AUDITORIA.md` | `docs/audits/PREMERGE_AUDITORIA.md` |
| `RELEASE_SIGEO_2_0.md` | `docs/deployment/RELEASE_SIGEO_2_0.md` |
| `SPRINT5_HOMOLOGACAO.md` | `docs/audits/SPRINT5_HOMOLOGACAO.md` |
| `back/apps/ai_integration/services.py` | `back/apps/ai_integration/services/ (client, exceptions, chatbot, descriptions, explanations)` |
| `back/apps/ai_integration/test_chatbot.py` | `back/tests/ai_integration/test_chatbot.py` |
| `back/apps/ai_integration/test_recommendation_explanations.py` | `back/tests/ai_integration/test_recommendation_explanations.py` |
| `back/apps/ai_integration/test_safe_logs.py` | `back/tests/ai_integration/test_safe_logs.py` |
| `back/apps/ai_integration/tests.py` | `back/tests/ai_integration/test_description_suggestions.py` |
| `back/apps/events/services.py` | `back/apps/events/services/enrollments.py + interface pública __init__.py` |
| `back/apps/events/test_deletion_protection.py` | `back/tests/events/test_deletion_protection.py` |
| `back/apps/events/test_demo_apresentacao.py` | `back/tests/events/test_demo_apresentacao.py` |
| `back/apps/events/test_demo_producao.py` | `back/tests/events/test_demo_producao.py` |
| `back/apps/events/test_demo_sprint_2e1.py` | `back/tests/events/test_demo_sprint_2e1.py` |
| `back/apps/events/test_input_validation.py` | `back/tests/events/test_input_validation.py` |
| `back/apps/events/test_inscricoes.py` | `back/tests/events/test_inscricoes.py` |
| `back/apps/events/test_permissions.py` | `back/tests/events/test_permissions.py` |
| `back/apps/events/test_predeploy_demo.py` | `back/tests/events/test_predeploy_demo.py` |
| `back/apps/events/test_rate_limiting.py` | `back/tests/events/test_rate_limiting.py` |
| `back/apps/events/test_received_enrollments.py` | `back/tests/events/test_received_enrollments.py` |
| `back/apps/events/test_recommendations.py` | `back/tests/events/test_recommendations.py` |
| `back/apps/events/tests.py` | `back/tests/events/test_evaluations_and_impact.py` |
| `back/apps/impact/models.py` | `Excluído: arquivo vazio de app sem modelos, migrations ou uso` |
| `back/apps/impact/serializers.py` | `Excluído: arquivo vazio de app sem modelos, migrations ou uso` |
| `back/apps/impact/urls.py` | `Excluído: arquivo vazio de app sem modelos, migrations ou uso` |
| `back/apps/impact/views.py` | `Excluído: arquivo vazio de app sem modelos, migrations ou uso` |
| `back/apps/users/closure.py` | `back/apps/users/services/privacy/requests.py` |
| `back/apps/users/closure_execution.py` | `back/apps/users/services/privacy/execution.py` |
| `back/apps/users/closure_preparation.py` | `back/apps/users/services/privacy/preparation.py` |
| `back/apps/users/test_account_deletion.py` | `back/tests/users/test_account_deletion.py` |
| `back/apps/users/test_admin_privileges.py` | `back/tests/users/test_admin_privileges.py` |
| `back/apps/users/test_closure_execution.py` | `back/tests/users/test_closure_execution.py` |
| `back/apps/users/test_closure_migration.py` | `back/tests/users/test_closure_migration.py` |
| `back/apps/users/test_closure_preparation.py` | `back/tests/users/test_closure_preparation.py` |
| `back/apps/users/test_closure_requests.py` | `back/tests/users/test_closure_requests.py` |
| `back/apps/users/test_closure_review.py` | `back/tests/users/test_closure_review.py` |
| `back/apps/users/test_environment.py` | `back/tests/core/test_environment.py` |
| `back/apps/users/test_jwt_sessions.py` | `back/tests/users/test_jwt_sessions.py` |
| `back/apps/users/test_password_change.py` | `back/tests/users/test_password_change.py` |
| `back/apps/users/test_password_policy.py` | `back/tests/users/test_password_policy.py` |
| `back/apps/users/test_premerge_migration.py` | `back/tests/users/test_premerge_migration.py` |
| `back/apps/users/tests.py` | `back/tests/users/test_authentication_and_preferences.py` |
| `back/apps/users/views.py` | `back/apps/users/views/ (authentication, profile, preferences, privacy)` |
| `back/sigeo_core/test_health.py` | `back/tests/core/test_health.py` |
| `back/sigeo_core/test_maintenance.py` | `back/tests/core/test_maintenance.py` |
| `front_end/ARCHITECTURE_2_1.md` | `docs/architecture/FRONTEND_SPRINT1_2_1.md` |

## Arquivos novos e modificados

- `back/apps/ai_integration/services/__init__.py`
- `back/apps/ai_integration/services/chatbot.py`
- `back/apps/ai_integration/services/client.py`
- `back/apps/ai_integration/services/descriptions.py`
- `back/apps/ai_integration/services/exceptions.py`
- `back/apps/ai_integration/services/explanations.py`
- `back/apps/events/selectors.py`
- `back/apps/events/services/__init__.py`
- `back/apps/events/services/enrollments.py`
- `back/apps/users/services/__init__.py`
- `back/apps/users/services/accounts.py`
- `back/apps/users/services/privacy/__init__.py`
- `back/apps/users/services/privacy/execution.py`
- `back/apps/users/services/privacy/preparation.py`
- `back/apps/users/services/privacy/requests.py`
- `back/apps/users/views/__init__.py`
- `back/apps/users/views/authentication.py`
- `back/apps/users/views/preferences.py`
- `back/apps/users/views/privacy.py`
- `back/apps/users/views/profile.py`
- `back/tests/__init__.py`
- `back/tests/ai_integration/__init__.py`
- `back/tests/ai_integration/test_chatbot.py`
- `back/tests/ai_integration/test_client.py`
- `back/tests/ai_integration/test_description_suggestions.py`
- `back/tests/ai_integration/test_recommendation_explanations.py`
- `back/tests/ai_integration/test_safe_logs.py`
- `back/tests/core/__init__.py`
- `back/tests/core/test_environment.py`
- `back/tests/core/test_health.py`
- `back/tests/core/test_maintenance.py`
- `back/tests/events/__init__.py`
- `back/tests/events/test_deletion_protection.py`
- `back/tests/events/test_demo_apresentacao.py`
- `back/tests/events/test_demo_producao.py`
- `back/tests/events/test_demo_sprint_2e1.py`
- `back/tests/events/test_evaluations_and_impact.py`
- `back/tests/events/test_input_validation.py`
- `back/tests/events/test_inscricoes.py`
- `back/tests/events/test_permissions.py`
- `back/tests/events/test_predeploy_demo.py`
- `back/tests/events/test_rate_limiting.py`
- `back/tests/events/test_received_enrollments.py`
- `back/tests/events/test_recommendations.py`
- `back/tests/events/test_selectors.py`
- `back/tests/users/__init__.py`
- `back/tests/users/test_account_deletion.py`
- `back/tests/users/test_admin_privileges.py`
- `back/tests/users/test_authentication_and_preferences.py`
- `back/tests/users/test_closure_execution.py`
- `back/tests/users/test_closure_migration.py`
- `back/tests/users/test_closure_preparation.py`
- `back/tests/users/test_closure_requests.py`
- `back/tests/users/test_closure_review.py`
- `back/tests/users/test_jwt_sessions.py`
- `back/tests/users/test_password_change.py`
- `back/tests/users/test_password_policy.py`
- `back/tests/users/test_premerge_migration.py`
- `docs/architecture/ARCHITECTURE.md`
- `docs/architecture/FRONTEND_SPRINT1_2_1.md`
- `docs/audits/PREMERGE_AUDITORIA.md`
- `docs/audits/SPRINT5_HOMOLOGACAO.md`
- `docs/deployment/RELEASE_SIGEO_2_0.md`
- `docs/development/DEVELOPMENT.md`
- `docs/audits/SPRINT2_BACKEND_2_1.md` — este relatório.

Modificados na posição original: `README.md`, `pytest.ini`, `back/sigeo_core/settings.py` (somente remoção do app vazio), `back/apps/users/admin_views.py` e `serializers.py` (imports de privacidade), `back/apps/events/views.py`, `serializers.py` e os quatro comandos que importam inscrições (imports atualizados). Nenhum frontend JSX/JS/CSS, contrato de URL, model ou lockfile foi alterado.

## Documentação e pendências para a Sprint 3

A documentação atual está em `docs/architecture/ARCHITECTURE.md` e `docs/development/DEVELOPMENT.md`. Runbook e auditorias foram movidos para deployment/audits; links Markdown locais foram verificados sem destinos quebrados. O relatório frontend histórico foi preservado como `docs/architecture/FRONTEND_SPRINT1_2_1.md`. README e LICENSE permanecem na raiz. Os bloqueios jurídicos e operacionais dos documentos históricos continuam vigentes.

Pendências, sem execução automática:

1. Planejar E2E HTTP conjunto de frontend/backend em recursos descartáveis; esta sprint usa mocks externos e não valida produção.
2. Caso os comandos demonstrativos voltem a ser necessários, revisar especificamente suas datas e guards com a branch de segurança, sem restauração automática ou execução em produção.
3. Tratar avisos de staticfiles do runner de teste e avaliar a depreciação do SDK quando houver um escopo de dependências; o build de imagem já coleta estáticos corretamente.
4. Preservar testes de concorrência e de rollback em futuras extrações de serviços; evitar mudanças de schema numa refatoração organizacional.

Nenhuma etapa da Sprint 3 foi iniciada. Logs completos de validação estão em `%TEMP%/sigeo-sprint2-validation/`, fora do controle de versão e sem credenciais de produção.


**Encerramento dos recursos descartáveis:** após o Docker voltar a responder, foi confirmado que os contêineres `sigeo-sprint2-postgis` e `sigeo-sprint2-redis` já não existiam. A rede descartável `sigeo-sprint2-isolated` estava vazia e foi removida. Os serviços `sigeo-ps-local-db-1` e `sigeo-ps-local-redis-1` permaneceram ativos e saudáveis.
