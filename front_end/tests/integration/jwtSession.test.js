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

let lockTail = Promise.resolve();
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: {
    locks: {
      request: async (_name, callback) => {
        const previous = lockTail;
        let release;
        lockTail = new Promise((resolve) => {
          release = resolve;
        });
        await previous;
        try {
          return await callback();
        } finally {
          release();
        }
      },
    },
  },
});

let vite;
let api;
let session;
const json = (value, status = 200, headers = {}) =>
  new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });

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
  values.clear();
});

test("login uses the existing endpoint without sending an old access token", async () => {
  session.saveLoginSession({ access: "old-access", refresh: "old-refresh" });
  globalThis.fetch = async (url, options) => {
    assert.ok(url.endsWith("/users/login/"));
    assert.equal(options.headers.Authorization, undefined);
    return json({ access: "new-access", refresh: "new-refresh" });
  };
  const tokens = await api.loginUser({
    username: "participant",
    password: "test-only",
  });
  session.saveLoginSession(tokens);
  assert.equal(session.readSession().access, "new-access");
  assert.equal([...values.values()].includes("test-only"), false);
});

test("login never displays a Django HTML traceback or server internals", async () => {
  globalThis.fetch = async () =>
    new Response(
      "<!DOCTYPE html><html><body>ProgrammingError: session_version</body></html>",
      {
        status: 500,
        headers: { "Content-Type": "text/html; charset=utf-8" },
      },
    );
  await assert.rejects(
    api.loginUser({ username: "participant", password: "test-only" }),
    (error) =>
      error.status === 500 &&
      error.message ===
        "Erro interno no servidor. Tente novamente em instantes." &&
      error.data === null,
  );
});

test("non-JSON validation pages are not exposed as error messages", async () => {
  globalThis.fetch = async () =>
    new Response("<html><body>Debug details</body></html>", {
      status: 400,
      headers: { "Content-Type": "text/html" },
    });
  await assert.rejects(
    api.loginUser({ username: "participant", password: "test-only" }),
    (error) =>
      error.status === 400 &&
      error.message === "Requisição inválida. Verifique os campos enviados.",
  );
});

test("login stores both tokens and a valid access is sent unchanged", async () => {
  const id = session.saveLoginSession({
    access: "access-a",
    refresh: "refresh-a",
  });
  assert.equal(session.readSession().id, id);
  globalThis.fetch = async (_url, options) => {
    assert.equal(options.headers.Authorization, "Bearer access-a");
    return json({ id: 1 });
  };
  assert.deepEqual(await api.getProfile(), { id: 1 });
});

test("password change sends credentials only to the authenticated endpoint", async () => {
  session.saveLoginSession({ access: "access-a", refresh: "refresh-a" });
  globalThis.fetch = async (url, options) => {
    assert.ok(url.endsWith("/users/password/change/"));
    assert.equal(options.method, "POST");
    assert.equal(options.headers.Authorization, "Bearer access-a");
    assert.deepEqual(JSON.parse(options.body), {
      current_password: "old-value",
      new_password: "new-value",
      confirm_password: "new-value",
    });
    return new Response(null, { status: 204 });
  };
  assert.equal(
    await api.changePassword({
      current_password: "old-value",
      new_password: "new-value",
      confirm_password: "new-value",
    }),
    null,
  );
  assert.equal([...values.values()].includes("old-value"), false);
  assert.equal([...values.values()].includes("new-value"), false);
});

test("expired access refreshes once, rotates refresh, and retries the original request", async () => {
  session.saveLoginSession({ access: "old", refresh: "old-refresh" });
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    if (url.endsWith("/token/refresh/"))
      return json({ access: "new", refresh: "new-refresh" });
    return options.headers.Authorization === "Bearer old"
      ? json({ detail: "expired" }, 401)
      : json({ id: 1 });
  };
  assert.equal((await api.getProfile()).id, 1);
  assert.equal(calls.length, 3);
  assert.equal(localStorage.getItem("accessToken"), "new");
  assert.equal(localStorage.getItem("refreshToken"), "new-refresh");
});

test("simultaneous expired requests share one refresh", async () => {
  session.saveLoginSession({ access: "old", refresh: "old-refresh" });
  let refreshCalls = 0;
  globalThis.fetch = async (url, options) => {
    if (url.endsWith("/token/refresh/")) {
      refreshCalls += 1;
      await new Promise((resolve) => setTimeout(resolve, 20));
      return json({ access: "new", refresh: "new-refresh" });
    }
    return options.headers.Authorization === "Bearer old"
      ? json({}, 401)
      : json({ id: 1 });
  };
  const [first, second] = await Promise.all([
    api.getProfile(),
    api.getProfile(),
  ]);
  assert.equal(first.id, 1);
  assert.equal(second.id, 1);
  assert.equal(refreshCalls, 1);
});

test("expired refresh ends the session and preserves the failure status", async () => {
  session.saveLoginSession({ access: "old", refresh: "expired" });
  globalThis.fetch = async (url) =>
    url.endsWith("/token/refresh/")
      ? json({ detail: "expired" }, 401)
      : json({}, 401);
  await assert.rejects(api.getProfile(), (error) => error.status === 401);
  assert.equal(session.readSession().access, "");
});

test("temporary refresh failure preserves the session and Retry-After", async () => {
  session.saveLoginSession({ access: "old", refresh: "refresh" });
  globalThis.fetch = async (url) =>
    url.endsWith("/token/refresh/")
      ? json({}, 429, { "Retry-After": "12" })
      : json({}, 401);
  await assert.rejects(
    api.getProfile(),
    (error) =>
      error.status === 429 &&
      error.retryAfter === "12" &&
      error.response?.status === 429 &&
      error.response?.headers["Retry-After"] === "12",
  );
  assert.equal(session.readSession().refresh, "refresh");
});

test("a malformed successful refresh response cannot keep a broken session", async () => {
  session.saveLoginSession({ access: "old", refresh: "refresh" });
  globalThis.fetch = async (url) =>
    url.endsWith("/token/refresh/") ? json({}, 200) : json({}, 401);
  await assert.rejects(api.getProfile(), (error) => error.status === 401);
  assert.equal(session.readSession().access, "");
});

test("a second 401 ends the session without another refresh; 403 never refreshes", async () => {
  session.saveLoginSession({ access: "old", refresh: "refresh" });
  let refreshCalls = 0;
  globalThis.fetch = async (url) => {
    if (url.endsWith("/token/refresh/")) {
      refreshCalls += 1;
      return json({ access: "new", refresh: "rotated" });
    }
    return json({}, 401);
  };
  await assert.rejects(api.getProfile(), (error) => error.status === 401);
  assert.equal(refreshCalls, 1);
  assert.equal(session.readSession().refresh, "");
  session.saveLoginSession({ access: "valid", refresh: "valid-refresh" });
  globalThis.fetch = async (url) => {
    assert.ok(!url.endsWith("/token/refresh/"));
    return json({}, 403);
  };
  await assert.rejects(api.getProfile(), (error) => error.status === 403);
  assert.equal(session.readSession().refresh, "valid-refresh");
});

test("logout sends refresh in the body and clears local data after success", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  globalThis.fetch = async (url, options) => {
    assert.ok(url.endsWith("/users/logout/"));
    assert.deepEqual(JSON.parse(options.body), { refresh: "refresh" });
    assert.equal(options.headers.Authorization, "Bearer access");
    return new Response(null, { status: 204 });
  };
  assert.deepEqual(await api.logoutUser(), { revoked: true });
  assert.equal(session.readSession().refresh, "");
});

test("logout clears local data even when the server is unreachable", async () => {
  session.saveLoginSession({ access: "access", refresh: "refresh" });
  globalThis.fetch = async () => {
    throw new Error("offline");
  };
  assert.deepEqual(await api.logoutUser(), { revoked: false });
  assert.equal(session.readSession().access, "");
});

test("logout renews an expired access once before revocation", async () => {
  session.saveLoginSession({ access: "old", refresh: "refresh" });
  let refreshCalls = 0;
  globalThis.fetch = async (url, options) => {
    if (url.endsWith("/token/refresh/")) {
      refreshCalls += 1;
      return json({ access: "new", refresh: "rotated" });
    }
    assert.ok(url.endsWith("/users/logout/"));
    if (options.headers.Authorization === "Bearer old") return json({}, 401);
    assert.equal(JSON.parse(options.body).refresh, "rotated");
    return new Response(null, { status: 204 });
  };
  assert.deepEqual(await api.logoutUser(), { revoked: true });
  assert.equal(refreshCalls, 1);
});

test("a response from an old user cannot replace the new session", async () => {
  session.saveLoginSession({ access: "old", refresh: "old-refresh" });
  let resolveOld;
  globalThis.fetch = () =>
    new Promise((resolve) => {
      resolveOld = resolve;
    });
  const pending = api.getProfile();
  session.saveLoginSession({ access: "new", refresh: "new-refresh" });
  resolveOld(json({ id: 1 }));
  await assert.rejects(pending);
  assert.equal(session.readSession().access, "new");
});

test("logout waits for an in-flight rotation and revokes the latest refresh", async () => {
  session.saveLoginSession({ access: "old", refresh: "old-refresh" });
  let releaseRefresh;
  let revokedRefresh;
  globalThis.fetch = async (url, options) => {
    if (url.endsWith("/token/refresh/")) {
      await new Promise((resolve) => {
        releaseRefresh = resolve;
      });
      return json({ access: "new", refresh: "new-refresh" });
    }
    if (url.endsWith("/users/logout/")) {
      revokedRefresh = JSON.parse(options.body).refresh;
      return new Response(null, { status: 204 });
    }
    return options.headers.Authorization === "Bearer old"
      ? json({}, 401)
      : json({ id: 1 });
  };
  const original = api.getProfile();
  await new Promise((resolve) => setTimeout(resolve, 0));
  const logout = api.logoutUser();
  releaseRefresh();
  await original.catch(() => {});
  assert.deepEqual(await logout, { revoked: true });
  assert.equal(revokedRefresh, "new-refresh");
  assert.equal(session.readSession().refresh, "");
});

test("a cross-tab logout marker prevents a late refresh from restoring tokens", async () => {
  session.saveLoginSession({ access: "old", refresh: "old-refresh" });
  let releaseRefresh;
  globalThis.fetch = async (url) => {
    if (url.endsWith("/token/refresh/")) {
      await new Promise((resolve) => {
        releaseRefresh = resolve;
      });
      return json({ access: "late", refresh: "late-refresh" });
    }
    return json({}, 401);
  };
  const pending = api.getProfile();
  await new Promise((resolve) => setTimeout(resolve, 0));
  session.clearSession();
  window.dispatchEvent(new Event("storage"));
  releaseRefresh();
  await assert.rejects(pending);
  assert.equal(session.readSession().access, "");
  assert.equal(session.readSession().refresh, "");
});
