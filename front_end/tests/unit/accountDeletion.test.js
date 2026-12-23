import assert from "node:assert/strict";
import { after, before, beforeEach, test } from "node:test";
import { createServer } from "vite";

const values = new Map();
globalThis.localStorage = {
  getItem: (key) => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, String(value)),
  removeItem: (key) => values.delete(key),
  clear: () => values.clear(),
};
globalThis.window = new EventTarget();

let vite;
let accountDeletion;
let session;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
  accountDeletion = await vite.ssrLoadModule(
    "/src/features/privacy/accountDeletion.js",
  );
  session = await vite.ssrLoadModule("/src/features/auth/authSession.js");
});
after(async () => {
  await vite.close();
});
beforeEach(() => {
  values.clear();
});

test("successful account deletion clears the local session", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  globalThis.fetch = async (url, options) => {
    assert.ok(url.endsWith("/users/perfil/"));
    assert.equal(options.method, "DELETE");
    return new Response(null, { status: 204 });
  };

  await accountDeletion.deleteAccountAndClearSession();
  assert.equal(session.readSession().access, "");
  assert.equal(session.readSession().refresh, "");
});

test("409 shows guidance and preserves the session without success", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  const sessionId = session.readSession().id;
  globalThis.fetch = async () =>
    new Response(
      JSON.stringify({
        code: "account_deletion_conflict",
        detail: "A conta possui registros associados.",
      }),
      { status: 409, headers: { "Content-Type": "application/json" } },
    );

  await assert.rejects(
    accountDeletion.deleteAccountAndClearSession(),
    (error) => {
      assert.equal(error.status, 409);
      assert.match(
        accountDeletion.accountDeletionErrorMessage(error),
        /conta possui registros associados/,
      );
      assert.match(
        accountDeletion.accountDeletionErrorMessage(error),
        /continuar usando a plataforma/,
      );
      return true;
    },
  );
  assert.equal(session.readSession().id, sessionId);
  assert.equal(session.readSession().access, "access");
  assert.equal(session.readSession().refresh, "refresh");
});

test("an unrelated failure uses the existing generic message and keeps the session", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  globalThis.fetch = async () =>
    new Response(JSON.stringify({ detail: "Falha temporária" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });

  await assert.rejects(
    accountDeletion.deleteAccountAndClearSession(),
    (error) => {
      assert.equal(
        accountDeletion.accountDeletionErrorMessage(error),
        "Erro ao tentar excluir a conta.",
      );
      return true;
    },
  );
  assert.equal(session.readSession().access, "access");
});
