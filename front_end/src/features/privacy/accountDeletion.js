import { deletePerfil } from "./service.js";
import { clearSession } from "../auth/authSession.js";

export const ACCOUNT_DELETION_CONFLICT_MESSAGE =
  "Sua conta possui registros associados. O encerramento exige um procedimento específico que ainda não está disponível. Você pode continuar usando a plataforma.";

export async function deleteAccountAndClearSession() {
  await deletePerfil();
  clearSession();
}

export function accountDeletionErrorMessage(error) {
  if (
    error?.status === 409 &&
    error?.data?.code === "account_deletion_conflict"
  ) {
    return ACCOUNT_DELETION_CONFLICT_MESSAGE;
  }
  return "Erro ao tentar excluir a conta.";
}
