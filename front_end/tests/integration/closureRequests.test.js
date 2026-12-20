import assert from "node:assert/strict";
import { after, before, beforeEach, test } from "node:test";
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
let api;
let session;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
  api = await vite.ssrLoadModule("/src/api.js");
  session = await vite.ssrLoadModule("/src/features/auth/authSession.js");
});
after(async () => {
  await vite.close();
});
beforeEach(() => {
  storage.clear();
});

test("closure request, own listing and cancellation keep the authenticated session", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  const id = "11111111-1111-4111-8111-111111111111";
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    assert.equal(options.headers.Authorization, "Bearer access");
    if (url.endsWith("/users/encerramento/") && options.method === "POST") {
      assert.deepEqual(JSON.parse(options.body), {});
      return new Response(JSON.stringify({ id, status: "solicitada" }), {
        status: 202,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.endsWith("/users/encerramento/") && !options.method) {
      return new Response(JSON.stringify([{ id, status: "solicitada" }]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    assert.ok(url.endsWith(`/users/encerramento/${id}/cancelar/`));
    assert.equal(options.method, "POST");
    return new Response(JSON.stringify({ id, status: "cancelada" }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };
  assert.equal((await api.createClosureRequest()).status, "solicitada");
  assert.equal((await api.getClosureRequests()).length, 1);
  assert.equal((await api.cancelClosureRequest(id)).status, "cancelada");
  assert.equal(calls.length, 3);
  assert.equal(session.readSession().access, "access");
  assert.equal(session.readSession().refresh, "refresh");
});

test("429 and 503 retain structured failure and do not clear the session", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  for (const status of [429, 503]) {
    globalThis.fetch = async () =>
      new Response(null, {
        status,
        headers: { "Retry-After": "30" },
      });
    await assert.rejects(api.createClosureRequest(), (error) => {
      assert.equal(error.status, status);
      assert.equal(error.retryAfter, "30");
      return true;
    });
  }
  assert.equal(session.readSession().access, "access");
});
