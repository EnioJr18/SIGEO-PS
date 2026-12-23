# SIGEO-PS 2.0 — auditoria e adequação pré-merge

Data: 12/12/2026. Escopo: inspeção das branches locais, correções de configuração demonstráveis e validação isolada. **Nenhum ambiente remoto de aplicação foi consultado ou alterado.** O parecer abaixo distingue preparação de PR/merge de publicação. Na validação final, o responsável confirmou que o serviço Render usa Docker com `Root Directory=back`, `Dockerfile Path=./Dockerfile`, `Docker Build Context=.` e Auto-Deploy em commit; as variáveis e o Redis foram informados como configurados, sem leitura dos valores reais.

## Estado e divergências

- Branch: `evolucao/sigeo-ps-2.0`; HEAD inicial e final: `f2b4df51bbfd7b3fd35223d0c3b14e49f783f02e`. A `main` local está em `133e15ba7d8ef6d691e5649e3e25d3c872af8d54`, que é também o merge-base. A `main` não tem commits exclusivos a conciliar; não houve merge.
- O working tree inicial já tinha 19 arquivos modificados e 8 entradas não rastreadas da Sprint 5. Foram preservados. As mudanças desta auditoria estão identificadas abaixo; nenhuma foi commitada.
- A comparação de commits aponta 129 arquivos alterados, com mudanças substanciais em autenticação, permissões, inscrições, encerramento, recomendações e interface. `back/Dockerfile` e `front_end/vercel.json` eram iguais nas duas branches antes desta auditoria. O único arquivo versionado presente apenas na `main` e ausente na evolução é o `requirements.txt` da raiz, cuja exclusão já existia no working tree/branch e **não foi revertida**. O `back/requirements.txt` existe e é usado pelo Dockerfile. A configuração Docker do Render informada pelo responsável torna a ausência do arquivo da raiz irrelevante para **esse serviço**, mas a exclusão deve permanecer visível na revisão do PR.

## Correções locais desta auditoria

1. `back/sigeo_core/settings.py`: definiu `STATIC_ROOT`; `back/Dockerfile`: coleta estáticos no build e usa `PORT` com padrão local 10000 para o Gunicorn. Corrige a ausência demonstrada de assets do Django Admin com `DEBUG=False`. `.gitignore` ignora o resultado local de `collectstatic`.
2. `back/sigeo_core/health.py` e `urls.py`: `GET /api/health/` devolve 200 quando PostgreSQL e Redis respondem, e 503 genérico caso contrário, sem expor detalhes de conexão. `test_health.py` cobre sucesso e falhas de cada dependência.
3. `front_end/vite.config.js`: o build de produção agora exige que `VITE_API_URL` HTTPS termine em `/api`, conforme o contrato da API; `test/viteConfig.test.js` cobre URL sem prefixo ou com caminho incorreto.
4. `back/tests/users/test_premerge_migration.py`: ensaia o esquema da `main` (`users.0002`, `events.0008`) com usuário, evento, inscrição e avaliação sintéticos, depois aplica a cadeia 2.0 e verifica preservação dos registros e valores padrão. Executa **somente** em `sigeo_ps_test`.
5. `README.md`: documenta contexto do Docker no Render, estáticos, health check e caminho para esta auditoria.

Não foram alteradas regras de negócio nem documentos jurídicos. Nenhum provedor foi migrado.

## Compatibilidade por camada

| Camada | Evidência local | Condição para implantação |
| --- | --- | --- |
| Vercel | `front_end/vercel.json` mantém rewrite SPA; Vite gera build com `VITE_API_URL=https://api.example.invalid/api`; API usa Bearer JWT e trata falhas de rede/HTTP. A URL da API não inclui segredo. | Configurar a URL pública HTTPS correta em cada ambiente de build. Autorizar somente as origens Vercel necessárias no backend; previews precisam de decisão explícita. Verificar redirecionamentos autenticados na URL real. |
| Render | A configuração Docker com raiz/contexto `back` foi confirmada pelo responsável. O Dockerfile usa Python 3.13, instala GDAL/GEOS/PROJ e `back/requirements.txt`, coleta estáticos e inicia Gunicorn em `PORT`. A imagem local foi reconstruída com sucesso; em simulação `production`, `/api/health/`, `/static/admin/css/base.css` e `/api/eventos/` responderam 200. | Auto-Deploy em commit exige planejar o momento do push/merge e a aplicação manual de migrations. O serviço Render real e suas variáveis não foram consultados; confirmar health check, proxy, TLS e segredos antes de publicar. |
| Neon/PostGIS | Engine GeoDjango/PostGIS e migrations encadeadas; ensaio de esquema antigo com dados sintéticos passou no banco local de teste. | Confirmar extensão PostGIS, versão, estado de `django_migrations`, capacidade e TLS no banco real **somente na janela autorizada**. A URL de produção deve exigir TLS, por exemplo `sslmode=require` ou verificação de certificado apropriada. Nenhuma consulta ao Neon foi feita. |
| Redis | `REDIS_URL` é obrigatório em produção e atende cache, throttling e geocodificação. Com Redis local isolado, health check respondeu 200; sete logins inválidos de conta fictícia retornaram 401 nas cinco primeiras tentativas e 429 nas seguintes. Testes cobrem 503 do health check na falha de Redis. | Redis Key Value no Render foi informado como configurado, mas URL, autenticação/TLS, separação de ambientes, disponibilidade e topologia de proxy reais não foram verificados. |
| Gemini | Chave é lida somente no backend; falhas e fallback têm testes. | Configurar `GEMINI_API_KEY` no Render, validar cota e tratamento de dados com o operador, sem expor chave ao Vite. |

## Migrações e dados existentes

A `main` contém `users.0001–0002` e `events.0001–0008`. A evolução acrescenta `users.0003–0007` e `events.0009–0010`, além das migrations do blacklist JWT. As novas colunas de eventos e inscrições têm valores padrão; preferências e pedidos de encerramento são tabelas novas. A 0006 de usuários depende de `events.0010`; a 0007 amplia os estados e ajusta a unicidade condicional de pedidos abertos. O ensaio local preservou usuário, papel, evento, inscrição confirmada e avaliação criados no esquema da `main`. Testes existentes cobrem também reversão/reaplicação da 0007 e a passagem 0004→0005 com pedidos antigos.

**Limites do ensaio:** o estado real das migrations no Neon não foi consultado, e os dados sintéticos não representam todas as distribuições de dados reais. Se o banco publicado divergir do histórico de `main`, tiver migrations aplicadas manualmente ou constraints diferentes, interromper o rollout e investigar. Não executar duas versões do backend simultaneamente durante mudanças de estados/permissões sem ensaio específico. Tokens JWT legados sem `session_version` são interpretados como versão 0 enquanto a conta ainda está nessa versão; alteração de senha/encerramento incrementa a versão e revoga sessões antigas.

Procedimento proposto para janela autorizada:

1. Congelar alterações de dados e identificar a revisão publicada, o tipo de serviço Render e o estado de migrations; registrar responsáveis e janela de manutenção.
2. Fazer backup/snapshot protegido do Neon e **ensaiar a restauração em banco separado**, conferindo contagens, PostGIS e integridade. Registrar ponto de retorno e tempo de recuperação.
3. Aplicar as migrations manualmente uma única vez, após confirmar host e banco alvo. **Não** incluí-las no build ou no comando automático do Gunicorn.
4. Implantar backend compatível, validar health check, login/logout, projetos, inscrições, avaliações, recomendações, mapa, Gemini e bloqueios administrativos. Só então publicar o build Vercel apontando para a API HTTPS correta.
5. Se houver falha, parar tráfego de escrita e restaurar o snapshot conforme o plano operacional. Não presumir que inverter migrations preservará dados novos ou ações de encerramento ocorridas após a atualização.

## Configuração necessária, sem credenciais reais

| Ambiente | Nomes/forma esperada |
| --- | --- |
| Render | `SIGEO_ENV=production`, `DEBUG=False`, `SECRET_KEY=<segredo forte no gerenciador de segredos>`, `DATABASE_URL=postgis://usuario:senha@db.example.invalid:5432/banco?sslmode=require`, `REDIS_URL=rediss://redis.example.invalid:6379/0`, `ALLOWED_HOSTS=api.example.invalid`, `CORS_ALLOWED_ORIGINS=https://web.example.invalid`, `CSRF_TRUSTED_ORIGINS` somente se necessário, `GEMINI_API_KEY=<segredo>`, `GEMINI_MODEL`, `PORT` fornecida pelo Render. |
| Proxy/TLS | `SIGEO_TRUST_PROXY_HTTPS=true` somente após confirmar que a borda controla `X-Forwarded-Proto` e bloqueia acesso direto ao Gunicorn; `SECURE_HSTS_SECONDS` começa em 0 e deve subir após validar TLS. Ajustar `RATE_LIMIT_TRUSTED_PROXY_HOPS` apenas com topologia comprovada. |
| Vercel | `VITE_API_URL=https://api.example.invalid/api` no build de produção e URL distinta para cada preview autorizado. Não usar variáveis `VITE_` para segredos. |
| Geocodificação | `NOMINATIM_USER_AGENT` identificável e em conformidade com a política do serviço; confirmar limites operacionais. |

## Validação e pendências

- Backend: **305 testes aprovados**, 112 subtestes aprovados em `sigeo_ps_test`. A suíte registrou avisos principalmente do WhiteNoise porque `staticfiles` só é criado no build da imagem, além de depreciação em dependência Gemini. Frontend: **59 testes aprovados**, lint e build aprovados com API fictícia. `manage.py check`, `makemigrations --check --dry-run`, `pip check`, `docker compose config --quiet` e `git diff --check` aprovados. A checagem de produção fictícia em contêiner retornou somente W005/W021 sobre HSTS de subdomínios/preload, deliberadamente desativados até validação dos domínios. A imagem foi reconstruída localmente com o mesmo contexto do Render confirmado e coletou 165 arquivos estáticos. O Gunicorn iniciou no contêiner temporário; health check, CSS do admin e API responderam 200. CORS devolveu `Access-Control-Allow-Origin` somente para a origem fictícia autorizada; HSTS de teste foi emitido. O contêiner temporário foi removido, preservando os volumes.
- `SPRINT5_HOMOLOGACAO.md` continua com parecer **NO-GO para publicação**: documentos jurídicos ainda são rascunhos; faltam verificação de TLS/proxy/HSTS, configuração publicada de Render/Vercel, Redis aprovado, backup/recuperação operacional, monitoramento, MFA para operações administrativas críticas e auditoria assistiva completa. Nenhuma aprovação jurídica ou operacional foi presumida.
- **Preparação de PR: GO técnico.** A configuração Docker do Render foi esclarecida, a imagem local passou no build e na simulação, e o ensaio de migrations preservou os dados sintéticos. O working tree ainda contém alterações não commitadas; criar o PR exige revisão e versionamento posteriores, não autorizados nesta tarefa. **Merge imediato: NO-GO operacional** até revisão do diff completo e do plano de migrations, identificação do estado real do esquema publicado em janela autorizada e coordenação com o Auto-Deploy do Render. O `requirements.txt` raiz excluído deve constar explicitamente na revisão.
- **Publicação: NO-GO independente do merge**, pelos bloqueios jurídicos, de segurança e operacionais acima. Nenhum commit, push, merge, deploy, migration no banco persistente ou consulta ao Neon/Vercel/Render foi realizado nesta auditoria. O ensaio de migrations ocorreu apenas em `sigeo_ps_test`.
