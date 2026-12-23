# Desenvolvimento SIGEO-PS

Use a pasta original e a branch de trabalho. Não versione `.env`, senhas, dumps, arquivos privados ou ambientes virtuais. Copie apenas os exemplos de configuração e configure os valores localmente. Dependências permanecem em `back/requirements.txt` e `front_end/package-lock.json`.

## Execução local

O ambiente híbrido pode executar Django pelo Windows e PostGIS/Redis no Docker, ou usar os serviços do `compose.yaml`. Para desenvolvimento: `docker compose up -d db redis` e `python manage.py runserver` em `back/`, com ambiente local configurado. Frontend: `npm ci` e `npm run dev` em `front_end/`. O Compose completo também pode ser usado. Nunca use as configurações de produção para testes.

O serviço `test` do Compose reserva `sigeo_ps_test`, mas utiliza o cluster Docker de desenvolvimento. Para uma validação que não reutilize nenhum banco persistente, use recursos descartáveis como no roteiro abaixo. As portas diferem das portas normais de desenvolvimento; não pare serviços existentes para liberá-las.

## Suíte backend em recursos descartáveis

Exemplo PowerShell, da raiz. Senha abaixo é exclusivamente uma fixture local e não é credencial de produção. Use nomes e portas livres; se já existirem, pare e identifique o recurso em vez de reutilizá-lo.

```powershell
docker run --detach --rm --name sigeo-tests-db --publish 127.0.0.1:55432:5432 --env POSTGRES_DB=sigeo_ps_test --env POSTGRES_USER=sigeo_dev --env POSTGRES_PASSWORD=sigeo_isolated_test_only postgis/postgis:16-3.5
docker run --detach --rm --name sigeo-tests-redis --publish 127.0.0.1:56379:6379 redis:7.4-alpine
docker network create sigeo-tests-isolated
docker network connect --alias db sigeo-tests-isolated sigeo-tests-db
docker network connect --alias redis sigeo-tests-isolated sigeo-tests-redis
docker exec sigeo-tests-db pg_isready -U sigeo_dev -d sigeo_ps_test
docker build --tag sigeo-backend:tests --file back/Dockerfile back
```

Espere `pg_isready` indicar que aceita conexões. Execute o runner em contêiner usando os aliases internos. Isso mantém a porta 5432 esperada pelos comandos históricos de demonstração sem redirecionar para o banco de desenvolvimento.

```powershell
docker run --rm --network sigeo-tests-isolated --volume "${PWD}:/workspace" --workdir /workspace --env DJANGO_SETTINGS_MODULE=sigeo_core.test_settings --env SIGEO_TEST_DATABASE_URL=postgis://sigeo_dev:sigeo_isolated_test_only@db:5432/sigeo_ps_test --env SIGEO_ALLOW_DOCKER_TEST_DB=true --env REDIS_URL=redis://redis:6379/2 sigeo-backend:tests pytest --collect-only -q
```

Repita o mesmo prefixo substituindo `pytest --collect-only -q` por `pytest --create-db -q` para uma execução limpa. Para Django, use `--workdir /workspace/back` e o comando `python manage.py test tests --keepdb --noinput --settings=sigeo_core.test_settings`. A configuração de teste fixa o nome `sigeo_ps_test`, restringe hosts e isola prefixos de cache; `--create-db` só pode apontar para esses recursos descartáveis.

Para executar no Windows, defina temporariamente `DJANGO_SETTINGS_MODULE=sigeo_core.test_settings`, `SIGEO_TEST_DATABASE_URL=postgis://sigeo_dev:sigeo_isolated_test_only@127.0.0.1:55432/sigeo_ps_test` e `REDIS_URL=redis://127.0.0.1:56379/2`, e execute `back/.venv/Scripts/python.exe -m pytest`. Os testes de dois comandos históricos exigem a porta interna 5432, portanto a suíte completa deve preferir o runner Docker acima. Não flexibilize os guards desses comandos para acomodar portas de teste.

Ao concluir, pare somente os contêineres criados por esse roteiro (`docker stop sigeo-tests-db sigeo-tests-redis`); `--rm` remove os recursos descartáveis. Remova somente a rede `sigeo-tests-isolated` após os contêineres encerrarem. Não utilize `down -v` nem comandos que afetem volumes de desenvolvimento.

## Organização e convenções

Os testes estão em `back/tests/users`, `events`, `ai_integration` e `core`, com `__init__.py` para descoberta pelo pytest e Django. `test_settings.py` continua em `sigeo_core`: é configuração, não um teste de domínio. Novos arquivos devem começar com `test_` e ter nomes descritivos. Preserve testes transacionais de concorrência e migrations e restaure o estado do schema descartável no `finally` dos ensaios.

Use services para transações/casos de uso e selectors para consultas complexas. Views devem manter tradução HTTP, permissões e validação de entrada. Não adicione repositories genéricos para esconder o ORM. Atualize os mocks no ponto em que uma dependência é utilizada, mantendo todos os serviços externos simulados. Não mova modelos para outro app nem gere migrations durante uma refatoração de organização.

Verificações complementares (sempre com ambiente de teste configurado para o recurso descartável): `python manage.py check --settings=sigeo_core.test_settings`, `python manage.py makemigrations --check --dry-run --settings=sigeo_core.test_settings`, `python -m pip check`, `docker compose --profile test config --quiet` e `git diff --check`.

## Frontend

```powershell
cd front_end
npm test
npm run lint
$env:VITE_API_URL = 'https://sigeops.onrender.com/api'
npm run build
```

A URL do build é pública; gerar o bundle não executa deploy. Para testes de navegador com API local simulada, siga o roteiro de `tests/browser/application.cjs` e forneça Playwright externamente por `PLAYWRIGHT_MODULE`. Nenhuma dependência de navegador foi adicionada ao aplicativo.

## Comandos demonstrativos históricos e branch de segurança

- `popular_eventos` permanece desabilitado: seu tombstone impede que instruções antigas voltem a apagar dados. Não foi removido nem reativado.
- `preparar_demo_apresentacao` contém especificações importadas por `preparar_demo_producao`; não é código sem uso. As datas acadêmicas são históricas, e a recusa de eventos vencidos permanece ativa.
- `preparar_demo_sprint_2e1` e `preparar_homologacao_predeploy` continuam testados e restritos aos ambientes reservados; não foram executados contra bancos persistentes.
- A branch local `safety/sigeo-original-before-2-1-consolidation` contém alterações exclusivas de comandos e testes que não estão na main, incluindo comandos de renomeação de contas e verificações de TLS/migrations. Ela foi revisada apenas por leitura e permanece intacta. Nada foi restaurado automaticamente.
- O comando de produção da main ainda possui uma comparação histórica de migrations abreviadas; a versão corrigida está na branch de segurança. Este comando não foi reabilitado, corrigido ou executado nesta sprint e não deve ser tratado como pronto para uma nova carga. Sua revisão, caso necessária, exige escopo e autorização específicos.

## Documentação

[Arquitetura](../architecture/ARCHITECTURE.md), [runbook histórico](../deployment/RELEASE_SIGEO_2_0.md), [auditoria pré-merge](../audits/PREMERGE_AUDITORIA.md) e [homologação Sprint 5](../audits/SPRINT5_HOMOLOGACAO.md). As pendências jurídicas/operacionais desses registros não foram substituídas por uma aprovação técnica desta refatoração.
