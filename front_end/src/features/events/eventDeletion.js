export function eventDeletionErrorMessage(error) {
  if (
    error?.status === 409 &&
    error?.data?.code === "event_deletion_conflict"
  ) {
    return "Este projeto possui inscrições ou avaliações e não pode ser excluído.";
  }
  return error?.message || "Não foi possível excluir o projeto.";
}

export async function deleteEventAndUpdate(
  eventId,
  { deleteEvent, refreshEvents, removeEnrollmentRows },
) {
  await deleteEvent(eventId);
  await refreshEvents?.();
  removeEnrollmentRows(eventId);
}
