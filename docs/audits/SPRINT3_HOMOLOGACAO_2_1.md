# Sprint 3 — Homologação integrada SIGEO-PS 2.1

## Escopo e isolamento

A homologação partiu da branch `refactor/sigeo-ps-2.1-architecture`, HEAD `c2ed0df2e84d167c0bab28fe861264921aec98db`, com working tree inicialmente limpo. A branch de segurança permaneceu em `13faa4fd959051020004c85c8a9cd5b3941961dc`.

PostGIS, Redis e Django usaram contêineres temporários próprios, na rede `sigeo-sprint3-isolated`, com banco `sigeo_ps_test` e dados sintéticos. O frontend foi iniciado localmente com URL da API isolada. Os serviços persistentes de desenvolvimento não foram reutilizados. O esquema foi conferido exclusivamente no banco descartável; o comando migrate informou que não havia migrations pendentes.

## Verificações da primeira execução

- Backend: 324 testes e 133 subtestes aprovados, 253 avisos do WhiteNoise referentes à ausência de `staticfiles` no bind mount de teste; PostGIS e Redis isolados.
- Frontend: 65 de 66 testes passaram. O teste de ordenação em `front_end/tests/unit/projectListing.test.js` usa datas fixas de dezembro de 2026, que deixaram de ser futuras. A condição já existia antes desta sprint.
- Lint frontend: aprovado.
- Build frontend: aprovado com URL HTTPS fictícia; o build com URL local HTTP foi rejeitado pela validação de produção, como previsto pela configuração atual.
- `manage.py check` isolado: aprovado.
- `docker compose --profile test config --quiet` e `git diff --check`: aprovados.
- API local real: cadastro e login sintéticos; criação, edição, listagem e detalhe de projeto; inscrição confirmada, lista de espera, cancelamento e promoção persistida; perfil, preferências e recomendações; troca de senha e rejeição do token anterior; logout; avaliação de evento histórico elegível; listagem administrativa autorizada e bloqueio de participante.
- Chatbot: fallback local sem chave Gemini confirmado.

## Limitações da primeira execução

O navegador integrado falhou ao iniciar em duas tentativas. Portanto, cadastro e demais fluxos pela interface, proteção de rotas, paginação e filtros visuais, painéis, navegação por teclado, responsividade, mapa e geocodificação visual não foram homologados. A API foi testada diretamente, o que não comprova a integração da interface.

Uma tentativa de criar projeto com endereço textual sintético acionou o fluxo externo de geocodificação e retornou endereço não encontrado; não foi uma validação completa do Nominatim. A criação subsequente usou coordenadas sintéticas. Gemini externo não foi testado; apenas o fallback foi verificado.

O teste de frontend com data fixa requer estabilização e nova execução. Não foi corrigido aqui porque a falha é anterior à refatoração em homologação. Não houve correções funcionais nesta sprint.

Após as verificações, os três contêineres, seu armazenamento descartável e a rede criados para a sprint foram encerrados/removidos; os serviços locais preexistentes foram preservados. Não houve operação no Neon, deploy, commit, push ou merge.

## Parecer anterior à continuação

**Ainda não recomendar PR para main como homologado:** estabilizar o teste temporal e concluir a homologação visual integrada em navegador, incluindo os fluxos que ficaram pendentes. Os resultados de API e testes backend não substituem essas verificações.

## Continuação da homologação

O teste de ordenação passou a controlar o relógio em 01/12/2026 nos dois casos que utilizam classificação de eventos futuros. Foram preservadas as asserções existentes e a lógica de produção não foi alterada. A suíte frontend foi repetida: **66 testes aprovados, nenhum falho**. Lint e build também passaram. O build usou uma URL HTTPS fictícia; houve aviso de versão antiga dos dados do Browserslist e avisos de porta WebSocket em uso durante testes, sem falha dos comandos.

Foi criado um novo ambiente descartável, com PostGIS/Redis isolados e backend e frontend locais. O destino foi conferido como `sigeo_ps_test` na rede temporária antes da preparação do esquema. Foram criados dois usuários e 14 projetos sintéticos. Migrations foram aplicadas somente nesse banco descartável.

O navegador integrado voltou a falhar na inicialização. Para contornar a limitação, foi usado o Chrome local em perfil temporário, sem interceptar ou simular a API. Foram verificadas:

- Proteção de `/perfil` antes do login e após logout.
- Login de participante e organizador e logout pelo menu mobile.
- Listagem de 14 projetos da API, primeira e segunda páginas, retorno à anterior, busca e filtro de categoria combinados.
- Abertura de detalhes e inscrição confirmada com resposta da API real.
- Perfil, painel do participante com inscrição e painel do organizador.
- Listagem mobile sem rolagem horizontal e primeiro avanço de foco por teclado.

Tiles do OpenStreetMap, Nominatim e Gemini foram bloqueados no Chrome durante a automação. Esses provedores não foram homologados nesta continuação. A checagem de teclado e responsividade foi pontual e não constitui auditoria completa de acessibilidade; os fluxos anteriores de avaliação, cancelamento, lista de espera, recomendações, troca de senha e permissão administrativa foram exercitados pela API, não repetidos visualmente. O resultado backend de 324 testes e 133 subtestes é da execução isolada anterior desta sprint, não de uma nova execução nesta continuação.

Ao término, os contêineres, seus volumes anônimos e a rede desta execução foram removidos. O processo Vite e os perfis temporários do Chrome foram encerrados. Os serviços persistentes de desenvolvimento foram preservados. Não houve acesso ao Neon, commit, push, merge ou deploy.

## Parecer atualizado

Há evidência suficiente para **preparar um PR para revisão**, com as limitações acima explicitadas. O PR não equivale a autorização de merge ou publicação e a navegação por teclado, acessibilidade e integrações externas não foram verificadas integralmente.