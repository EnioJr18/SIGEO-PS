export const projectCategoryLabel = {
  futuro_ativo: "Futuro ativo · exige análise de cancelamento",
  futuro_cancelado: "Futuro já cancelado",
  passado_sem_confirmacao_conclusao: "Data passada · conclusão não verificada",
};

export const communicationStatusLabel = {
  pendente: "Pendente",
  registrada: "Tentativa manual registrada (entrega não confirmada)",
  falha: "Tentativa falhou",
  impossivel: "Contato indisponível",
};

export function canRegisterPreparation(plan) {
  return ["em_analise", "suspensa"].includes(plan?.solicitacao_status);
}

export function closureAdminError(error) {
  if (error?.status === 409)
    return "Os dados mudaram. A prévia foi atualizada; revise antes de repetir a ação.";
  if (error?.status === 403)
    return "Sua conta não possui a permissão de análise de encerramentos.";
  if (error?.status === 404)
    return "A solicitação ou o registro não foi encontrado.";
  return error?.message || "Não foi possível carregar a preparação.";
}
