export const API_BASE = (
  import.meta.env.VITE_API_URL?.trim() || (import.meta.env.DEV ? 'http://localhost:8000/api' : '')
).replace(/\/$/, '');
import { clearSession, isCurrentSession, readSession, refreshAccess, revokeAndClearSession } from './authSession.js';

async function request(path, options = {}) {
  const authPath = ['/users/login/', '/users/register/', '/users/token/refresh/', '/users/logout/'].includes(path);
  const session = readSession();
  let token = authPath ? '' : session.access;
  if (!authPath && !token && session.refresh) {
    token = await refreshAccess(session, API_BASE);
  }
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const send = (requestHeaders) => fetch(`${API_BASE}${path}`, {
    ...options,
    headers: requestHeaders,
  });
  let response = await send(headers);
  if (token && !isCurrentSession(session)) throw new Error('A sessão foi encerrada.');
  if (response.status === 401 && token && session.refresh && !authPath) {
    const refreshedAccess = await refreshAccess(session, API_BASE);
    if (!isCurrentSession(session)) throw new Error('A sessão foi encerrada.');
    response = await send({ ...headers, Authorization: `Bearer ${refreshedAccess}` });
    if (!isCurrentSession(session)) throw new Error('A sessão foi encerrada.');
    if (response.status === 401) clearSession(session.id);
  } else if (response.status === 401 && token && !session.refresh && !authPath) {
    clearSession(session.id);
  }

  if (!response.ok) {
    const details = await readErrorDetails(response);
    const error = new Error(normalizeErrorMessage(details.message, response));
    error.status = response.status;
    error.retryAfter = response.headers.get('Retry-After');
    error.data = details.data;
    error.response = {
      status: response.status,
      data: details.data,
      headers: { 'Retry-After': error.retryAfter },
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
    return 'Requisição inválida. Verifique os campos enviados.';
  }

  if (response.status === 401) {
    return 'Você precisa entrar para continuar.';
  }

  if (response.status === 403) {
    return 'Você não tem permissão para realizar esta ação.';
  }

  if (response.status === 429) {
    const retryAfter = response.headers.get('Retry-After');
    return retryAfter
      ? `Muitas solicitações. Aguarde ${retryAfter} segundo(s) e tente novamente.`
      : 'Muitas solicitações. Aguarde um pouco e tente novamente.';
  }

  if (response.status === 503) {
    return 'Serviço temporariamente indisponível. Tente novamente em instantes.';
  }

  if (response.status === 404) {
    return 'O recurso solicitado não foi encontrado.';
  }

  if (response.status === 502 || response.status === 504) {
    return 'Servidor indisponível. Verifique se o backend Django e o banco PostgreSQL estão rodando.';
  }

  if (response.status === 500) {
    return 'Erro interno no servidor. Tente novamente em instantes.';
  }

  return 'Erro ao processar requisição.';
}

async function readErrorDetails(response) {
  if (response.status === 429 || response.status === 503) {
    return { message: formatHttpError(response), data: null };
  }

  // Never surface a Django debug page or proxy error body in the UI.
  if (response.status >= 500) {
    return { message: formatHttpError(response), data: null };
  }

  const contentType = response.headers.get('content-type') || ''

  if (contentType.includes('application/json')) {
    try {
      const data = await response.json()
      const formatted = formatApiError(data)
      if (formatted) {
        return { message: formatted, data }
      }
    } catch {
      return { message: formatHttpError(response), data: null }
    }
    return { message: formatHttpError(response), data: null };
  }

  // Successful and validation responses use JSON; other bodies can contain HTML.
  return { message: formatHttpError(response), data: null };
}

function normalizeErrorMessage(message, response) {
  const normalized = String(message || '').trim()

  if (!normalized || normalized === 'Bad Request') {
    return formatHttpError(response)
  }

  return normalized
}

function formatApiError(data) {
  if (!data || typeof data !== 'object') {
    return '';
  }

  if (data.detail) {
    return String(data.detail)
  }

  return Object.entries(data)
    .map(([field, messages]) => {
      const text = Array.isArray(messages) ? messages.join(' ') : String(messages);
      return `${field}: ${text}`;
    })
    .join(' ')
}

export async function listEventos({ search = '', categoria = '' } = {}) {
  const params = new URLSearchParams();

  if (search.trim()) {
    params.set('search', search.trim());
  }

  if (categoria.trim()) {
    params.set('categoria', categoria.trim());
  }

  const query = params.toString();
  return request(`/eventos/${query ? `?${query}` : ''}`);
}

export async function inscreverEvento(eventoId) {
  return request('/eventos/inscricoes/', {
    method: 'POST',
    body: JSON.stringify({ evento: eventoId }),
  });
}

export async function createEvento(payload) {
  return request('/eventos/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function registerUser(payload) {
  return request('/users/register/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function loginUser(payload) {
  return request('/users/login/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function logoutUser() {
  return revokeAndClearSession(API_BASE);
}

export async function getProfile() {
  return request('/users/perfil/');
}

export async function getInscricoesRecebidas(eventoId) {
  const query = eventoId == null ? '' : `?evento=${encodeURIComponent(eventoId)}`;
  return request(`/eventos/inscricoes-recebidas/${query}`);
}

// Adicione isso junto com as outras funções do api.js
export const cancelarInscricao = async (eventoId) => {
  await request(`/eventos/${eventoId}/cancelar-inscricao/`, {
    method: 'DELETE',
  });

  return true;
}

export async function getMinhasInscricoes() {
  return request('/eventos/minhas-inscricoes/');
}

export async function getRecommendedEvents({ signal } = {}) {
  return request('/eventos/recomendados/', { signal, cache: 'no-store' });
}

export async function getRecommendationExplanation(eventoId, { signal } = {}) {
  return request('/ai/explicar-recomendacao/', {
    method: 'POST',
    body: JSON.stringify({ evento_id: eventoId }),
    signal,
  });
}

export async function sendChatMessage(message, { history = [], signal } = {}) {
  return request('/ai/chat/', {
    method: 'POST',
    body: JSON.stringify({ message, history }),
    signal,
  });
}

export async function avaliarEvento(eventoId, payload) {
  return request(`/eventos/${eventoId}/avaliar/`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getImpactoSocial() {
  return request('/eventos/impacto-social/');
}

export async function geocodificarEndereco(query) {
  const params = new URLSearchParams();
  params.set('q', query.trim());

  return request(`/eventos/geocodificar/?${params.toString()}`);
}

export async function sugerirDescricaoEvento(dados) {
  return request('/ai/sugerir-descricao-evento/', {
    method: 'POST',
    body: JSON.stringify(dados),
  });
}

// Função para o Organizador deletar seu próprio evento
export const deleteEvento = async (eventoId) => {
  await request(`/eventos/${eventoId}/`, {
    method: 'DELETE',
  });

  return true;
};

// Função para o Organizador editar um projeto existente
export const updateEvento = async (eventoId, payload) => {
  return request(`/eventos/${eventoId}/`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
};

// Função para buscar um único evento pelo ID (para edição)
export const getEvento = async (eventoId) => {
  return request(`/eventos/${eventoId}/`);
};

// ==========================================
// PAINEL DO PARTICIPANTE (PERFIL E INSCRIÇÕES)
// ==========================================

// Busca os dados do perfil logado
export const getPerfil = async () => {
  return request('/users/perfil/');
};

// Atualiza o perfil logado
export const updatePerfil = async (dados) => {
  return request('/users/perfil/', {
    method: 'PATCH',
    body: JSON.stringify(dados),
  });
};

export const changePassword = async (payload) => request('/users/password/change/', {
  method: 'POST',
  body: JSON.stringify(payload),
});

export const getMinhasAvaliacoes = async () => request('/eventos/minhas-avaliacoes/', { cache: 'no-store' });

// Exclui a conta permanentemente
export const deletePerfil = async () => {
  await request('/users/perfil/', {
    method: 'DELETE',
  });

  return true;
};

export async function getClosureRequests() {
  return request('/users/encerramento/', { cache: 'no-store' });
}

export async function createClosureRequest() {
  return request('/users/encerramento/', {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export async function cancelClosureRequest(requestId) {
  return request(`/users/encerramento/${encodeURIComponent(requestId)}/cancelar/`, {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

const closureAdminPath = (requestId, suffix) =>
  `/admin/privacy-requests/${encodeURIComponent(requestId)}/${suffix}`;

export async function getAdminClosureRequests({ page = 1, signal } = {}) {
  return request(`/admin/privacy-requests/?page=${encodeURIComponent(page)}`, { signal, cache: 'no-store' });
}

export async function getAdminClosurePlan(requestId, { signal } = {}) {
  return request(closureAdminPath(requestId, 'plano/'), { signal, cache: 'no-store' });
}

export async function getAdminClosurePending(requestId, { signal } = {}) {
  return request(closureAdminPath(requestId, 'pendencias/'), { signal, cache: 'no-store' });
}

export async function getAdminClosureAffected(requestId, { page = 1, signal } = {}) {
  return request(`${closureAdminPath(requestId, 'inscricoes-afetadas/')}?page=${encodeURIComponent(page)}`, { signal, cache: 'no-store' });
}

export async function getAdminClosureCommunications(requestId, { page = 1, signal } = {}) {
  return request(`${closureAdminPath(requestId, 'comunicacoes/')}?page=${encodeURIComponent(page)}`, { signal, cache: 'no-store' });
}

export async function registerAdminClosurePreparation(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, 'preparacoes/'), {
    method: 'POST', body: JSON.stringify({ expected_version: expectedVersion }),
  });
}

export async function updateAdminClosureCommunication(requestId, communicationId, payload) {
  return request(closureAdminPath(requestId, `comunicacoes/${encodeURIComponent(communicationId)}/`), {
    method: 'PATCH', body: JSON.stringify(payload),
  });
}

export async function getAdminClosureEligibility(requestId, { signal } = {}) {
  return request(closureAdminPath(requestId, 'elegibilidade/'), { signal, cache: 'no-store' });
}

export async function authorizeAdminClosure(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, 'autorizar/'), {
    method: 'POST', body: JSON.stringify({ expected_version: expectedVersion, confirmation: 'AUTORIZAR ENCERRAMENTO' }),
  });
}

export async function executeAdminClosure(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, 'executar/'), {
    method: 'POST', body: JSON.stringify({ expected_version: expectedVersion, confirmation: 'DESATIVAR CONTA' }),
  });
}

export async function reactivateAdminClosure(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, 'reativar/'), {
    method: 'POST', body: JSON.stringify({ expected_version: expectedVersion, confirmation: 'REATIVAR CONTA' }),
  });
}

export async function resetAdminClosureAuthorization(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, 'reabrir-analise/'), {
    method: 'POST', body: JSON.stringify({ expected_version: expectedVersion, confirmation: 'REABRIR ANALISE' }),
  });
}

export async function getPreferencias() {
  return request('/users/preferencias/');
}

export async function updatePreferencias(preferencias) {
  return request('/users/preferencias/', {
    method: 'PATCH',
    body: JSON.stringify(preferencias),
  });
}

export async function deletePreferencias() {
  return request('/users/preferencias/', { method: 'DELETE' });
}
