# 🌍 SIGEO-PS 2.0

**Sistema de Informação Geográfica de Projetos Sociais**

O SIGEO-PS conecta pessoas interessadas em participar de ações sociais a organizadores de eventos. Reúne projetos em um mapa, gerencia inscrições e lista de espera, e sugere oportunidades de acordo com as preferências de cada participante.

## 🔗 Acesse o projeto

- **Site oficial:** [sigeo-ps.vercel.app](https://sigeo-ps.vercel.app)
- **Backend publicado:** [sigeops.onrender.com](https://sigeops.onrender.com). O health check `/api/health/` pertence à versão 2.0 e deve ser verificado após a atualização coordenada.

O frontend é hospedado na Vercel; a API Django, no Render; o banco PostgreSQL/PostGIS, no Neon; e o Redis, no Render Key Value. O código também pode ser executado localmente com Docker Compose.

> **Demonstração acadêmica:** eventos identificados como demonstrativos são fictícios. Inscrições nesses eventos não representam compromissos presenciais. Essa identificação não se aplica automaticamente aos registros antigos do site.

## ✨ O que a plataforma oferece

| Perfil | Recursos principais |
| --- | --- |
| 👤 Participante | Explorar projetos, filtrar por causa, visualizar mapa, configurar preferências, receber recomendações, inscrever-se, acompanhar lista de espera e avaliar eventos realizados. |
| 🤝 Organizador | Criar e gerenciar eventos, informar local e vagas, acompanhar inscrições e consultar indicadores. |
| 🛡️ Administração | Gerenciar recursos administrativos conforme permissões específicas e trilhas de auditoria. Fluxos sensíveis de encerramento de contas têm bloqueios operacionais próprios. |

- **Inscrições:** vagas são controladas no backend. Quando um evento lota, novas inscrições entram na lista de espera. Cancelar uma inscrição confirmada pode promover a pessoa pendente mais antiga.
- **Recomendações:** um motor determinístico calcula compatibilidade usando preferências, elegibilidade e informações dos eventos. Eventos passados e cancelados ficam fora das recomendações. O Gemini pode explicar o resultado, com tratamento de falhas.
- **Localização:** mapa com Leaflet e busca de endereços pelo backend, usando Nominatim/OpenStreetMap e cache.
- **Assistente:** chatbot e apoio à escrita de descrições de eventos por meio de integração com Gemini.
- **Privacidade:** preferências são individuais; operações de conta e dados pessoais seguem permissões e controles específicos.

## 🛠️ Tecnologias

| Camada | Tecnologias |
| --- | --- |
| Interface | React 19, Vite 8, Tailwind CSS 3, React Router, Leaflet, Lucide |
| API | Python, Django 6, Django REST Framework, GeoDjango, Simple JWT |
| Dados | PostgreSQL/PostGIS e Redis |
| IA e geocodificação | Gemini (`google-genai`) e Nominatim |
| Operação | Docker Compose, Render e Vercel |

## 🧱 Como funciona

```text
Navegador → React/Vite (Vercel)
                │ HTTPS + JWT
                ▼
          Django/DRF (Render)
           ├─ PostgreSQL/PostGIS (Neon): contas, eventos e inscrições
           ├─ Redis (Render Key Value): cache e limites de requisição
           ├─ Gemini: recursos de IA
           └─ Nominatim: busca de endereços
```

O frontend consome a API sob o prefixo `/api`. O backend concentra autorização e regras de negócio; a interface não decide vagas, permissões ou pontuações de recomendação. Em produção, `VITE_API_URL` deve apontar para a URL HTTPS da API **terminada em `/api`**.

## 📁 Estrutura do repositório

```text
back/
  apps/users/            # Contas, perfis, preferências e privacidade
  apps/events/           # Eventos, inscrições, avaliações e recomendações
  apps/ai_integration/   # Chatbot, descrições e explicações
  sigeo_core/            # Configurações, URLs e infraestrutura Django
  Dockerfile
  requirements.txt
  tests/                # users, events, ai_integration e core
front_end/
  src/app/              # Composição, rotas e coordenação
  src/layouts/          # Cabeçalho, menu mobile e rodapé
  src/features/         # Páginas, hooks e serviços por funcionalidade
  src/shared/           # HTTP, componentes e utilitários reutilizáveis
  tests/                # Testes unitários, integração e navegador
docs/
  architecture/         # Arquitetura atual e registro da Sprint 1
  development/          # Ambiente e comandos de testes
  deployment/           # Runbook de atualização controlada
  audits/               # Auditorias e homologação históricas
compose.yaml             # Ambiente local
```

## 🚀 Execução local

Requisitos: Docker Desktop com Compose. Na raiz do repositório:

```powershell
docker compose up --build -d
docker compose ps
```

Abra [localhost:5173](http://localhost:5173). A API local fica em [localhost:8000/api/health/](http://localhost:8000/api/health/). O Compose publica as portas locais somente em `127.0.0.1` e usa PostgreSQL/PostGIS e Redis próprios.

As migrations **não são aplicadas automaticamente** no build ou na inicialização. Para preparar um banco local novo:

```powershell
docker compose exec backend python manage.py check
docker compose exec backend python manage.py migrate
```

Para encerrar preservando o volume de dados:

```powershell
docker compose down
```

### Frontend fora do Compose

Com a API local ativa, na pasta `front_end`:

```powershell
npm ci
$env:VITE_API_URL = "http://localhost:8000/api"
npm run dev
```

O Vite usa a porta 5173 por padrão. `VITE_API_URL` é uma configuração pública de build; não coloque segredos em variáveis `VITE_`.

### Backend no Windows, dados no Docker

O modo híbrido mantém PostGIS e Redis no Compose e executa Django no Windows. Use somente conexões locais:

```powershell
docker compose up -d db redis
cd back
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SIGEO_ENV = "development"
$env:DATABASE_URL = "postgis://<usuario-local>:<senha-local>@127.0.0.1:5432/sigeo_ps"
$env:REDIS_URL = "redis://127.0.0.1:6379/0"
python manage.py runserver 127.0.0.1:8000
```

Substitua os marcadores pelas credenciais do seu Compose local. Dependências geoespaciais nativas precisam estar disponíveis no Windows para executar GeoDjango fora do container.

## ⚙️ Configuração por ambiente

| Ambiente | Configuração essencial |
| --- | --- |
| Desenvolvimento | `SIGEO_ENV=development`, banco e Redis locais. |
| Compose | `SIGEO_ENV=docker`; serviços internos `db` e `redis`. |
| Testes | `DJANGO_SETTINGS_MODULE=sigeo_core.test_settings` e banco isolado `sigeo_ps_test`. |
| Produção | `SIGEO_ENV=production`, `DEBUG=False`, `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `ALLOWED_HOSTS` e `CORS_ALLOWED_ORIGINS` explícitos. |

Em produção, revise TLS, proxy HTTPS, PostGIS, Redis privado, domínio da API e origens CORS antes de publicar. Segredos ficam fora do Git. O backend usa JWT Bearer para a API e limita chamadas sensíveis por usuário e IP; o Redis compartilhado sustenta esses limites. O endpoint `/api/health/` verifica banco e Redis.

Migrations de produção, pausa de gravações, backup, publicação manual e recuperação têm ordem e critérios próprios no [runbook de release](docs/deployment/RELEASE_SIGEO_2_0.md). O README não substitui essas aprovações. A autorização e execução de encerramentos administrativos continuam sujeitas aos bloqueios jurídicos e operacionais descritos no runbook.

## 🧪 Testes e verificações

Para testar o backend sem reutilizar bancos persistentes, siga o [roteiro com PostgreSQL/PostGIS e Redis descartáveis](docs/development/DEVELOPMENT.md#suíte-backend-em-recursos-descartáveis). Ele documenta a coleta por pytest e Django, a execução completa e os checks sem tocar no ambiente de desenvolvimento.

No frontend:

```powershell
cd front_end
npm test
npm run lint
$env:VITE_API_URL = 'https://sigeops.onrender.com/api'
npm run build
```

Os testes backend usam um banco dedicado; não execute a suíte apontando para Neon ou para um banco com dados que deseja preservar. O comando `git diff --check` ajuda a conferir formatação antes de uma revisão.

## 📌 Estado e limites da demonstração

O SIGEO-PS 2.0 tem frontend e backend separados. Uma atualização do site na Vercel não comprova que o serviço Render e o esquema Neon receberam a mesma versão. A publicação coordenada depende da verificação das revisões, das migrations e dos critérios do [runbook](docs/deployment/RELEASE_SIGEO_2_0.md).

A massa preparada para a apresentação acadêmica inclui **quatro contas demonstrativas e 16 eventos**, com cenários de inscrição, espera, cancelamento, avaliação e recomendações. A carga de produção exige validação inequívoca do destino, execução prévia em dry-run e autorização específica; o comando local de testes não permite gravar em produção. Eventos preexistentes são preservados e sua origem não é presumida.

## 📄 Licença
Este projeto está sob a licença MIT. Veja o arquivo LICENSE para mais detalhes.


## 🤝 Contribuição
Contribuições são bem-vindas! Sinta-se à vontade para abrir issues ou enviar pull requests.

## 🧑🏻‍💻 Autores
* **Enio Jr.**
* **David Gabriel**
* **Guilherme Pontes**
* **Entony Richard**
* **Matheus Henrique**
* **Kelven Eduardo**


**Desenvolvido para fins de acadêmicos e portfólio desenvolvido por Enio Jr. e Equipe 🤝🧑🏻‍💻**

A organização da versão 2.1 está documentada em [Arquitetura](docs/architecture/ARCHITECTURE.md) e [Desenvolvimento](docs/development/DEVELOPMENT.md). Os registros históricos continuam em `docs/audits/` e `docs/deployment/`.
