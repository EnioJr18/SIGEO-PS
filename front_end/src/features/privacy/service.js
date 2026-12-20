import { request } from "../../shared/http/client.js";

export const deletePerfil = async () => {
  await request("/users/perfil/", {
    method: "DELETE",
  });

  return true;
};

export async function getClosureRequests() {
  return request("/users/encerramento/", { cache: "no-store" });
}

export async function createClosureRequest() {
  return request("/users/encerramento/", {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function cancelClosureRequest(requestId) {
  return request(
    `/users/encerramento/${encodeURIComponent(requestId)}/cancelar/`,
    {
      method: "POST",
      body: JSON.stringify({}),
    },
  );
}

const closureAdminPath = (requestId, suffix) =>
  `/admin/privacy-requests/${encodeURIComponent(requestId)}/${suffix}`;

export async function getAdminClosureRequests({ page = 1, signal } = {}) {
  return request(`/admin/privacy-requests/?page=${encodeURIComponent(page)}`, {
    signal,
    cache: "no-store",
  });
}

export async function getAdminClosurePlan(requestId, { signal } = {}) {
  return request(closureAdminPath(requestId, "plano/"), {
    signal,
    cache: "no-store",
  });
}

export async function getAdminClosurePending(requestId, { signal } = {}) {
  return request(closureAdminPath(requestId, "pendencias/"), {
    signal,
    cache: "no-store",
  });
}

export async function getAdminClosureAffected(
  requestId,
  { page = 1, signal } = {},
) {
  return request(
    `${closureAdminPath(requestId, "inscricoes-afetadas/")}?page=${encodeURIComponent(page)}`,
    { signal, cache: "no-store" },
  );
}

export async function getAdminClosureCommunications(
  requestId,
  { page = 1, signal } = {},
) {
  return request(
    `${closureAdminPath(requestId, "comunicacoes/")}?page=${encodeURIComponent(page)}`,
    { signal, cache: "no-store" },
  );
}

export async function registerAdminClosurePreparation(
  requestId,
  expectedVersion,
) {
  return request(closureAdminPath(requestId, "preparacoes/"), {
    method: "POST",
    body: JSON.stringify({ expected_version: expectedVersion }),
  });
}

export async function updateAdminClosureCommunication(
  requestId,
  communicationId,
  payload,
) {
  return request(
    closureAdminPath(
      requestId,
      `comunicacoes/${encodeURIComponent(communicationId)}/`,
    ),
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
}

export async function getAdminClosureEligibility(requestId, { signal } = {}) {
  return request(closureAdminPath(requestId, "elegibilidade/"), {
    signal,
    cache: "no-store",
  });
}

export async function authorizeAdminClosure(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, "autorizar/"), {
    method: "POST",
    body: JSON.stringify({
      expected_version: expectedVersion,
      confirmation: "AUTORIZAR ENCERRAMENTO",
    }),
  });
}

export async function executeAdminClosure(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, "executar/"), {
    method: "POST",
    body: JSON.stringify({
      expected_version: expectedVersion,
      confirmation: "DESATIVAR CONTA",
    }),
  });
}

export async function reactivateAdminClosure(requestId, expectedVersion) {
  return request(closureAdminPath(requestId, "reativar/"), {
    method: "POST",
    body: JSON.stringify({
      expected_version: expectedVersion,
      confirmation: "REATIVAR CONTA",
    }),
  });
}

export async function resetAdminClosureAuthorization(
  requestId,
  expectedVersion,
) {
  return request(closureAdminPath(requestId, "reabrir-analise/"), {
    method: "POST",
    body: JSON.stringify({
      expected_version: expectedVersion,
      confirmation: "REABRIR ANALISE",
    }),
  });
}
