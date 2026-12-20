const states = {
  solicitada: {
    label: "Solicitada para análise",
    canCancel: true,
    canRequest: false,
  },
  em_analise: { label: "Em análise", canCancel: true, canRequest: false },
  suspensa: { label: "Análise suspensa", canCancel: true, canRequest: false },
  autorizada: {
    label: "Execução autorizada",
    canCancel: false,
    canRequest: false,
  },
  concluida: { label: "Conta desativada", canCancel: false, canRequest: false },
  reativada: { label: "Conta reativada", canCancel: false, canRequest: true },
  indeferida: { label: "Indeferida", canCancel: false, canRequest: true },
  cancelada: { label: "Cancelada", canCancel: false, canRequest: true },
};

export function presentClosureRequest(request) {
  if (!request)
    return { label: "", canCancel: false, canRequest: true, message: "" };
  const state = states[request.status] || {
    label: "Estado indisponível",
    canCancel: false,
    canRequest: false,
  };
  return {
    ...state,
    canCancel: state.canCancel && request.can_cancel !== false,
    message:
      request.public_message || "Consulte o estado atualizado da solicitação.",
  };
}
