export function inscricoesRecebidasErrorMessage(error) {
  if (error?.status === 403)
    return "Você não tem permissão para ver as inscrições deste projeto.";
  if (error?.status === 404)
    return "Projeto não encontrado ou indisponível para sua conta.";
  return "Não foi possível carregar as inscrições deste projeto. Tente novamente.";
}
