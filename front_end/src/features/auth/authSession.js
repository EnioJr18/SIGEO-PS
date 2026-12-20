const TOKEN_KEYS = ["accessToken", "access", "token", "refreshToken"];
const PROFILE_KEYS = ["userName", "userRole"];
const SESSION_KEY = "sigeoSessionId";
let refreshPromise = null;
let refreshSessionId = null;
let logoutPending = false;

function marker() {
  return crypto.randomUUID();
}

function notifySessionChanged() {
  window.dispatchEvent(new Event("sigeo:session-changed"));
}

export function readSession() {
  const access =
    localStorage.getItem("accessToken") ||
    localStorage.getItem("access") ||
    localStorage.getItem("token") ||
    "";
  const refresh = localStorage.getItem("refreshToken") || "";
  let id = localStorage.getItem(SESSION_KEY);
  if ((access || refresh) && !id) {
    id = marker();
    localStorage.setItem(SESSION_KEY, id);
  }
  return { id, access, refresh };
}

export function isCurrentSession(snapshot) {
  return snapshot?.id === localStorage.getItem(SESSION_KEY);
}

export function saveLoginSession(tokens, { notify = true } = {}) {
  const id = marker();
  localStorage.setItem(SESSION_KEY, id);
  localStorage.setItem("accessToken", tokens.access);
  localStorage.setItem("refreshToken", tokens.refresh);
  localStorage.removeItem("access");
  localStorage.removeItem("token");
  if (notify) notifySessionChanged();
  return id;
}

export function clearSession(expectedId = null) {
  if (expectedId && localStorage.getItem(SESSION_KEY) !== expectedId)
    return false;
  localStorage.setItem(SESSION_KEY, marker());
  [...TOKEN_KEYS, ...PROFILE_KEYS].forEach((key) =>
    localStorage.removeItem(key),
  );
  notifySessionChanged();
  return true;
}

async function withRefreshLock(callback) {
  if (globalThis.navigator?.locks?.request) {
    return navigator.locks.request("sigeo-jwt-refresh", callback);
  }
  return callback();
}

function authError(status, retryAfter = null) {
  const error = new Error("Não foi possível renovar a sessão.");
  error.status = status;
  error.retryAfter = retryAfter;
  error.data = null;
  error.response = {
    status,
    data: null,
    headers: { "Retry-After": retryAfter },
  };
  return error;
}

async function refreshUnderLock(snapshot, apiBase) {
  const current = readSession();
  if (!isCurrentSession(snapshot) || logoutPending || !current.refresh)
    throw authError(401);
  if (current.access && current.access !== snapshot.access)
    return current.access;
  const response = await fetch(`${apiBase}/users/token/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: current.refresh }),
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) {
    if (
      isCurrentSession(snapshot) &&
      readSession().refresh !== current.refresh
    ) {
      return readSession().access;
    }
    if ([400, 401, 403].includes(response.status)) clearSession(snapshot.id);
    throw authError(response.status, response.headers.get("Retry-After"));
  }
  let tokens;
  try {
    tokens = await response.json();
  } catch {
    clearSession(snapshot.id);
    throw authError(401);
  }
  if (!tokens?.access) {
    clearSession(snapshot.id);
    throw authError(401);
  }
  if (
    !isCurrentSession(snapshot) ||
    logoutPending ||
    readSession().refresh !== current.refresh
  ) {
    throw authError(401);
  }
  localStorage.setItem("accessToken", tokens.access);
  if (tokens.refresh) localStorage.setItem("refreshToken", tokens.refresh);
  localStorage.removeItem("access");
  localStorage.removeItem("token");
  return tokens.access;
}

export function refreshAccess(snapshot, apiBase) {
  if (!refreshPromise || refreshSessionId !== snapshot.id) {
    const pending = withRefreshLock(() => refreshUnderLock(snapshot, apiBase));
    refreshPromise = pending;
    refreshSessionId = snapshot.id;
    pending
      .finally(() => {
        if (refreshPromise === pending) {
          refreshPromise = null;
          refreshSessionId = null;
        }
      })
      .catch(() => {});
  }
  return refreshPromise;
}

export async function revokeAndClearSession(apiBase) {
  const started = readSession();
  if (refreshPromise && refreshSessionId === started.id) {
    try {
      await refreshPromise;
    } catch {
      /* Local cleanup still runs. */
    }
  }
  logoutPending = true;
  let revoked = false;
  try {
    await withRefreshLock(async () => {
      if (!isCurrentSession(started)) return;
      const current = readSession();
      if (!current.refresh) return;
      let access = current.access;
      let refresh = current.refresh;
      const sendLogout = () =>
        fetch(`${apiBase}/users/logout/`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${access}`,
          },
          body: JSON.stringify({ refresh }),
          signal: AbortSignal.timeout(10000),
        });
      let response = await sendLogout();
      if (response.status === 401) {
        // Explicitly renew once to authenticate the logout; this is not a request retry loop.
        logoutPending = false;
        try {
          access = await refreshUnderLock(current, apiBase);
          refresh = readSession().refresh;
        } finally {
          logoutPending = true;
        }
        if (isCurrentSession(started)) response = await sendLogout();
      }
      revoked = response.status === 204;
    });
  } catch {
    revoked = false;
  } finally {
    clearSession(started.id);
    logoutPending = false;
  }
  return { revoked };
}
