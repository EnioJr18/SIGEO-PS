# SIGEO-PS - Sistema de Informação Geográfica de Projetos Sociais

![Python](https://img.shields.io/badge/Python-3.14+-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.0-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/Django_REST_Framework-API-red)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC?logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2FPostGIS-Geospatial-4169E1?logo=postgresql&logoColor=white)
![JWT](https://img.shields.io/badge/Auth-JWT-black)
![IA](https://img.shields.io/badge/IA-Gemini-8E75B2)

O **SIGEO-PS** é uma plataforma web para conectar organizadores, participantes e projetos sociais usando geolocalização, inscrições, avaliação de eventos, dashboard de impacto social e recursos de inteligência artificial, incluindo explicações em linguagem natural para compatibilidades calculadas pelo backend.

O sistema permite cadastrar projetos/eventos sociais, localizar iniciativas em mapa, usar autocomplete de endereço com geocoding gratuito via OpenStreetMap/Nominatim, participar de projetos, acompanhar inscrições, avaliar eventos realizados e visualizar indicadores reais de impacto social. A IA está presente no chatbot e também no cadastro de evento, ajudando o organizador a sugerir ou melhorar a descrição do projeto.

Este repositório reúne **backend Django/DRF** e **frontend React/Tailwind CSS** no mesmo projeto. A aplicação foi desenvolvida como projeto acadêmico/portfólio, com funcionalidades principais implementadas e espaço claro para evolução técnica.

## Sumário

- [Sobre o projeto](#sobre-o-projeto)
- [Funcionalidades](#funcionalidades)
- [Tecnologias utilizadas](#tecnologias-utilizadas)
- [Arquitetura geral](#arquitetura-geral)
- [Estrutura de pastas](#estrutura-de-pastas)
- [Como rodar o backend](#como-rodar-o-backend)
- [Ambiente local com Docker](#ambiente-local-com-docker)
- [Como rodar o frontend](#como-rodar-o-frontend)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Rotas principais da API](#rotas-principais-da-api)
- [Preferências dos participantes](#preferências-dos-participantes)
- [Recomendações determinísticas](#recomendações-determinísticas)
- [Explicações de recomendações com Gemini](#explicações-de-recomendações-com-gemini)
- [Geocoding e mapa](#geocoding-e-mapa)
- [Avaliação de eventos](#avaliação-de-eventos)
- [Impacto Social](#impacto-social)
- [IA e Chatbot](#ia-e-chatbot)
- [Interface e UX](#interface-e-ux)
- [Validações úteis](#validações-úteis)
- [Status do projeto](#status-do-projeto)
- [Próximas melhorias](#próximas-melhorias)
- [Licença](#licença)
- [Contribuição](#-contribuição)
- [Autores](#-autores)

## Sobre o projeto

Projetos sociais muitas vezes enfrentam dificuldades para divulgar ações, alcançar participantes próximos e centralizar informações de inscrição, localização e acompanhamento. Ao mesmo tempo, pessoas interessadas em voluntariado nem sempre encontram facilmente iniciativas ativas perto de onde vivem.

O SIGEO-PS propõe uma solução web para:

- cadastrar e divulgar projetos sociais;
- localizar iniciativas em mapa interativo;
- permitir inscrição e cancelamento por participantes;
- exibir detalhes do projeto, incluindo link de comprovação quando informado;
- oferecer painéis separados para organizadores e participantes;
- registrar avaliações de eventos;
- exibir métricas reais de impacto social;
- apoiar usuários e organizadores com IA;
- facilitar o cadastro de local usando geocoding gratuito com Nominatim/OpenStreetMap.

## Funcionalidades

### Participante

- Criar conta e fazer login.
- Visualizar projetos sociais disponíveis.
- Buscar projetos por texto e filtrar por categoria.
- Explorar projetos em mapa com geolocalização.
- Ver detalhes de cada projeto.
- Acessar link de comprovação quando o organizador informar esse dado.
- Inscrever-se em projetos.
- Cancelar inscrição.
- Acompanhar agenda e histórico no painel do participante.
- Avaliar eventos com nota e comentário opcional.
- Editar dados básicos do perfil.
- Usar o chatbot/IA para tirar dúvidas sobre voluntariado e uso da plataforma.

### Organizador

- Criar projetos sociais.
- Usar IA para sugerir ou melhorar a descrição do projeto no cadastro.
- Cadastrar o local do projeto com autocomplete/geocoding, sem digitar coordenadas manualmente.
- Editar projetos cadastrados.
- Excluir projetos cadastrados.
- Visualizar painel de gestão.
- Acompanhar eventos criados.
- Ver lista de participantes inscritos por projeto.

### Sistema

- Autenticação com JWT.
- API REST com Django REST Framework.
- Banco PostgreSQL com suporte geográfico via PostGIS.
- Mapa interativo com Leaflet/React Leaflet.
- Geocoding via backend usando Nominatim/OpenStreetMap.
- Dashboard de Impacto Social com dados reais.
- Avaliações de eventos.
- Integração com Gemini usando `google-genai`.
- Fallback local para sugestão de descrição quando a IA externa estiver sem quota, indisponível ou retornar resposta inválida.
- Componentes visuais reutilizáveis no frontend.
- Modais visuais de confirmação para ações críticas, substituindo `alert()`/`confirm()` nativos.
- Tratamento amigável de erros e estados de carregamento/vazio.

## Tecnologias utilizadas

### Backend

- Python
- Django
- Django REST Framework
- Django Filter
- Simple JWT
- PostgreSQL
- PostGIS / GeoDjango
- django-environ
- django-cors-headers
- WhiteNoise
- google-genai

### Frontend

- React
- Vite
- Tailwind CSS
- React Router
- Leaflet / React Leaflet
- lucide-react

### IA

- Gemini
- SDK `google-genai`
- Chatbot via `POST /api/ai/chat/`
- Sugestão de descrição via `POST /api/ai/sugerir-descricao-evento/`
- Explicação de compatibilidade via `POST /api/ai/explicar-recomendacao/`
- Configuração por variáveis de ambiente: `GEMINI_API_KEY` e `GEMINI_MODEL`
- Fallback local para manter a experiência quando o serviço externo estiver indisponível

## Arquitetura geral

O frontend React consome a API REST do backend Django. O backend concentra as regras de usuários, projetos sociais, inscrições, avaliações, impacto social, geocoding e integração com IA. O PostgreSQL/PostGIS armazena os dados relacionais e geográficos, incluindo a localização dos projetos no mapa.

Fluxo simplificado:

```txt
Usuário
  -> Frontend React + Tailwind
  -> API REST Django/DRF
  -> PostgreSQL/PostGIS
  -> Nominatim/OpenStreetMap, quando busca endereços
  -> Gemini, quando recursos de IA são usados
```

## Estrutura de pastas

Estrutura resumida do repositório:

```txt
sigeo_backend/
|-- back/
|   |-- apps/
|   |   |-- ai_integration/
|   |   |   |-- serializers.py
|   |   |   |-- services.py
|   |   |   |-- urls.py
|   |   |   `-- views.py
|   |   |-- events/
|   |   |   |-- migrations/
|   |   |   |-- models.py
|   |   |   |-- serializers.py
|   |   |   |-- urls.py
|   |   |   `-- views.py
|   |   |-- impact/
|   |   `-- users/
|   |       |-- models.py
|   |       |-- serializers.py
|   |       |-- urls.py
|   |       `-- views.py
|   |-- sigeo_core/
|   |   |-- settings.py
|   |   |-- urls.py
|   |   |-- asgi.py
|   |   `-- wsgi.py
|   |-- manage.py
|   `-- requirements.txt
|-- front_end/
|   |-- public/
|   |-- src/
|   |   |-- components/
|   |   |   |-- events/
|   |   |   |   `-- EventCard.jsx
|   |   |   `-- ui/
|   |   |       |-- Button.jsx
|   |   |       |-- ConfirmDialog.jsx
|   |   |       |-- EmptyState.jsx
|   |   |       |-- Input.jsx
|   |   |       `-- LoadingState.jsx
|   |   |-- pages/
|   |   |-- utils/
|   |   |-- api.js
|   |   |-- App.jsx
|   |   |-- Chatbot.jsx
|   |   `-- EventMap.jsx
|   |-- package.json
|   `-- vite.config.js
|-- README.md
`-- LICENSE
```

## Como rodar o backend

Comandos para Windows/PowerShell:

```powershell
cd back
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python manage.py check
```

Ao iniciar o Django conforme o modo híbrido abaixo, o backend fica disponível em:

```txt
http://127.0.0.1:8000
```

Os parâmetros de execução estão no modo híbrido abaixo. O modo de desenvolvimento recusa URLs de banco remoto.

### Modo híbrido: Django no Windows e serviços de dados no Docker

Para executar o Django pelo ambiente virtual do Windows usando somente o PostGIS e o Redis locais do Compose, inicie esses dois serviços na raiz do repositório:

```powershell
docker compose up -d db redis
```

Se o backend do Compose já estiver ocupando a porta 8000, pare somente esse serviço antes de iniciar o backend Windows:

```powershell
docker compose stop backend
```

No PowerShell, configure as conexões locais nesta sessão e inicie o Django:

```powershell
cd back
$env:SIGEO_ENV = "development"
$env:DATABASE_URL = "postgis://sigeo_dev:sigeo_local_dev_only@127.0.0.1:5432/sigeo_ps"
$env:REDIS_URL = "redis://127.0.0.1:6379/0"
.\.venv\Scripts\Activate.ps1
python manage.py runserver 127.0.0.1:8000
```

Esses valores substituem as URLs do `.env` apenas nesta sessão. Se o seu `back/.env` ainda aponta para Neon, remova manualmente a entrada `DATABASE_URL` ou substitua-a pela conexão local. Use `back/.env.example` como referência e mantenha os segredos no arquivo ignorado. Em outro terminal, execute `npm run dev -- --port 5174` para usar `http://localhost:5174`. As origens locais 5173 e 5174 estão autorizadas no Django.

Para voltar ao backend em Docker, encerre o `runserver` Windows e execute `docker compose up -d backend`.

## Ambiente local com Docker

Requisitos: Docker Desktop com Docker Compose. Na raiz do repositório, inicie o PostGIS, o backend e o frontend:

```powershell
docker compose up --build -d
docker compose ps
```

O backend fica em `http://localhost:8000` e o frontend em `http://localhost:5173`. Consulte os logs com:

```powershell
docker compose logs -f
```

As migrations não são executadas automaticamente. Quando necessário, execute-as manualmente e crie um superusuário com:

```powershell
docker compose exec backend python manage.py check
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

Execute a suíte isolada no banco de testes dedicado com:

```powershell
docker compose --profile test run --rm test
```

Encerre os serviços com `docker compose down`. Os dados do PostgreSQL permanecem no volume nomeado `postgres_data` e serão reutilizados na próxima inicialização. Remover esse volume apaga os dados do banco e é uma operação destrutiva; não faz parte do encerramento normal.

### Redis e limites de requisições

O Compose também inicia `redis:7.4-alpine`, sem volume persistente e com a porta do host restrita a `127.0.0.1:6379` para o modo híbrido. Dentro do Docker, o backend usa `REDIS_URL=redis://redis:6379/0`; o serviço de testes usa a base Redis `2` e prefixos próprios. Os aliases `default`, `ratelimit` e `geocoding` separam cache geral, contadores e resultados de endereços.

As políticas são configuradas em `SIGEO_RATE_LIMITS` em `back/sigeo_core/settings.py`. Os limites iniciais são:

| Escopo | Usuário | IP |
| --- | --- | --- |
| API geral | 240/minuto | 120/minuto para visitantes anônimos |
| Login | — | 5/minuto e 30/hora |
| Cadastro | — | 5/hora |
| Renovação de token | — | 60/hora |
| Chatbot | 5/minuto e 30/dia | 20/minuto e 120/dia |
| Sugestão de descrição | 3/minuto e 15/dia | 12/minuto e 60/dia |
| Geocodificação | 10/minuto e 60/hora | 30/minuto e 300/hora |
| Escrita de evento | 20/minuto e 100/hora | 60/minuto e 300/hora |
| Inscrição e cancelamento | 10/minuto e 60/hora | 30/minuto e 120/hora |
| Avaliação e alteração de perfil | 10/minuto e 60/hora | 30/minuto e 120/hora |

Os escopos sensíveis incrementam contadores separados por usuário e por IP. Consultas públicas e demais operações usam o limite geral. Exceder um limite retorna HTTP 429 e `Retry-After`. Se Redis falhar, a API falha fechada com HTTP 503; ela não troca para contadores locais.

`REDIS_URL` é obrigatório em `SIGEO_ENV=production`. No modo híbrido, o padrão usa Redis em `127.0.0.1:6379`. Em produção, todas as instâncias devem usar o mesmo Redis privado.

O Nominatim usa cache de 24 horas e uma trava atômica compartilhada que permite iniciar no máximo uma chamada externa por segundo entre todas as instâncias e os dois caminhos de geocodificação. A busca de endereços exige ação explícita do usuário. As sugestões e o mapa exibem atribuição ao OpenStreetMap. Não envie endereços pessoais ou confidenciais.

Por padrão, a identificação de IP usa `REMOTE_ADDR`. `X-Forwarded-For` só é considerado quando `RATE_LIMIT_TRUSTED_PROXY_HOPS` está configurado com a cadeia de proxies previamente verificada. Antes de ativar isso em produção, confirme os proxies e a quantidade de saltos da implantação.

## Como rodar o frontend

Comandos para Windows/PowerShell:

```powershell
cd front_end
npm install
npm run dev
```

Por padrão, o Vite disponibiliza o frontend em:

```txt
http://localhost:5173
```

No servidor de desenvolvimento, o frontend usa `VITE_API_URL` quando configurada; o padrão é:

```js
http://localhost:8000/api
```


## Variáveis de ambiente

| Modo | Configuração | Banco e Redis |
| --- | --- | --- |
| Windows + Docker | `SIGEO_ENV=development` (padrão), com `back/.env` opcional | Loopback, `sigeo_ps`, Redis `/0` |
| Compose | `SIGEO_ENV=docker` no backend | Hosts internos `db` e `redis`, `sigeo_ps`, Redis `/0` |
| Testes | `DJANGO_SETTINGS_MODULE=sigeo_core.test_settings` | `SIGEO_TEST_DATABASE_URL` deve apontar ao banco local `sigeo_ps_test`; Redis `/2` e prefixos exclusivos |
| Produção | `SIGEO_ENV=production` no processo | `DATABASE_URL` e `REDIS_URL` explícitas |

PostgreSQL, Redis, Django e Vite são publicados pelo Compose em `127.0.0.1`. O backend continua usando a rede interna do Compose. A atualização dos bindings não exige recriar o volume do PostgreSQL nem mudar suas credenciais.

### Render

- Configure `SIGEO_ENV=production`, `DEBUG=False`, `DATABASE_URL` com PostGIS e TLS conforme o provedor, e `REDIS_URL` em instância privada de produção. Configure `SECRET_KEY` forte e exclusiva, com pelo menos 50 caracteres. A chave também assina JWTs, então planeje separadamente qualquer rotação.
- O serviço Docker deve usar `back/Dockerfile` com o diretório `back` como contexto. A imagem coleta os estáticos do Django Admin durante o build; o Gunicorn escuta a variável `PORT` do Render (padrão local 10000). Configure o health check como `GET /api/health/`: ele retorna 200 somente quando PostgreSQL e Redis respondem, ou 503 sem detalhes internos. Não inclua migrations no build ou no comando automático de inicialização.
- Configure `ALLOWED_HOSTS` com os hosts reais do backend, separados por vírgula, sem esquema, porta ou wildcard. Em `CORS_ALLOWED_ORIGINS`, informe as origens HTTPS do frontend autorizado. Use `CSRF_TRUSTED_ORIGINS` apenas se houver envio de formulários de origens confiáveis fora da origem do backend.
- O modo de produção ativa cookies seguros para sessão e CSRF, incluindo o Django Admin. O redirecionamento HTTPS fica ativo por padrão. Configure `SIGEO_TRUST_PROXY_HTTPS=true` somente após confirmar que a borda confiável controla `X-Forwarded-Proto` e que clientes não alcançam diretamente o Gunicorn. Valide que não há loops de redirecionamento.
- `SECURE_HSTS_SECONDS` começa em zero. Após validar TLS e encaminhamento no ambiente de implantação, comece com um período curto, por exemplo 300 segundos, e aumente gradualmente. `includeSubDomains` e `preload` ficam desativados. O `check --deploy` pode recomendar um prazo maior ou essas opções.
- Configure `GEMINI_API_KEY` e, se necessário, `GEMINI_MODEL`. `GDAL_LIBRARY_PATH` e `GEOS_LIBRARY_PATH` são opcionais para instalações que precisam indicar as bibliotecas explicitamente.

### Vercel

Configure `VITE_API_URL` com o endereço público HTTPS da API, incluindo o prefixo `/api`, em cada ambiente de build. Exemplo fictício `https://api.example.invalid/api`. O build falha se a variável estiver ausente ou inválida. Origens de preview que precisem da API devem ser autorizadas explicitamente no backend.

Importante: não versionar valores reais de `.env`, chaves Gemini, credenciais de banco ou segredos de produção.

O plano de atualização da `main` para a evolução 2.0, incluindo backup, ensaio de migrations e critérios de liberação, está em [PREMERGE_AUDITORIA.md](PREMERGE_AUDITORIA.md). A execução remota exige revisão das configurações publicadas e aprovação operacional; este documento não autoriza migrar o Neon.

## Rotas principais da API

Base local:

```txt
http://localhost:8000/api
```

### Usuários e autenticação

| Método | Rota | Descrição | Acesso |
|---|---|---|---|
| `POST` | `/api/users/register/` | Cadastro de usuário | Público |
| `POST` | `/api/users/login/` | Login com JWT | Público |
| `POST` | `/api/users/token/refresh/` | Renovação de token JWT | Público |
| `GET` | `/api/users/perfil/` | Dados do usuário autenticado | Protegido |
| `PATCH` | `/api/users/perfil/` | Atualização do perfil | Protegido |
| `DELETE` | `/api/users/perfil/` | Exclusão da conta sem registros operacionais associados; `409` quando há vínculos | Protegido |
| `GET` | `/api/users/preferencias/` | Lê as preferências do participante sem criar registro | Participante autenticado |
| `PATCH` | `/api/users/preferencias/` | Atualiza parcialmente as preferências do próprio participante | Participante autenticado |
| `DELETE` | `/api/users/preferencias/` | Exclui somente as preferências do próprio participante | Participante autenticado |
| `POST` | `/api/users/encerramento/` | Registra solicitação de encerramento para análise | Titular autenticado |
| `GET` | `/api/users/encerramento/` | Lista somente solicitações do titular | Titular autenticado |
| `POST` | `/api/users/encerramento/<uuid>/cancelar/` | Cancela solicitação própria aberta | Titular autenticado |

### Proteção da exclusão de conta

O endpoint de perfil exclui somente a própria conta autenticada. Uma exclusão direta de organizador com eventos apagaria esses eventos e, por `CASCADE`, inscrições e avaliações de outras pessoas. Uma exclusão direta de participante com inscrição confirmada também removeria a inscrição sem executar a promoção da lista de espera. Logs de ações do Django Admin também usam `CASCADE`. Por isso, o endpoint verifica vínculos com eventos organizados, inscrições de qualquer status, avaliações, logs administrativos e solicitações de encerramento antes de excluir.

Se houver qualquer desses vínculos, responde `409 Conflict`, sem excluir registros e sem encerrar a sessão:

```json
{
  "code": "account_deletion_conflict",
  "detail": "A conta possui registros associados. O encerramento exige um procedimento específico que ainda não está disponível."
}
```

Organizadores sem eventos e participantes sem inscrições ou avaliações continuam podendo excluir a própria conta (`204 No Content`), desde que não tenham outros vínculos operacionais ou solicitações de encerramento registrados. Preferências da própria conta são removidas pela relação em cascata. A mesma regra de vínculos também protege uma conta que combine papéis ou registros antigos. O frontend mostra orientação no conflito e mantém a sessão; só a resposta de sucesso provoca limpeza local da sessão. Uma solicitação **cancelada** permanece no histórico e também bloqueia a exclusão direta, com o mesmo código `account_deletion_conflict` e uma mensagem específica; ela não é apagada para contornar a FK protegida.

Esta proteção é específica do endpoint público de perfil. O Django Admin agora também restringe a exclusão de contas com vínculos operacionais, mas o ORM e comandos internos ainda podem acionar `CASCADE`; exigem operação privilegiada cuidadosa. A transação e o bloqueio da linha do usuário preservam a verificação e a exclusão contra inserções relacionadas já confirmadas no PostgreSQL, mas não garantem resposta amigável para toda escrita concorrente nem substituem um procedimento de encerramento com política de retenção. Tokens pendentes do SimpleJWT usam `SET_NULL` na relação com o usuário e podem permanecer após a exclusão; o tempo de limpeza, logs externos, backups e solicitações de titulares ainda precisam de definição. O projeto não declara conformidade integral com a LGPD por esta medida.

### Solicitação de encerramento: fundação

`POST /api/users/encerramento/` aceita corpo vazio ou `reason_code` com `not_using`, `privacy` ou `other`, sem texto livre nem `user_id`. O titular é extraído do JWT. A primeira criação retorna `202` com `id` UUID, `status`, `requested_at`, `updated_at`, `version` e `public_message`. Repetir enquanto há uma solicitação aberta (`solicitada`, `em_analise` ou `suspensa`) retorna `200` com o **mesmo ID**, sem novo evento de auditoria. Um bloqueio transacional no usuário e uma restrição parcial de unicidade impedem dois pedidos abertos simultâneos.

`GET /api/users/encerramento/` devolve apenas a lista de solicitações do usuário autenticado, da mais recente à mais antiga, sem ator, motivo interno ou registros da auditoria. `public_message` é uma mensagem segura definida no servidor conforme o estado e o código estruturado do motivo. `POST /api/users/encerramento/<uuid>/cancelar/` permite cancelar `solicitada`, `em_analise` ou `suspensa`; repetir o cancelamento retorna `200` sem duplicar o evento. `indeferida` responde `409` e não pode ser reaberta; um novo pedido é permitido e conserva o histórico. UUID de outra pessoa retorna `404`. Criação e cancelamento são transacionais. As escritas usam o rate limiting existente de perfil; `429` e `503` preservam o tratamento padrão.

Solicitar, analisar, suspender, indeferir ou cancelar **não altera** `is_active`, JWT, sessão, eventos, inscrições, lista de espera, avaliações, preferências ou dados pessoais. A interface em Perfil mostra os cinco estados e a mensagem pública. A exclusão direta acima continua separada; depois que existir qualquer solicitação, inclusive `cancelada` ou `indeferida`, responde `409` e não remove a conta nem o histórico. O Django Admin também bloqueia a exclusão dessa conta. A migration `0004` anterior e a `0005` desta etapa precisam ser aplicadas por procedimento próprio no banco persistente; nesta sprint foram aplicadas apenas ao banco isolado de testes. Encerramento, desativação, anonimização, eliminação, retenção, prazo e canal institucional ainda dependem de decisões futuras. Não se declara conformidade integral com a LGPD.

### Análise administrativa das solicitações

Um usuário autenticado, `is_staff` e com a permissão específica `users.review_privacyrequest` pode consultar `GET /api/admin/privacy-requests/` (paginado, 20 por página, até 100) e `GET /api/admin/privacy-requests/<uuid>/` (inclui eventos mínimos da auditoria). A permissão não é concedida automaticamente a organizadores. As respostas administrativas contêm ID do titular e estados, mas não email, inscrições ou preferências. No Django Admin, a solicitação é somente leitura para esse revisor; status e histórico não podem ser editados ou excluídos pela interface.

No Django Admin, somente superusuários podem criar contas, editar contas privilegiadas ou a própria conta administrativa, alterar campos de privilégios (`is_staff`, `is_superuser`, `role`, grupos e permissões), excluir contas ou administrar grupos. Pessoal administrativo limitado com permissão de alteração de usuários pode editar apenas dados básicos de contas comuns; campos adicionais enviados em formulários manipulados não concedem privilégios. A permissão de análise continua obrigatória também no serviço de transições.

`POST /api/admin/privacy-requests/<uuid>/transicoes/` exige exatamente `action`, `expected_version` e `reason_code`. Ações e motivos aceitos: `iniciar_analise` (`review_started`), `registrar_pendencia` (`operational_pending` ou `information_pending`), `retomar_analise` (`review_resumed`) e `indeferir` (`rejection_unverified` ou `rejection_operational`). As únicas transições administrativas são `solicitada → em_analise → suspensa → em_analise → indeferida`, com indeferimento apenas desde `em_analise`. Estado ou versão incompatível retorna `409` com `code: closure_transition_conflict`; ação ou motivo inválido retorna `400`. A escrita usa o rate limiting existente de perfil.

O serviço bloqueia primeiro a conta e depois a solicitação no PostgreSQL, valida permissão, versão, ação e estado e grava a nova versão e um evento de auditoria na mesma transação. O evento registra ator, estados, horário, código do motivo e versão; eventos antigos podem ter versão nula. Falha na auditoria reverte a transição. Mensagens públicas são modelos fechados por estado e motivo, sem justificativa livre. Esta etapa não autoriza execução de encerramento.

### Proteção de exclusões operacionais

`DELETE /api/eventos/<id>/` mantém as permissões de proprietário e administrador. Eventos sem inscrições nem avaliações retornam `204 No Content`. Se houver inscrição **confirmada, pendente ou cancelada**, ou avaliação, retorna `409 Conflict` sem excluir o evento ou seus vínculos e sem encerrar a sessão:

```json
{
  "code": "event_deletion_conflict",
  "detail": "Este projeto possui inscrições ou avaliações e não pode ser excluído."
}
```

No Django Admin, contas com eventos, inscrições, avaliações, logs ou solicitações de encerramento, bem como eventos com inscrições ou avaliações, não podem ser excluídos pela interface. Inscrições e avaliações não podem ser excluídas individualmente pelo Admin para preservar o histórico e a lista de espera. A ação de exclusão em massa foi removida desses quatro modelos. Contas sem vínculos protegidos só podem ser excluídas individualmente por superusuários; eventos sem vínculos seguem as permissões próprias de eventos. A consulta e edição de contas obedecem também às restrições de privilégios descritas acima. Um procedimento excepcional de exclusão ainda precisa de definição formal e não foi habilitado.

O comando legado `popular_eventos` está desabilitado: antes ele executava exclusão de todos os eventos e do usuário `organizador_teste` antes de criar dados fictícios. Invocá-lo agora falha sem gravar ou excluir registros. O comando `preparar_demo_sprint_2e1` mantém suas próprias salvaguardas.

Essas proteções cobrem a API, o Admin e o comando legado identificados. Chamadas diretas a `Model.delete()` ou `QuerySet.delete()`, cascatas iniciadas por outras operações, código interno e acesso direto ao banco ainda podem excluir dados. As FKs permanecem com `on_delete=CASCADE`; alterar o schema exige projeto separado. A verificação transacional bloqueia a linha do evento no PostgreSQL, compatível com o bloqueio usado pelo serviço de inscrições; isso não comprova todas as possíveis corridas. Política de retenção, direitos dos titulares e encerramento de contas continuam pendentes.

### Projetos sociais

| Método | Rota | Descrição | Acesso |
|---|---|---|---|
| `GET` | `/api/eventos/` | Lista projetos sociais | Público |
| `GET` | `/api/eventos/recomendados/` | Calcula compatibilidades determinísticas para o participante autenticado | Participante autenticado |
| `POST` | `/api/eventos/` | Cria projeto social | Protegido |
| `GET` | `/api/eventos/<id>/` | Detalha um projeto | Público |
| `PATCH` | `/api/eventos/<id>/` | Atualiza projeto | Protegido |
| `DELETE` | `/api/eventos/<id>/` | Exclui projeto sem vínculos; `409` quando há inscrições ou avaliações | Protegido |
| `GET` | `/api/eventos/geocodificar/?q=<texto>` | Busca sugestões de endereço/local | Público |

### Inscrições

| Método | Rota | Descrição | Acesso |
|---|---|---|---|
| `POST` | `/api/eventos/inscricoes/` | Inscreve participante em projeto | Protegido |
| `GET` | `/api/eventos/minhas-inscricoes/` | Lista inscrições do participante autenticado | Protegido |
| `GET` | `/api/eventos/inscricoes-recebidas/` | Lista inscrições dos eventos do organizador; aceita `?evento=<id>` para limitar a um evento | Organizador ou administrador |
| `DELETE` | `/api/eventos/<evento_id>/cancelar-inscricao/` | Cancela inscrição do usuário no projeto | Protegido |

Na tela de um projeto, o frontend envia `?evento=<id>` e recebe somente as inscrições desse evento, já filtradas no backend antes da serialização. O backend valida a propriedade do evento para o organizador; evento inexistente ou de outro organizador retorna `404`, ID inválido retorna `400`, e participantes/visitantes não recebem a listagem. O administrador pode consultar qualquer evento. Sem o parâmetro, a rota mantém o contrato anterior de listar os eventos autorizados do organizador ou todos os eventos para administradores; consumidores futuros devem preferir o filtro específico quando exibirem um único evento.

O organizador continua vendo `id`, evento, título e data do evento, nome ou nome de usuário do participante, email, status e data da inscrição para inscrições confirmadas, pendentes e canceladas. A tela usa nome, email, status e data; o backend não envia senha, preferências ou localização do participante nessa resposta. A necessidade de manter email visível para inscrições canceladas e pendentes ainda exige decisão operacional e jurídica; nenhum campo foi removido sem essa definição. O serviço transacional de inscrições e lista de espera não foi alterado.

### Avaliações e impacto social

| Método | Rota | Descrição | Acesso |
|---|---|---|---|
| `POST` | `/api/eventos/<evento_id>/avaliar/` | Cria ou atualiza avaliação do participante | Protegido |
| `GET` | `/api/eventos/impacto-social/` | Retorna métricas reais de impacto social | Público |

### IA

| Método | Rota | Descrição | Acesso |
|---|---|---|---|
| `POST` | `/api/ai/chat/` | Envia mensagem para o chatbot com Gemini | Público |
| `POST` | `/api/ai/sugerir-descricao-evento/` | Sugere ou melhora a descrição de um projeto social | Protegido |
| `POST` | `/api/ai/explicar-recomendacao/` | Explica compatibilidade já calculada pelo backend | Participante autenticado com personalização ativa |

O chatbot informa que mensagens e histórico recente podem ser enviados ao Gemini. O autocomplete informa que o texto de busca é enviado ao Nominatim; o mapa informa que carrega imagens do OpenStreetMap e que a área exibida após uso do GPS é consultada nesse serviço. São avisos técnicos contextuais, sem afirmar retenção, transferência internacional ou base legal ainda não verificadas. Cadastro e preferências também exibem avisos factuais. Os links de privacidade e termos apontam para rascunhos explicitamente identificados, ainda sem aprovação jurídica ou aceite versionado.

## Decisões pendentes de minimização

O frontend exige email no cadastro e nas telas de perfil, mas o serializer e o modelo permitem email vazio. O login usa nome de usuário, não email. Não foi encontrado envio de notificações por email no código; o uso operacional identificado é a exibição do email ao organizador na lista de inscritos. Torná-lo opcional na interface pode deixar o organizador sem esse contato; torná-lo obrigatório no backend exige revisar contas existentes sem email e a finalidade do dado. A recomendação é decidir primeiro se contato por email é uma função necessária da plataforma e definir em quais status o organizador precisa vê-lo. Nesta sprint, a obrigatoriedade atual não foi alterada.

As respostas de perfil, eventos, avaliações, recomendações e chatbot foram revisadas no escopo da Sprint 3C.3A. Não houve remoção de campos desses contratos nem mudança nos serializers de inscrição: o risco concreto de transferência ampla na tela de inscritos foi tratado com filtro autorizado no backend. A precisão de localização permanece a informada pelo usuário. Para etapa posterior, as opções incluem escolher apenas um centro de bairro/município ou quantizar coordenadas novas no backend; ambas afetam distância e pontuação e exigem decisão antes de modificar o armazenamento.

## Preferências dos participantes

O modelo `UserPreference` possui relação um para um com `CustomUser` e exclusão em cascata. Somente usuários autenticados com perfil `comum` podem acessar o endpoint; cada requisição opera exclusivamente sobre a conta autenticada. GET não grava: na ausência de registro, retorna os valores vazios habituais e `cadastradas: false`; com registro existente, retorna `cadastradas: true`. `personalizacao_ativa` continua distinguindo preferências salvas porém desativadas. PATCH atualiza somente os campos enviados, cria o registro quando necessário e retorna `cadastradas: true`. DELETE responde `204` removendo apenas as preferências. O campo `cadastradas` é aditivo ao contrato anterior.

Os campos `categorias_interesse`, `habilidades`, `dias_disponiveis` e `periodos_disponiveis` são listas opcionais. Categorias usam os mesmos códigos de `EventoSocial`: `saude`, `educacao`, `cultura`, `esporte`, `assistencia_social`, `meio_ambiente`, `tecnologia` e `outro`. Dias aceitos: `segunda`, `terca`, `quarta`, `quinta`, `sexta`, `sabado` e `domingo`; períodos: `manha`, `tarde` e `noite`. Categorias e habilidades repetidas são normalizadas sem diferenciar maiúsculas de minúsculas. São aceitas até 20 habilidades, cada uma com até 80 caracteres.

`regiao_interesse` é opcional e aceita até 120 caracteres. `localizacao_referencia` também é opcional, usa SRID 4326 e é representada como `{ "latitude": -9.6, "longitude": -35.7 }`. O backend armazena as coordenadas numéricas informadas sem arredondamento ou quantização deliberada. Por isso, escolha manualmente um ponto como o centro de bairro ou município e não informe endereço residencial. Não há coleta automática neste formulário. `raio_km` aceita valores inteiros de 1 a 500 e requer uma localização de referência. Alterar a precisão afetaria o cálculo de distância e a pontuação das recomendações; a decisão fica para etapa posterior, sem modificar coordenadas já armazenadas nesta sprint.

`personalizacao_ativa` começa como `false`. A pessoa participante precisa ativá-la explicitamente. Desativar mantém os dados cadastrados; excluir preferências é uma ação separada. A Sprint 2A não calculava recomendações nem enviava o conjunto de preferências à IA. A explicação posterior usa somente o score e fatos determinísticos necessários, conforme a seção de explicações.

Eventos expõem o campo opcional `habilidades_desejadas`, lista de até 20 textos com até 80 caracteres cada. Organizadores autorizados e administradores podem editar esse campo pelas permissões já existentes; participantes não podem alterar eventos.

## Recomendações determinísticas

`GET /api/eventos/recomendados/` exige JWT e perfil `comum`. O cálculo usa somente as preferências da pessoa autenticada. Se não houver registro, personalização ativa ou critérios comparáveis, o endpoint retorna uma estrutura vazia com `estado` e `mensagem` explicativos. O endpoint não cria nem altera preferências.

São considerados eventos futuros e não cancelados, exceto os organizados pela própria pessoa. Eventos com inscrição `confirmada` ou `pendente` são excluídos; uma inscrição `cancelada` não impede nova recomendação. Eventos lotados continuam elegíveis por causa da lista de espera. Não há limite mínimo de pontuação: eventos com zero ou sem dimensões comparáveis continuam na resposta.

O motor é determinístico e não usa Gemini ou qualquer chamada externa. Cada evento é comparado nas dimensões disponíveis, com pesos-base: categorias 35%, habilidades 25%, disponibilidade 20% e localização 20%. Dimensões sem dados dos dois lados são removidas por evento, e os pesos restantes são normalizados. A pontuação final é `soma(pontuação_da_dimensão × peso_normalizado) / soma(pesos_avaliados)`, arredondada a duas casas decimais. Se nenhuma dimensão puder ser avaliada, `pontuacao` é `null`.

- **Categorias:** 100 quando a categoria do evento estiver entre os interesses; caso contrário, 0.
- **Habilidades:** proporção das habilidades desejadas pelo evento que a pessoa oferece. A comparação remove espaços excedentes, acentos e diferenças entre maiúsculas/minúsculas; duplicações não contam duas vezes.
- **Disponibilidade:** compara dia da semana e período. Os períodos locais em `America/Maceio` são manhã 05:00–11:59, tarde 12:00–17:59 e noite 18:00–04:59. Se ambos os critérios forem informados, cada um vale metade da dimensão; se somente um estiver preenchido, a dimensão usa apenas esse critério.
- **Localização:** usa distância geográfica PostGIS para a localização aproximada, se houver ponto e raio. Dentro do raio vale 100; fora, 0. O cálculo não geocodifica nem retorna as coordenadas privadas.

Os resultados são ordenados por maior pontuação e, em empate, pela data/hora do evento e identificador. A resposta contém dados públicos do evento, pontuação, detalhamento por dimensão, pesos normalizados, justificativas e dimensões não avaliadas. A consulta usa `Exists` para excluir inscrições ativas em uma única consulta correlacionada, e a distância é anotada no PostGIS; o restante do ranking é calculado na aplicação. Como não há paginação global e esta sprint não limita a quantidade de resultados, um volume muito alto de eventos futuros pode exigir paginação ou uma etapa de otimização posterior.

Exemplo ilustrativo:

```json
{
  "estado": "ok",
  "personalizacao_ativa": true,
  "mensagem": "Compatibilidades calculadas com base nas suas preferências.",
  "resultados": [
    {
      "evento": {
        "id": 15,
        "titulo": "Ação de educação ambiental",
        "descricao": "Atividade comunitária de educação ambiental.",
        "categoria": "meio_ambiente",
        "data_hora": "2027-03-20T09:00:00-03:00",
        "endereco_texto": "Centro, Maceió",
        "vagas": 20,
        "habilidades_desejadas": ["Comunicação", "Ensino", "Fotografia"]
      },
      "pontuacao": 89.58,
      "detalhamento": {
        "categorias": 100.0,
        "habilidades": 66.67,
        "disponibilidade": 100.0,
        "localizacao": null
      },
      "pesos_normalizados": {
        "categorias": 43.75,
        "habilidades": 31.25,
        "disponibilidade": 25.0
      },
      "justificativas": [
        "Categoria de interesse correspondente: meio ambiente.",
        "Você oferece 2 de 3 habilidades desejadas. Correspondências: Comunicação, Ensino.",
        "O evento ocorre em um dia de sua disponibilidade (sábado).",
        "O evento acontece no período de sua disponibilidade (manhã)."
      ],
      "dimensoes_nao_avaliadas": ["localização"]
    }
  ]
}
```

## Explicações de recomendações com Gemini

`POST /api/ai/explicar-recomendacao/` exige JWT e perfil `comum`, além de preferências com `personalizacao_ativa=true`. O corpo aceita somente o identificador do evento:

```json
{ "evento_id": 15 }
```

O backend recalcula as recomendações atuais por meio do serviço determinístico da Sprint 2B. Só gera explicação se o evento ainda estiver elegível e presente nos resultados do participante. Eventos passados, cancelados, organizados pelo próprio participante ou com inscrição confirmada/pendente recebem 404. A personalização desativada ou a ausência de critérios comparáveis retorna 400. O serviço de inscrições não é alterado.

Resposta de sucesso (exemplo):

```json
{
  "evento_id": 15,
  "evento": {
    "titulo": "Ação de educação ambiental",
    "categoria": "meio_ambiente"
  },
  "pontuacao": 89.58,
  "detalhamento": {
    "categorias": 100.0,
    "habilidades": 66.67,
    "disponibilidade": 100.0,
    "localizacao": null
  },
  "explicacao": "Este projeto corresponde a uma área de seu interesse e considera habilidades que você oferece.",
  "origem": "gemini"
}
```

O Gemini recebe o título e a categoria pública do evento, a pontuação e dimensões calculadas pelo backend e fatos determinísticos necessários à explicação. Descrição e endereço do evento, nome/email do participante, preferências completas, coordenadas, tokens e dados de outros participantes não são enviados. Quando a dimensão geográfica é avaliada, ela é resumida como dentro ou fora do raio aproximado; a distância e as coordenadas exatas ficam fora do contexto. Títulos e textos provenientes de eventos são tratados pelo prompt como dados não confiáveis, nunca como instruções.

A resposta preserva sempre a pontuação do backend. `origem` será `gemini` quando a explicação passar pela validação de texto simples, conteúdo e limite de 500 caracteres; será `fallback` quando faltar configuração, houver timeout, erro, resposta vazia/inválida ou nenhuma dimensão avaliável. O fallback utiliza somente justificativas determinísticas. Exceções técnicas não são expostas ao cliente e os logs registram apenas o tipo do erro.

O endpoint reutiliza o escopo `ai_chat` do Rate Limiting, compartilhando os limites existentes por usuário/IP com o chatbot, além do limite global. Cada chamada explica apenas um evento e é feita sob demanda; não há cache de explicações nem geração em lote. A pontuação e a elegibilidade nunca dependem da resposta do Gemini.

## Geocoding e mapa

O cadastro de projeto possui autocomplete de endereço/local. O usuário informa um texto como cidade, bairro, rua ou local conhecido, e o backend consulta o Nominatim/OpenStreetMap:

```txt
GET /api/eventos/geocodificar/?q=<texto>
```

O usuário não precisa digitar latitude e longitude manualmente. Quando uma sugestão é selecionada, o frontend envia os dados do local e o backend armazena a localização geográfica internamente.

Como o Nominatim depende dos dados disponíveis no OpenStreetMap, locais muito específicos podem não aparecer. Nesses casos, o usuário pode buscar por cidade, bairro, rua próxima ou um ponto de referência mais conhecido.

## Avaliação de eventos

O sistema possui avaliação de eventos sociais por participantes. A avaliação é vinculada ao usuário autenticado e ao projeto avaliado.

Regras implementadas:

- nota obrigatória de 1 a 5;
- comentário opcional;
- participante obtido a partir do token JWT, não do payload;
- uma avaliação por participante/evento;
- se a avaliação já existir, o endpoint atualiza o registro;
- apenas usuários com inscrição confirmada no projeto podem avaliar.

Endpoint:

```txt
POST /api/eventos/<evento_id>/avaliar/
```

Exemplo de corpo:

```json
{
  "nota": 5,
  "comentario": "Projeto muito bem organizado."
}
```

## Impacto Social

O módulo de Impacto Social usa dados reais do backend para gerar indicadores do sistema.

Endpoint:

```txt
GET /api/eventos/impacto-social/
```

Dados exibidos no frontend:

- total de projetos sociais;
- total de inscrições confirmadas;
- participantes únicos;
- total e média de avaliações;
- distribuição de projetos por categoria;
- próximos projetos cadastrados;
- gráficos simples criados com Tailwind/CSS, sem dependência extra de biblioteca de gráficos.

O endpoint foi implementado para lidar com banco vazio, categorias inexistentes e média de avaliação nula sem quebrar a interface.

## IA e Chatbot

O SIGEO-PS possui três usos de IA no backend.

### Chatbot

Endpoint:

```txt
POST /api/ai/chat/
```

Objetivo do chatbot:

- tirar dúvidas sobre voluntariado;
- orientar o usuário sobre como usar a plataforma;
- apoiar a descoberta de projetos sociais;
- responder de forma breve e amigável dentro do contexto do SIGEO-PS.

O atendimento geral permanece disponível para visitantes, organizadores e administradores. Quando um participante comum autenticado pedir recomendações, o backend usa somente `request.user` e chama `calcular_recomendacoes` para obter resultados atuais. O Gemini recebe no máximo três oportunidades públicas, suas pontuações e justificativas determinísticas resumidas; não recebe ID, nome, e-mail, telefone, coordenadas ou a lista completa de preferências. A resposta conserva o campo `response` e acrescenta `origem` (`gemini` ou `fallback`) e `recomendacoes`, uma lista estruturada usada pelos cards do chat. Os cards abrem os detalhes do evento pela navegação existente.

Pedidos sem preferências úteis ou com personalização desativada recebem orientação para `/perfil#preferencias`; a preferência não é ativada automaticamente. Sem oportunidades elegíveis, o assistente informa isso sem criar projetos fictícios. O serviço determinístico continua sendo a fonte de verdade para elegibilidade, pontuação e justificativas; texto e histórico enviados pelo cliente não podem definir esses dados.

O componente mantém o histórico somente em memória durante a sessão atual. Envia até 10 mensagens anteriores, cada uma com até 1.000 caracteres e total de até 4.000 caracteres; o backend descarta as mensagens antigas excedentes e aceita somente papéis `user` e `assistant`. Conversas não são persistidas no banco nem no `LocalStorage`. Logout, mudança de conta ou de perfil reinicia o componente e aborta uma chamada em andamento, impedindo que uma resposta da sessão anterior apareça na nova.

As mensagens do usuário podem ser enviadas ao Gemini. O contexto personalizado é minimizado e contém apenas dados públicos do evento e fatos calculados; instruções embutidas em mensagens ou conteúdo dos eventos são tratadas como dados não confiáveis. Se o provedor falhar, o fallback usa somente recomendações determinísticas atuais e a resposta é marcada com `origem: "fallback"`. O limite existente `ai_chat` continua valendo por usuário e IP, incluindo `429`, `Retry-After` e falha fechada quando o Redis está indisponível.

### Sugestão de descrição de projeto

Endpoint:

```txt
POST /api/ai/sugerir-descricao-evento/
```

Uso no frontend:

- aparece no formulário de criação/edição de projeto;
- permite sugerir uma descrição quando o campo está vazio;
- permite melhorar a descrição quando já existe texto;
- mostra a sugestão em um card;
- o organizador pode usar ou descartar a sugestão;
- o cadastro do projeto continua funcionando mesmo se a IA falhar.

### Explicação de recomendação

O endpoint `POST /api/ai/explicar-recomendacao/` explica uma compatibilidade já calculada pelo backend para um único evento. Exige participante autenticado com personalização ativa, revalida a elegibilidade e usa o mesmo limite por usuário/IP do chatbot. O Gemini recebe contexto público mínimo e fatos calculados; não determina score, elegibilidade ou ordenação. Em erro, timeout, chave ausente ou resposta inválida, o backend retorna uma explicação determinística.

Configuração:

```env
GEMINI_API_KEY=sua_chave_aqui
GEMINI_MODEL=gemini-2.5-flash
```

A IA externa não deve ser tratada como sempre disponível. Quando o Gemini estiver sem quota, indisponível ou retornar uma resposta vazia/inválida, o backend tenta entregar uma sugestão básica local para preservar a experiência do usuário.

## Interface e UX

O frontend foi refinado com foco em usabilidade, responsividade e consistência visual.

Pontos implementados:

- dark theme com azul/esmeralda;
- cards modernos;
- gradientes suaves;
- ícones com `lucide-react`;
- componentes reutilizáveis:
  - `Button`;
  - `Input`;
  - `LoadingState`;
  - `EmptyState`;
  - `EventCard`;
  - `ConfirmDialog`;
- botão de mostrar/ocultar senha em Login e Cadastro;
- modal visual para ações críticas;
- link de comprovação exibido nos modais quando informado;
- estados de carregamento, vazio e erro;
- responsividade para mobile, tablet e desktop;
- acessibilidade básica com labels, aria-labels, foco visível e semântica de modal.

## Validações úteis

### Sessões JWT e logout

- O access token expira em **15 minutos**. Cada refresh token emitido expira em **7 dias**; como a rotação emite um novo refresh, isso não representa um prazo absoluto de 7 dias desde o login.
- Quando uma chamada autenticada recebe HTTP 401, o frontend usa o endpoint de refresh existente, compartilha uma única renovação em andamento e repete a chamada original no máximo uma vez. HTTP 403 não inicia renovação. HTTP 429 mantém `Retry-After`; indisponibilidade temporária do refresh não apaga automaticamente a sessão.
- No logout, o frontend envia o refresh token atual no corpo de uma requisição autenticada para `/api/users/logout/`. O backend confirma o proprietário e o adiciona à blacklist do Simple JWT. A sessão local é limpa mesmo se a revogação remota falhar; nesse caso, a interface informa que a revogação não foi confirmada.
- A identificação da sessão no armazenamento local evita que respostas antigas restaurem tokens após logout ou troca de conta. Abas usam eventos de armazenamento para refletir mudanças de sessão e, quando disponível, Web Locks para serializar a renovação do refresh token. Sem Web Locks, uma corrida entre abas pode exigir novo login, mas não deve restaurar uma sessão encerrada.
- A revogação do refresh **não invalida imediatamente** um access token já emitido: ele permanece utilizável até expirar, no máximo 15 minutos após sua emissão. Tokens em `localStorage` continuam expostos caso ocorra XSS; a migração para cookies não faz parte desta sprint.
- A aplicação `rest_framework_simplejwt.token_blacklist` já está instalada e possui migrations próprias. O ambiente que executar logout precisa estar com essas migrations aplicadas antes de publicar a funcionalidade. Nenhuma migration foi aplicada ao banco de desenvolvimento nesta sprint.
- Tokens emitidos antes desta mudança mantêm a expiração registrada neles. Refresh tokens antigos ainda válidos podem ser renovados; o novo access emitido passa a durar 15 minutos. Não há necessidade de login obrigatório na transição, salvo se o refresh anterior estiver expirado ou revogado.

### Validação de dados

- O cadastro exige senha com pelo menos **10 caracteres** e aplica os validadores nativos do Django para similaridade com dados da conta, senhas comuns e senhas apenas numéricas. A senha é validada no backend, armazenada em hash e não aparece na resposta da API. Contas existentes não são alteradas por essa política.
- Descrições de eventos aceitam até **5.000 caracteres**; comentários de avaliações, até **2.000 caracteres**. Textos Unicode, acentos e pontuação continuam aceitos. Os limites são aplicados pelos serializers, sem alteração do schema.
- O filtro geográfico de eventos requer `lat`, `lon` e `raio` juntos. Latitude deve estar entre -90 e 90, longitude entre -180 e 180; os três valores devem ser finitos e o raio deve ser maior que zero e no máximo **500 km**. Entradas inválidas recebem HTTP 400.
- Links externos de comprovação são apresentados pelo frontend somente quando são URLs absolutas HTTP ou HTTPS válidas. Links abertos em nova aba usam `rel="noopener noreferrer"`, inclusive para dados legados recebidos pela API.
- Falhas da integração Gemini registram apenas operação, categoria e tipo de erro. Mensagens de exceção, conteúdo do prompt, histórico, respostas privadas e segredos não são incluídos nos logs de fallback e do endpoint de descrição.

Frontend:

```powershell
cd front_end
npm run lint
$env:VITE_API_URL = "https://api.example.invalid/api"
npm run build
npm test
```

Backend:

```powershell
cd back
.\.venv\Scripts\activate
python manage.py check
```

Migrações:

```powershell
cd back
.\.venv\Scripts\activate
python manage.py makemigrations
python manage.py migrate
```

Testes automatizados no Docker local:

```powershell
docker compose --profile test run --rm test pytest
```

Os testes devem ser ampliados conforme o projeto evoluir. Antes de rodar `migrate`, confira se o banco configurado é o ambiente correto.

## Status do projeto

### Sprint 3C.3D.2C: preparação operacional de encerramentos

A rota autenticada `/admin/encerramentos` apresenta solicitações e vínculos. O backend exige `is_staff` e `users.review_privacyrequest` em todas as rotas administrativas abaixo. A permissão distinta `users.execute_privacyrequest` não é concedida junto com a de análise.

Contratos em `/api/admin/privacy-requests/<uuid>/`:

| Método e sufixo | Resultado |
| --- | --- |
| `GET vinculos/` e `GET plano/` | Prévia sem gravação: IDs, versão, projetos, contagens, bloqueios e ações propostas. `execucao_possivel` é `false`. |
| `GET pendencias/` | Bloqueios, contagens de comunicação e preparação desatualizada. |
| `GET inscricoes-afetadas/` | Inscrições futuras ativas paginadas, com IDs e disponibilidade de contato, sem e-mail ou motivo privado. |
| `GET preparacoes/` | Histórico paginado das preparações. |
| `POST preparacoes/` | `{ "expected_version": N }`; registra prévia e comunicações. Retorna 201 na criação, 200 na repetição e 409 em conflito. |
| `GET comunicacoes/` | Registros paginados da preparação mais recente. |
| `PATCH comunicacoes/<id>/` | `{ "expected_version": N, "status": "...", "reason_code": "..." }`; registra alteração e auditoria. 409 para conflito. |

Os estados de comunicação são `pendente`, `registrada`, `falha` e `impossivel`. `registrada` significa apenas tentativa manual anotada, sem confirmação de entrega. Motivos aceitos: `tentativa_manual_registrada`, `tentativa_falhou`, `contato_indisponivel` e `nova_tentativa_pendente`, respectivamente. O rate limiting existente protege as gravações.

A preparação persiste um retrato e sua assinatura para permitir revisão e detectar mudanças. As migrations aditivas `events/0010` e `users/0006` criam o motivo de cancelamento da inscrição e os registros operacionais; `users/0006` depende de `users/0005`. Permanecem pendentes no banco persistente; os testes usam somente `sigeo_ps_test`.

O serviço interno de cancelamento coordenado usa transação, bloqueios de linha, revalidação do retrato, permissão de execução distinta, autorização persistente e auditoria por projeto. Não há rota nem fluxo administrativo para criar a autorização ou invocar esse serviço nesta sprint. Nenhum cancelamento de projeto, desativação de conta ou notificação real está disponível. Antes de liberar a execução, é necessário aprovar um procedimento de comunicação verificável, definir quem concede a autorização e como ela é auditada, validar dados legados e testar a operação com a infraestrutura de notificações escolhida.

### Sprint 3C.3D.2D: autorização e desativação controlada

A migration aditiva `users/0007` depende de `users/0006`, acrescenta a versão de sessão e os estados `autorizada`, `concluida` e `reativada`, e mantém a unicidade de pedidos abertos incluindo `autorizada`. A autorização persistida é distinta da revisão: o revisor registra a preparação, outra pessoa com `users.execute_privacyrequest` autoriza, e uma terceira pessoa com essa permissão executa. O titular não pode cancelar após a primeira autorização, mesmo se ela for devolvida para nova análise. Uma versão esperada e uma frase de confirmação explícita são exigidas em cada gravação. Auditorias registram os atores e as transições. A preparação e a autorização são revalidadas no servidor dentro de transações.

Novas rotas em `/api/admin/privacy-requests/<uuid>/`:

| Método e sufixo | Acesso e resultado |
| --- | --- |
| `GET elegibilidade/` | Equipe com permissão de revisão ou execução; bloqueios e ações possíveis para o usuário atual. |
| `POST autorizar/` | `users.execute_privacyrequest`; `{ "expected_version": N, "confirmation": "AUTORIZAR ENCERRAMENTO" }`. Registra autorização separada. |
| `POST executar/` | `users.execute_privacyrequest`; `{ "expected_version": N, "confirmation": "DESATIVAR CONTA" }`. Cancela projetos futuros elegíveis e desativa a conta atomicamente. |
| `POST reabrir-analise/` | `users.execute_privacyrequest`; `{ "expected_version": N, "confirmation": "REABRIR ANALISE" }`. Invalida a autorização corrente após conflito, preservando sua auditoria; exige nova preparação e autorização. |
| `POST reativar/` | Superusuário distinto do titular; `{ "expected_version": N, "confirmation": "REATIVAR CONTA" }`. Reativa a conta sem restaurar projetos cancelados. |

Respostas 403 indicam falta de permissão; 404, pedido ausente; 409, estado, versão ou vínculos conflitantes. Repetições idempotentes de autorização e execução não geram novos eventos. O registro do titular inclui `can_cancel`; o painel usa esse campo e uma mensagem pública segura. A rota administrativa só apresenta ações ativas quando a elegibilidade e a confirmação as permitem.

**Limite operacional:** não existe provedor de notificação nem canal alternativo aprovado que comprove envio e entrega. `registrada` continua significando somente tentativa manual. Se um projeto futuro tiver participante confirmado ou pendente, inclusive sem e-mail válido, a autorização e a execução são bloqueadas. O fluxo pode concluir apenas pedidos sem comunicação necessária, sem inscrições futuras próprias ativas, sem projetos históricos de conclusão não verificada e sem conta privilegiada. Nenhum e-mail real é enviado. Não há mecanismo de marcação artificial de entrega.

A desativação usa `is_active=False`, preserva os vínculos e incrementa `session_version`. Login, refresh e access JWT antigos deixam de funcionar; refresh tokens pendentes são colocados na blacklist. Uma reativação administrativa incrementa a versão novamente, sem revalidar tokens anteriores. Projetos futuros sem participantes podem ser cancelados coordenadamente; projetos históricos, inscrições, avaliações e registros de auditoria permanecem. A desativação **não é eliminação de dados**. Fundamento jurídico, prazos de retenção, anonimização e eventual eliminação dependem de decisão humana posterior.

O SIGEO-PS é um projeto funcional em evolução, desenvolvido para fins acadêmicos e de portfólio. As principais funcionalidades de autenticação, projetos sociais, inscrições, geolocalização, avaliação, impacto social e IA já estão implementadas.

O sistema ainda não deve ser tratado como uma solução final 100% pronta para produção. Para uso real em produção, recomenda-se reforçar testes, observabilidade, segurança, deploy, documentação de API e revisão de regras de autorização.

## Próximas melhorias

Possíveis evoluções:

- testes automatizados mais amplos;
- documentação Swagger/OpenAPI;
- deploy final e monitoramento;
- variável de ambiente no frontend para configurar a URL da API;
- gráficos mais avançados no módulo de Impacto Social;
- cache e melhorias de performance;
- melhorias adicionais de acessibilidade;
- filtros avançados no mapa;
- recomendações mais inteligentes com IA;
- notificações para participantes e organizadores;
- painel administrativo mais completo;
- otimização de performance e code splitting para reduzir o chunk principal do Vite.

## Licença

Este projeto está sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE) para mais detalhes.

## 🤝 Contribuição
Contribuições são bem-vindas! Sinta-se à vontade para abrir issues ou enviar pull requests focados na melhoria da arquitetura REST ou otimização de consultas geográficas.

## 👨‍💻 Autores
O ecossistema SIGEO-PS está sendo construído em conjunto pelas equipes de Backend e Frontend:

- Backend e Frontend final (GeoDjango, Inscrições e Infraestrutura): **Enio Jr** <br>
Link GitHub(**EnioJr**): https://github.com/EnioJr18 <br>
- Backend (Autenticação e Perfis JWT): **Guilherme Pontes** <br>
Link GitHub(**Guilherme Pontes**): https://github.com/guilhermedopp <br>
- Frontend (Integração de APIs e UI/UX): **Jean Marcos** e **Kelven Eduardo** <br>
Link GitHub(**Jean Marcos**): https://github.com/jeanmcorreia <br>
Link GitHub(**Kelven Eduardo**): https://github.com/Kel3214 <br>
- Engenheiro de Qualidade — **Matheus Henrique** <br>
Link GitHub(**Matheus Henrique**): https://github.com/mhfp1913 <br>
- Tester (QA funcional) — **Entony Richard** <br>
Link GitHub(**Entony Richard**): https://github.com/entonyifal <br>
- Gerente de Projeto — **Victor Galvão** <br>
Link GitHub(**Victor Galvão**): https://github.com/vgalvaoc <br>
