export function closurePanelErrorMessage(error, action) {
  if (error?.status === 409)
    return "O estado da solicitação mudou. Consulte a informação atualizada.";
  if (error?.status === 429)
    return "Muitas tentativas. Aguarde antes de tentar novamente.";
  if (error?.status === 503)
    return "Serviço temporariamente indisponível. Tente novamente mais tarde.";
  const messages = {
    load: "Não foi possível consultar sua solicitação.",
    create: "Não foi possível registrar a solicitação.",
    cancel: "Não foi possível cancelar a solicitação.",
  };
  return messages[action] || messages.load;
}

export async function loadClosureList(getRequests) {
  const data = await getRequests();
  return Array.isArray(data) ? data : [];
}

export async function refreshClosureAfterConflict(
  error,
  getRequests,
  isCurrentSession,
) {
  if (error?.status !== 409 || !isCurrentSession()) return null;
  try {
    const updated = await loadClosureList(getRequests);
    return isCurrentSession() ? updated : null;
  } catch {
    return null;
  }
}
