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
  clear: () => storage.clear(),
};
globalThis.window = new EventTarget();

let vite;
let content;
let flow;
let api;
let session;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
  ({ ClosureRequestContent: content } = await vite.ssrLoadModule(
    "/src/features/privacy/components/ClosureRequestPanel.jsx",
  ));
  flow = await vite.ssrLoadModule(
    "/src/features/privacy/components/closurePanelFlow.js",
  );
  api = await vite.ssrLoadModule("/src/api.js");
  session = await vite.ssrLoadModule("/src/features/auth/authSession.js");
});
after(async () => {
  await vite.close();
});
beforeEach(() => {
  storage.clear();
});

function render(latest, loading = false) {
  return renderToStaticMarkup(
    createElement(content, {
      latest,
      loading,
      busy: false,
      onCancel: () => {},
      onSubmit: () => {},
    }),
  );
}

const requestedAt = "2026-12-10T10:00:00Z";

test("initial loading and all five states render factual actions", () => {
  assert.match(render(null, true), /Consultando solicitação/);
  for (const [status, label, canCancel] of [
    ["solicitada", "Solicitada para análise", true],
    ["em_analise", "Em análise", true],
    ["suspensa", "Análise suspensa", true],
    ["indeferida", "Indeferida", false],
    ["cancelada", "Cancelada", false],
  ]) {
    const html = render({
      status,
      requested_at: requestedAt,
      public_message: "Sua conta permanece ativa.",
    });
    assert.match(html, new RegExp(label));
    assert.match(html, /Sua conta permanece ativa/);
    assert.equal(html.includes("Cancelar solicitação"), canCancel);
    assert.equal(html.includes("Solicitar encerramento"), !canCancel);
    assert.doesNotMatch(
      html,
      /Dados eliminados|Exclusão concluída|Conta encerrada/,
    );
  }
});

test("initial API loading and eligible cancellation update the displayed state without ending the session", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  const id = "11111111-1111-4111-8111-111111111111";
  globalThis.fetch = async (url, options) => {
    assert.equal(options.headers.Authorization, "Bearer access");
    if (url.endsWith("/users/encerramento/") && !options.method) {
      return Response.json([
        {
          id,
          status: "em_analise",
          requested_at: requestedAt,
          public_message: "Sua conta permanece ativa.",
        },
      ]);
    }
    assert.ok(url.endsWith(`/users/encerramento/${id}/cancelar/`));
    return Response.json({
      id,
      status: "cancelada",
      requested_at: requestedAt,
      public_message: "Solicitação cancelada. Sua conta permanece ativa.",
    });
  };
  const loaded = await flow.loadClosureList(api.getClosureRequests);
  assert.match(render(loaded[0]), /Cancelar solicitação/);
  const cancelled = await api.cancelClosureRequest(id);
  assert.match(render(cancelled), /Estado: <strong>Cancelada/);
  assert.doesNotMatch(render(cancelled), /Cancelar solicitação/);
  assert.equal(session.readSession().access, "access");
  assert.equal(session.readSession().refresh, "refresh");
});

test("409 refreshes the displayed state and never exposes server internals", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  const original = session.readSession();
  const id = "22222222-2222-4222-8222-222222222222";
  let calls = 0;
  globalThis.fetch = async (url, options) => {
    calls += 1;
    if (options.method === "POST") {
      return Response.json(
        { code: "closure_transition_conflict", detail: "SQL internal secret" },
        { status: 409 },
      );
    }
    assert.ok(url.endsWith("/users/encerramento/"));
    return Response.json([
      {
        id,
        status: "suspensa",
        requested_at: requestedAt,
        public_message: "Sua conta permanece ativa.",
      },
    ]);
  };
  let error;
  try {
    await api.cancelClosureRequest(id);
  } catch (caught) {
    error = caught;
  }
  assert.equal(error.status, 409);
  const message = flow.closurePanelErrorMessage(error, "cancel");
  assert.doesNotMatch(message, /SQL|secret|internal/);
  const updated = await flow.refreshClosureAfterConflict(
    error,
    api.getClosureRequests,
    () => session.isCurrentSession(original),
  );
  assert.match(render(updated[0]), /Análise suspensa/);
  assert.equal(calls, 2);
  assert.equal(session.readSession().access, "access");
});

test("errors are safe and stale sessions do not accept conflict refreshes", async () => {
  for (const status of [400, 429, 500, 503]) {
    const message = flow.closurePanelErrorMessage(
      { status, message: "internal stack trace" },
      "load",
    );
    assert.doesNotMatch(message, /internal stack trace/);
  }
  assert.deepEqual(
    await flow.loadClosureList(async () => ({ unexpected: true })),
    [],
  );
  let requested = false;
  const result = await flow.refreshClosureAfterConflict(
    { status: 409 },
    async () => {
      requested = true;
      return [];
    },
    () => false,
  );
  assert.equal(result, null);
  assert.equal(requested, false);
});
