export const API_BASE = (
  import.meta.env.VITE_API_URL?.trim() ||
  (import.meta.env.DEV ? "http://localhost:8000/api" : "")
).replace(/\/$/, "");
import {
  clearSession,
  isCurrentSession,
  readSession,
  refreshAccess,
} from "../../features/auth/authSession.js";

export async function request(path, options = {}) {
  const authPath = [
    "/users/login/",
    "/users/register/",
    "/users/token/refresh/",
    "/users/logout/",
  ].includes(path);
  const session = readSession();
  let token = authPath ? "" : session.access;
  if (!authPath && !token && session.refresh) {
    token = await refreshAccess(session, API_BASE);
  }
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const send = (requestHeaders) =>
    fetch(`${API_BASE}${path}`, {
      ...options,
      headers: requestHeaders,
    });
  let response = await send(headers);
  if (token && !isCurrentSession(session))
    throw new Error("A sessão foi encerrada.");
  if (response.status === 401 && token && session.refresh && !authPath) {
    const refreshedAccess = await refreshAccess(session, API_BASE);
    if (!isCurrentSession(session)) throw new Error("A sessão foi encerrada.");
    response = await send({
      ...headers,
      Authorization: `Bearer ${refreshedAccess}`,
    });
    if (!isCurrentSession(session)) throw new Error("A sessão foi encerrada.");
    if (response.status === 401) clearSession(session.id);
  } else if (
    response.status === 401 &&
    token &&
    !session.refresh &&
    !authPath
  ) {
    clearSession(session.id);
  }

  if (!response.ok) {
    const details = await readErrorDetails(response);
    const error = new Error(normalizeErrorMessage(details.message, response));
    error.status = response.status;
    error.retryAfter = response.headers.get("Retry-After");
    error.data = details.data;
    error.response = {
      status: response.status,
      data: details.data,
      headers: { "Retry-After": error.retryAfter },
    };
    throw error;
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

function formatHttpError(response) {
  if (response.status === 400) {
    return "Requisição inválida. Verifique os campos enviados.";
  }

  if (response.status === 401) {
    return "Você precisa entrar para continuar.";
  }

  if (response.status === 403) {
    return "Você não tem permissão para realizar esta ação.";
  }

  if (response.status === 429) {
    const retryAfter = response.headers.get("Retry-After");
    return retryAfter
      ? `Muitas solicitações. Aguarde ${retryAfter} segundo(s) e tente novamente.`
      : "Muitas solicitações. Aguarde um pouco e tente novamente.";
  }

  if (response.status === 503) {
    return "Serviço temporariamente indisponível. Tente novamente em instantes.";
  }

  if (response.status === 404) {
    return "O recurso solicitado não foi encontrado.";
  }

  if (response.status === 502 || response.status === 504) {
    return "Servidor indisponível. Verifique se o backend Django e o banco PostgreSQL estão rodando.";
  }

  if (response.status === 500) {
    return "Erro interno no servidor. Tente novamente em instantes.";
  }

  return "Erro ao processar requisição.";
}

async function readErrorDetails(response) {
  if (response.status === 429 || response.status === 503) {
    return { message: formatHttpError(response), data: null };
  }

  // Never surface a Django debug page or proxy error body in the UI.
  if (response.status >= 500) {
    return { message: formatHttpError(response), data: null };
  }

  const contentType = response.headers.get("content-type") || "";

  if (contentType.includes("application/json")) {
    try {
      const data = await response.json();
      const formatted = formatApiError(data);
      if (formatted) {
        return { message: formatted, data };
      }
    } catch {
      return { message: formatHttpError(response), data: null };
    }
    return { message: formatHttpError(response), data: null };
  }

  // Successful and validation responses use JSON; other bodies can contain HTML.
  return { message: formatHttpError(response), data: null };
}

function normalizeErrorMessage(message, response) {
  const normalized = String(message || "").trim();

  if (!normalized || normalized === "Bad Request") {
    return formatHttpError(response);
  }

  return normalized;
}

function formatApiError(data) {
  if (!data || typeof data !== "object") {
    return "";
  }

  if (data.detail) {
    return String(data.detail);
  }

  return Object.entries(data)
    .map(([field, messages]) => {
      const text = Array.isArray(messages)
        ? messages.join(" ")
        : String(messages);
      return `${field}: ${text}`;
    })
    .join(" ");
}
