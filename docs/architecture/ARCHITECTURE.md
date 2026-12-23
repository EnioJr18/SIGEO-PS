# Arquitetura SIGEO-PS 2.1

O SIGEO-PS é um monólito modular Django/DRF com frontend React/Vite independente. A versão 2.1 reorganiza responsabilidades e preserva os contratos REST e o schema 2.0. A origem acadêmica, os autores e as contribuições continuam registrados no README e nos documentos históricos.

## Estrutura

```text
back/
  apps/
    users/
      models.py, serializers.py, permissions.py, jwt_auth.py
      views/                 # authentication, profile, preferences, privacy
      admin_views.py         # adaptadores administrativos com permissões próprias
      services/
        accounts.py          # exclusão direta protegida, locks e rollback
        privacy/
          requests.py        # solicitações, transições, versões e auditoria
          preparation.py     # inventário, comunicação e preparação operacional
          execution.py       # elegibilidade, segregação de funções e execução
    events/
      models.py, serializers.py, views.py, permissions via users
      selectors.py           # consultas geográficas, inscrições recebidas e indicadores
      services/enrollments.py # inscrição/cancelamento, vagas e promoção transacional
      recommendations.py     # elegibilidade e pontuação determinística
      geocoding.py           # integração Nominatim com cache e rate limit
      management/commands/   # comandos históricos preservados, nunca execução implícita
    ai_integration/
      serializers.py, views.py
      services/
        client.py            # configuração, cliente Gemini, timeout e fechamento
        exceptions.py        # categorias de falha
        chatbot.py           # intenção, contexto autorizado, prompt e fallback
        descriptions.py      # sugestão, sanitização, truncamento e fallback local
        explanations.py      # explicação baseada em fatos calculados pelo backend
  sigeo_core/                # settings, URLs, HTTP security, throttling, health e manutenção
  tests/{users,events,ai_integration,core}/
front_end/
  src/{app,layouts,features,shared,pages,styles,assets}/
  tests/{unit,integration,browser}/
docs/{architecture,development,deployment,audits}/
```

## Camadas e dependências

- Views recebem HTTP, aplicam permissions, usam serializers e coordenam a resposta. Código de usuário está separado por responsabilidade em `users/views/`; a interface pública do pacote mantém os nomes importados pelas URLs.
- Serializers representam dados, validam entradas e aplicam normalizações já existentes. Validações de senha e atualizações parciais de preferências continuam dentro do lock de usuário quando esse lock é necessário para a consistência.
- Permissions controlam acesso a endpoints, perfis e permissões Django administrativas. Um perfil `admin` não substitui exigências de `is_staff` e permissões específicas.
- Services representam casos de uso e operações transacionais. `services/privacy` preserva a máquina de estados, `expected_version`, conflitos 409, auditoria e segregação de funções. O serviço de exclusão protege relações e mantém `perform_destroy` dentro da transação para preservar o contrato e o rollback do endpoint.
- Selectors utilizam diretamente o ORM para consultas e agregações que ficaram grandes nas views. Eles preservam o escopo autorizado e os mesmos erros de validação de parâmetros. Não são repositories e não substituem o ORM.
- Models continuam responsáveis por relações, constraints e invariantes persistentes. Nenhuma migration histórica foi movida, gerada ou alterada.
- Integrações encapsulam comunicação externa. O motor determinístico de recomendações continua em `events/recommendations.py` e não depende de Gemini. O chatbot recebe apenas o contexto autorizado preparado no backend.
- Core contém responsabilidades transversais; regras de eventos e privacidade permanecem em seus domínios.

## Fluxos preservados

1. HTTP → throttling/autenticação JWT → permission → serializer → serviço/selector → ORM ou integração → serializer/resposta.
2. Inscrição/cancelamento bloqueia o usuário e o evento na ordem já estabelecida, respeita a unicidade e promove o pendente mais antigo na mesma transação. A referência pública `apps.events.services` continua exportando os casos de uso; consumidores internos utilizam o módulo especializado.
3. JWT compara `session_version`; troca de senha mantém a validação e o incremento sob lock. A revogação de refresh e suas respostas HTTP permanecem iguais.
4. Encerramento usa serviços de solicitação/preparação/execução com locks e eventos atômicos. Autorização e execução não são acionadas automaticamente por leitura de previews.
5. Gemini é chamado apenas após validação. Cliente, prompts e fallbacks têm módulos distintos; as exceções não incluem valores secretos nos logs públicos. Os testes de integração externa usam mocks.

## Frontend

`App.jsx` compõe layout, rotas e limites de erro/Suspense. `app/useApplication` coordena hooks de autenticação, catálogo, inscrições, feedback e sessão do chatbot. `features/*/service.js` define operações da API; `shared/http/client.js` centraliza transporte e sessão, e `src/api.js` mantém compatibilidade. Lazy loading, sincronização entre abas e guardas de respostas atrasadas são preservados. O [registro da Sprint 1](FRONTEND_SPRINT1_2_1.md) contém o inventário frontend.

## Compatibilidade e limites

`apps/users/views.py`, `apps/events/services.py` e `apps/ai_integration/services.py` passaram a pacotes com interfaces públicas. Mocks devem apontar para o módulo que consulta a dependência: por exemplo, `apps.ai_integration.services.chatbot._generate_content`. Os serviços de privacidade agora são importados de `apps.users.services.privacy`.

O app instalado `apps.impact` foi removido por conter apenas quatro arquivos vazios, sem modelos, migrations ou rotas. Seu nome não era dependência de migrations, e não havia content types nesse app no banco descartável. Os indicadores continuam no endpoint `/api/eventos/impacto-social/`, calculados pelo selector de eventos. Não foi feito saneamento de content types em nenhum banco persistente.

Documentação operacional histórica está em [deployment](../deployment/RELEASE_SIGEO_2_0.md) e [audits](../audits/PREMERGE_AUDITORIA.md). A reorganização não constitui aprovação jurídica nem autorização para produção. Consulte [Desenvolvimento](../development/DEVELOPMENT.md) para execução e testes seguros.
