> Registro histórico da Sprint 1. O desenvolvimento foi consolidado na pasta original; consulte ARCHITECTURE.md para a organização atual.

# SIGEO-PS 2.1 — Arquitetura frontend e validação

## Base e preservação

Branch: `refactor/sigeo-ps-2.1-architecture`. Base da main ao iniciar: `3113fa654439ca152cc706cc113043e573ff21d9` (PR #8). Worktree: `C:/Users/enioj/.codex/worktrees/sigeo-2-1/SIGEO`.
O checkout original `C:/Users/enioj/Downloads/Projetos/SIGEO` foi preservado, incluindo comandos administrativos e mudanças locais anteriores. Nenhum commit, push, merge ou deploy foi realizado nesta refatoração. Nenhuma conexão a banco ou plataforma remota foi necessária; apenas `git fetch` de leitura para atualizar a referência main.

## Diagnóstico inicial

`App.jsx` concentrava 970 linhas: estado de sessão/perfil, sincronização entre abas, validação inicial, login/cadastro/logout, busca e inscrições, chat, menu, rotas e markup de cabeçalho/rodapé. O módulo `api.js` tinha 417 linhas combinando transporte e endpoints. Páginas ficavam em `src/pages`, componentes por tipo em `src/components` e vários módulos na raiz. Os testes em `test/` carregavam caminhos absolutos Vite e relativos à árvore anterior. Havia dois estilos globais com 2199 linhas somadas, regras legadas e assets do template.

O backend continua Django/DRF em `back/`: `sigeo_core` compõe settings, URLs, health, manutenção e throttling; `apps/users` reúne identidade, sessão JWT, preferências e processos de privacidade; `apps/events` reúne eventos, inscrições transacionais, avaliações, geocodificação e recomendações; `apps/ai_integration` reúne as integrações de IA. As rotas seguem `/api/users/`, `/api/eventos/`, `/api/ai/` e `/api/admin/privacy-requests/`. Nenhum arquivo backend foi modificado.

## Estrutura anterior e final

Antes: `src/App.jsx`, `api.js`, `authSession.js`, `Chatbot.jsx`, `EventMap.jsx`, `AddressAutocomplete.jsx`, `components/`, `pages/`, `utils/`, `App.css`, `index.css`; testes em `test/`.

```text
front_end/
  src/
    App.jsx                      # composição (60 linhas)
    main.jsx                     # StrictMode, BrowserRouter e CSS global
    app/                         # AppRoutes e useApplication
    layouts/                     # Header (inclui menu local), Footer
    features/
      auth/                      # sessão/refresh JWT, login/cadastro, senha, autorização
      chat/                      # chatbot, histórico, identidade e abertura de recomendações
      enrollments/               # participação, agenda, inscrições e avaliações
      events/                    # catálogo, criação/edição, painel e listagem
      impact/                    # painel e serviço de impacto
      location/                  # mapa, autocomplete e serviço de geocodificação
      preferences/               # formulário/estado/serviço de preferências
      privacy/                   # encerramentos, documentos e fluxo administrativo
      profile/                   # perfil e serviço
      recommendations/           # cards, carregamento e explicação
    shared/
      http/client.js             # URL, JWT, erros e requisição compartilhada
      hooks/useFeedback.js       # temporização e mensagens
      ui/                        # componentes reutilizáveis
      utils/                     # comparações, datas e erros reutilizados
    pages/Home.jsx               # composição transversal
    styles/global.css            # única entrada Tailwind, tokens e estilos globais
    assets/hero.png              # asset efetivamente utilizado
    api.js                       # fachada compatível, sem lógica HTTP
  tests/
    unit/                        # utilitários, renderização e componentes
    integration/                 # contratos API, concorrência/sessão e privacidade
    browser/application.cjs      # regressão local com API totalmente interceptada
```

## Responsabilidades extraídas

- `app/useApplication`: coordena os hooks e as permissões derivadas. Mantém a invalidação de inscrições e recomendações nas transições de identidade por setters estáveis, sem introduzir contexto global desnecessário.
- `features/auth/hooks/useAuthSession`: validação inicial e revalidação, identificação do usuário, `sessionValidationId`, listeners de storage/eventos locais, login, cadastro e logout. A lógica original e o descarte de respostas atrasadas foram preservados.
- `features/auth/authSession`: mantém a fonte única de tokens, single-flight/locks de refresh e invalidação entre abas. O cliente HTTP continua utilizando este mesmo módulo.
- `features/events/hooks/useProjectCatalog`: estado de catálogo e carregamento, consulta inicial, busca e categoria.
- `features/enrollments/hooks/useParticipation`: carregamento das inscrições e ações de inscrição/cancelamento, guarda da identidade em chamadas assíncronas, refresh de dados e de recomendações.
- `features/chat/hooks/useChatSession`: chave da sessão e abertura de um evento recomendado; o chatbot mantém remount pela identidade e seu error boundary.
- `shared/hooks/useFeedback` e `shared/ui/FeedbackToast`: duração/estado das mensagens e apresentação acessível.
- `layouts/Header`: menu mobile e seu estado local; `Footer`: navegação do rodapé.
- `app/AppRoutes`: rotas e autorização, mantendo lazy imports. Os limites de Suspense e erro continuam no App.
- `shared/http/client`: transporte comum e metadados de erro. Cada funcionalidade possui `service.js`; o código de produção importa os serviços diretamente e `api.js` preserva os nomes e aliases existentes para consumidores externos e testes.

## Limpeza e exclusões

Foram excluídos somente `src/assets/react.svg` e `src/assets/vite.svg` por ausência de referência em JSX/JS, imports dinâmicos, CSS, HTML e configurações. `hero.png`, favicon e o sprite público foram preservados. Nenhuma dependência foi adicionada ou removida: as bibliotecas declaradas ainda têm consumidores.

`App.css` e `index.css` foram consolidados em `styles/global.css`, mantendo a ordem da cascata (estilo da aplicação antes das regras finais de acessibilidade) e uma única sequência Tailwind. Foram removidas 222 regras de classes legadas sem consumidores em fontes/HTML e 23 regras exatamente duplicadas no mesmo escopo CSS. As regras restantes e classes geradas por bibliotecas não foram reescritas. Imports mortos das extrações e comentários instrucionais obsoletos foram retirados. Nenhuma documentação histórica foi removida.

Os arquivos antigos de páginas/componentes/testes são movimentações, não exclusões funcionais. O Git pode mostrá-los como deletados e seus destinos como não rastreados até o stage futuro.

## Validação antes e depois

| Verificação | Baseline | Final |
|---|---|---|
| Testes frontend completos | 65 aprovados, 0 falhas | 66 aprovados, 0 falhas, 0 ignorados |
| Lint | aprovado | aprovado, sem warnings |
| Build production | aprovado | aprovado |
| App.jsx | 970 linhas | 60 linhas |
| CSS global (fonte) | 2199 linhas, 2 arquivos | 640 linhas, 1 arquivo |
| Entrada JS (Vite, não total da aplicação) | 254,85 kB / gzip 80,69 kB | 255,12 kB / gzip 81,32 kB |
| Navegação local | não executada antes | aprovada: 36 requests simulados, nenhum erro de página |

Build executado com a URL pública não secreta `VITE_API_URL=https://sigeops.onrender.com/api`; o build não fez chamadas ao backend. O teste novo `serviceContracts.test.js` verifica que todas as funções exportadas pelos dez serviços continuam acessíveis pela fachada, sem duplicidade de propriedade. Todos os testes anteriores foram preservados e seus caminhos atualizados.

Navegação em Chrome headless, desktop 1366×900 e mobile 390×844: redirecionamento anônimo de rota protegida, login participante, mapa lazy montado, recomendações autenticadas, paginação e reset por ordenação, inscrição e feedback, envio ao chatbot, troca de senha com limpeza da sessão, painel organizador, navegação para criação, menu mobile, logout e novo bloqueio de rota protegida. Nenhuma rolagem horizontal ou exceção não tratada observada. O teste bloqueia recursos externos e responde a toda a API localmente: não autentica usuários reais, não gera tokens remotos e não escreve em banco.

### Reproduzir

```powershell
cd front_end
npm test
npm run lint
$env:VITE_API_URL = 'https://sigeops.onrender.com/api'
npm run build
git diff --check
```

Teste de navegador opcional (Playwright fornecido fora das dependências do app): iniciar `npm run dev -- --host 127.0.0.1 --port 5182 --strictPort` com `VITE_API_URL=http://127.0.0.1:5182/api`; em outra janela definir `PLAYWRIGHT_MODULE` como caminho absoluto de uma instalação local de Playwright e executar `npm run test:browser`. O script usa Chrome instalado, fixtures sintéticas e bloqueio de origens externas. Não usar um servidor apontando à produção para este teste.

`git diff --check` final: aprovado. Checagem adicional das fontes novas: sem whitespace ao final de linhas.

## Limitações e riscos

A verificação funcional usa API simulada. Não comprova TLS/CORS reais, renovação real no backend, entrega Gemini, tiles externos ou geocodificação remota. Testes já existentes cobrem refresh single-flight, logout concorrente e isolamento por identidade com mocks. Não foi medida cobertura percentual nem feita alegação de melhora de performance. O bundle de entrada ficou essencialmente estável; a organização favorece manutenção e não representa uma otimização de runtime.

A validação de login/cadastro e suas temporizações preserva as decisões anteriores. Alterações futuras no coordenador devem manter o mesmo módulo de sessão, as guardas de versões e o remount do chatbot. O navegador de regressão evita submissões em produção. As páginas administrativas maiores permanecem na sua feature: uma divisão interna posterior deve ser guiada por alterações reais de responsabilidade, sem redesign.

## Próxima etapa backend (recomendações, não implementadas)

1. Mapear contratos de payload, códigos HTTP e permissões com testes de contrato para os serviços frontend agora explícitos.
2. Separar consultas e serviços das views de eventos, mantendo locks/transações de inscrição e promoção no serviço existente.
3. Organizar processos de privacidade por etapas de domínio sem remover auditoria, controle de versão e permissões já existentes.
4. Manter prompts/integradores de IA separados da elegibilidade e pontuação determinística; exercitar fallback e limites com mocks.
5. Executar a suíte backend exclusivamente em PostgreSQL/PostGIS isolado antes de qualquer mudança de implementação.

## Inventário de arquivos movidos e consolidados

| Origem | Destino / justificativa |
|---|---|
| `front_end/src/AddressAutocomplete.jsx` | `front_end/src/features/location/AddressAutocomplete.jsx` |
| `front_end/src/App.css` | `front_end/src/styles/global.css (consolidação)` |
| `front_end/src/Chatbot.jsx` | `front_end/src/features/chat/Chatbot.jsx` |
| `front_end/src/EventMap.jsx` | `front_end/src/features/location/EventMap.jsx` |
| `front_end/src/accountDeletion.js` | `front_end/src/features/privacy/accountDeletion.js` |
| `front_end/src/assets/react.svg` | `Excluído: template sem referências estáticas ou dinâmicas` |
| `front_end/src/assets/vite.svg` | `Excluído: template sem referências estáticas ou dinâmicas` |
| `front_end/src/authSession.js` | `front_end/src/features/auth/authSession.js` |
| `front_end/src/chatHistory.js` | `front_end/src/features/chat/chatHistory.js` |
| `front_end/src/components/account/ClosureRequestPanel.jsx` | `front_end/src/features/privacy/components/ClosureRequestPanel.jsx` |
| `front_end/src/components/account/PasswordChangeForm.jsx` | `front_end/src/features/auth/components/PasswordChangeForm.jsx` |
| `front_end/src/components/account/closurePanelFlow.js` | `front_end/src/features/privacy/components/closurePanelFlow.js` |
| `front_end/src/components/account/closurePresentation.js` | `front_end/src/features/privacy/components/closurePresentation.js` |
| `front_end/src/components/auth/ProtectedRoute.jsx` | `front_end/src/features/auth/components/ProtectedRoute.jsx` |
| `front_end/src/components/events/EventCard.jsx` | `front_end/src/features/events/components/EventCard.jsx` |
| `front_end/src/components/preferences/PreferenciasParticipante.jsx` | `front_end/src/features/preferences/components/PreferenciasParticipante.jsx` |
| `front_end/src/components/preferences/preferenceState.js` | `front_end/src/features/preferences/components/preferenceState.js` |
| `front_end/src/components/recommendations/RecomendacaoCard.jsx` | `front_end/src/features/recommendations/components/RecomendacaoCard.jsx` |
| `front_end/src/components/recommendations/RecomendacoesParticipante.jsx` | `front_end/src/features/recommendations/components/RecomendacoesParticipante.jsx` |
| `front_end/src/components/ui/Button.jsx` | `front_end/src/shared/ui/Button.jsx` |
| `front_end/src/components/ui/ConfirmDialog.jsx` | `front_end/src/shared/ui/ConfirmDialog.jsx` |
| `front_end/src/components/ui/EmptyState.jsx` | `front_end/src/shared/ui/EmptyState.jsx` |
| `front_end/src/components/ui/Input.jsx` | `front_end/src/shared/ui/Input.jsx` |
| `front_end/src/components/ui/LoadingState.jsx` | `front_end/src/shared/ui/LoadingState.jsx` |
| `front_end/src/components/ui/RouteErrorBoundary.jsx` | `front_end/src/shared/ui/RouteErrorBoundary.jsx` |
| `front_end/src/components/ui/useDialogFocus.js` | `front_end/src/shared/ui/useDialogFocus.js` |
| `front_end/src/eventDeletion.js` | `front_end/src/features/events/eventDeletion.js` |
| `front_end/src/index.css` | `front_end/src/styles/global.css (consolidação)` |
| `front_end/src/pages/Cadastro.jsx` | `front_end/src/features/auth/pages/Cadastro.jsx` |
| `front_end/src/pages/CriarEvento.jsx` | `front_end/src/features/events/pages/CriarEvento.jsx` |
| `front_end/src/pages/DashboardImpacto.jsx` | `front_end/src/features/impact/pages/DashboardImpacto.jsx` |
| `front_end/src/pages/DocumentosLegais.jsx` | `front_end/src/features/privacy/pages/DocumentosLegais.jsx` |
| `front_end/src/pages/EncerramentosAdmin.jsx` | `front_end/src/features/privacy/pages/EncerramentosAdmin.jsx` |
| `front_end/src/pages/ListaInscritos.jsx` | `front_end/src/features/events/pages/ListaInscritos.jsx` |
| `front_end/src/pages/Login.jsx` | `front_end/src/features/auth/pages/Login.jsx` |
| `front_end/src/pages/PainelOrganizador.jsx` | `front_end/src/features/events/pages/PainelOrganizador.jsx` |
| `front_end/src/pages/PainelParticipante.jsx` | `front_end/src/features/enrollments/pages/PainelParticipante.jsx` |
| `front_end/src/pages/Perfil.jsx` | `front_end/src/features/profile/pages/Perfil.jsx` |
| `front_end/src/pages/Projetos.jsx` | `front_end/src/features/events/pages/Projetos.jsx` |
| `front_end/src/pages/closureAdminPresentation.js` | `front_end/src/features/privacy/pages/closureAdminPresentation.js` |
| `front_end/src/utils/eventos.js` | `front_end/src/shared/utils/eventos.js` |
| `front_end/src/utils/inscricoesRecebidas.js` | `front_end/src/shared/utils/inscricoesRecebidas.js` |
| `front_end/src/utils/projectListing.js` | `front_end/src/shared/utils/projectListing.js` |
| `front_end/test/accountDeletion.test.js` | `front_end/tests/unit/accountDeletion.test.js` |
| `front_end/test/chatHistory.test.js` | `front_end/tests/unit/chatHistory.test.js` |
| `front_end/test/closureAdmin.test.js` | `front_end/tests/integration/closureAdmin.test.js` |
| `front_end/test/closurePanelIntegration.test.js` | `front_end/tests/integration/closurePanelIntegration.test.js` |
| `front_end/test/closurePresentation.test.js` | `front_end/tests/unit/closurePresentation.test.js` |
| `front_end/test/closureRequests.test.js` | `front_end/tests/integration/closureRequests.test.js` |
| `front_end/test/demoEvents.test.js` | `front_end/tests/unit/demoEvents.test.js` |
| `front_end/test/eventDeletion.test.js` | `front_end/tests/unit/eventDeletion.test.js` |
| `front_end/test/eventos.test.js` | `front_end/tests/unit/eventos.test.js` |
| `front_end/test/jwtSession.test.js` | `front_end/tests/integration/jwtSession.test.js` |
| `front_end/test/privacyFlows.test.js` | `front_end/tests/integration/privacyFlows.test.js` |
| `front_end/test/projectListing.test.js` | `front_end/tests/unit/projectListing.test.js` |
| `front_end/test/renderSafety.test.js` | `front_end/tests/unit/renderSafety.test.js` |
| `front_end/test/sprint5Documents.test.js` | `front_end/tests/unit/sprint5Documents.test.js` |
| `front_end/test/uiSprint4.test.js` | `front_end/tests/unit/uiSprint4.test.js` |
| `front_end/test/viteConfig.test.js` | `front_end/tests/unit/viteConfig.test.js` |

## Arquivos novos de arquitetura

- `front_end/src/app/AppRoutes.jsx`
- `front_end/src/app/useApplication.js`
- `front_end/src/features/auth/hooks/useAuthSession.js`
- `front_end/src/features/auth/service.js`
- `front_end/src/features/chat/hooks/useChatSession.js`
- `front_end/src/features/chat/service.js`
- `front_end/src/features/enrollments/hooks/useParticipation.js`
- `front_end/src/features/enrollments/service.js`
- `front_end/src/features/events/hooks/useProjectCatalog.js`
- `front_end/src/features/events/service.js`
- `front_end/src/features/impact/service.js`
- `front_end/src/features/location/service.js`
- `front_end/src/features/preferences/service.js`
- `front_end/src/features/privacy/service.js`
- `front_end/src/features/profile/service.js`
- `front_end/src/features/recommendations/service.js`
- `front_end/src/layouts/Footer.jsx`
- `front_end/src/layouts/Header.jsx`
- `front_end/src/shared/hooks/useFeedback.js`
- `front_end/src/shared/http/client.js`
- `front_end/src/shared/ui/FeedbackToast.jsx`
- `front_end/src/styles/global.css`
- `front_end/tests/browser/application.cjs`
- `front_end/tests/integration/serviceContracts.test.js`

Modificados na posição original: `front_end/package.json` (organização da suíte e runner browser), `src/App.jsx`, `src/main.jsx`, `src/api.js` e `src/pages/Home.jsx` (imports e formatação). Os destinos movidos também tiveram imports atualizados e formatação padronizada. `package-lock.json`, configurações de build e dependências não mudaram.

<details><summary>Seletores legados removidos por ausência de referência</summary>

```text
.site-header
.brand
.brand-mark
.nav-links
.nav-links a
.nav-links a:hover
.nav-actions
.btn-small
.btn-primary
.btn-primary:hover
.btn-light
.btn-blue
.btn-dark-green
.btn-wide
.hero
.hero-inner
.hero h1
.hero p
.hero-actions,

  .cta-actions
.map-section,

  .events-section
.section-heading h2
.section-heading p
.centered
.centered h2
.map-wrap
.map-card
.water
.land
.map-card::after
.city-one
.city-two
.city-three
.yellow
.pink
.pin-one
.pin-two
.pin-three
.pin-four
.pin-five
.pin-six
.map-panel
.stats-row
.project-mini
.avatar
.project-mini strong
.project-mini p,

  .map-list
.map-list
.full-map
.map-toast
.categories-section
.category-grid
.category-card
.category-card h3
.category-card p
.category-icon
.category-icon.purple
.events-head
.events-head a
.event-grid
.event-card
.event-image
.image-health
.image-education
.image-food
.event-body
.event-meta
.event-meta span
.event-body h3
.event-body p
.cta-inner
.cta-actions
.footer-grid
.footer-brand
.footer-grid div:not(:first-child) a
.nav-links
.map-panel
.map-wrap
.category-grid,

    .event-grid,

    .footer-grid
.events-head
.nav-actions
.login-link
.nav-links
.hero
.hero h1
.map-card
.map-toast
.full-map
.category-grid,

    .event-grid,

    .footer-grid
.category-card
.cta-actions
.footer-grid
.hero-actions,

.cta-actions
.map-section,

.events-section
.section-heading h2
.section-heading p
.centered
.centered h2
.map-wrap
.map-card
.water
.land
.map-card::after
.city-one
.city-two
.city-three
.yellow
.pink
.pin-one
.pin-two
.pin-three
.pin-four
.pin-five
.pin-six
.map-panel
.stats-row
.project-mini
.avatar
.project-mini strong
.project-mini p,

.map-list
.map-list
.full-map
.map-toast
.categories-section
.category-grid
.category-card
.category-card:hover
.category-card h3
.category-card p
.category-icon
.category-icon.purple
.events-head
.events-head a
.event-grid
.event-card
.event-image
.image-health
.image-education
.image-food
.event-body
.event-meta
.event-meta span
.event-body h3
.event-body p
.events-feedback
.cta-inner
.cta-actions
.footer-grid
.footer-brand
.footer-grid div:not(:first-child) a
.nav-links
.map-panel
.map-wrap
.category-grid,

  .event-grid,

  .footer-grid
.events-head
.nav-actions
.login-link
.nav-links
.hero
.hero h1
.map-card
.map-toast
.full-map
.category-grid,

  .event-grid,

  .footer-grid
.category-card
.cta-actions
.footer-grid
.create-event-section
.create-event-header
.create-event-grid
.create-event-panel
.create-event-badge
.create-event-panel h3
.create-event-panel p
.create-event-panel ul
.event-form
.form-grid
.form-span-2
.event-form label
.event-form input,

.event-form select,

.event-form textarea
.event-form textarea
.event-form input:focus,

.event-form select:focus,

.event-form textarea:focus
.form-feedback
.event-form-actions
.login-page
.login-shell
.login-copy
.login-brand
.login-copy-content
.login-kicker
.login-copy h1
.login-copy p
.login-highlights
.login-highlights span
.login-card
.login-card-head span
.login-card-head h2
.login-card label
.login-card input
.login-card select
.login-card input:focus
.login-card select:focus
.login-card-links
.login-card-links a:hover
.register-page
.register-shell
.register-copy
.register-card
.create-event-grid
.login-page
.login-shell
.login-copy
.login-card
.register-copy,

  .register-card
.form-grid
.form-span-2
.login-page
.login-shell
.login-copy
.login-copy h1
.login-card
.login-card-links
.nav-links
```
</details>
