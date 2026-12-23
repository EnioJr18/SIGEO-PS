import assert from "node:assert/strict";
import { after, before, beforeEach, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const storage = new Map();
globalThis.localStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, String(value)),
  removeItem: (key) => storage.delete(key),
};
globalThis.window = new EventTarget();

let vite;
let page;
let api;
let session;
let presentation;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
  ({ default: page } = await vite.ssrLoadModule(
    "/src/features/privacy/pages/EncerramentosAdmin.jsx",
  ));
  api = await vite.ssrLoadModule("/src/api.js");
  session = await vite.ssrLoadModule("/src/features/auth/authSession.js");
  presentation = await vite.ssrLoadModule(
    "/src/features/privacy/pages/closureAdminPresentation.js",
  );
});
after(async () => {
  await vite.close();
});
beforeEach(() => {
  storage.clear();
});

test("admin page begins with loading state and no premature execution control", () => {
  const html = renderToStaticMarkup(createElement(page));
  assert.match(html, /Carregando solicitações/);
  assert.match(html, /comunicação verificável/);
  assert.doesNotMatch(html, /Desativar conta/);
});

test("preparation action is limited to review states; conflict and permission errors are explicit", () => {
  assert.equal(
    presentation.canRegisterPreparation({ solicitacao_status: "em_analise" }),
    true,
  );
  assert.equal(
    presentation.canRegisterPreparation({ solicitacao_status: "suspensa" }),
    true,
  );
  assert.equal(
    presentation.canRegisterPreparation({ solicitacao_status: "cancelada" }),
    false,
  );
  assert.equal(presentation.canRegisterPreparation(null), false);
  assert.match(
    presentation.closureAdminError({ status: 409 }),
    /prévia foi atualizada/,
  );
  assert.match(presentation.closureAdminError({ status: 403 }), /permissão/);
  assert.match(
    presentation.communicationStatusLabel.registrada,
    /entrega não confirmada/,
  );
});

test("admin API uses JWT and sends only version and structured communication reason", async () => {
  session.saveLoginSession({
    access: "admin-access",
    refresh: "admin-refresh",
  });
  const id = "11111111-1111-4111-8111-111111111111";
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    assert.equal(options.headers.Authorization, "Bearer admin-access");
    return Response.json({ id: 9, status: "pendente", version: 2 });
  };
  await api.getAdminClosurePlan(id);
  await api.registerAdminClosurePreparation(id, 3);
  await api.updateAdminClosureCommunication(id, 9, {
    expected_version: 2,
    status: "falha",
    reason_code: "tentativa_falhou",
  });
  assert.match(calls[0].url, /\/plano\/$/);
  assert.deepEqual(JSON.parse(calls[1].options.body), { expected_version: 3 });
  assert.deepEqual(JSON.parse(calls[2].options.body), {
    expected_version: 2,
    status: "falha",
    reason_code: "tentativa_falhou",
  });
});

test("execution API requires explicit confirmation strings and preserves the JWT", async () => {
  session.saveLoginSession({
    access: "execution-access",
    refresh: "execution-refresh",
  });
  const requestId = "11111111-1111-4111-8111-111111111111";
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    assert.equal(options.headers.Authorization, "Bearer execution-access");
    return Response.json({ status: "autorizada", versao_solicitacao: 3 });
  };
  await api.getAdminClosureEligibility(requestId);
  await api.authorizeAdminClosure(requestId, 2);
  await api.executeAdminClosure(requestId, 3);
  await api.resetAdminClosureAuthorization(requestId, 3);
  await api.reactivateAdminClosure(requestId, 4);
  assert.match(calls[0].url, /\/elegibilidade\/$/);
  assert.deepEqual(
    calls.slice(1).map(({ options }) => JSON.parse(options.body).confirmation),
    [
      "AUTORIZAR ENCERRAMENTO",
      "DESATIVAR CONTA",
      "REABRIR ANALISE",
      "REATIVAR CONTA",
    ],
  );
});
