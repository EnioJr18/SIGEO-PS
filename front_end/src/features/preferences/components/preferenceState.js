export function savedPreferenceState(data) {
  if (!data?.cadastradas) return "absent";
  return data.personalizacao_ativa ? "active" : "inactive";
}

export function savedPreferenceLabel(state) {
  if (state === "active")
    return "Preferências salvas; a personalização está ativa.";
  if (state === "inactive")
    return "Preferências salvas; a personalização está desativada.";
  return "Nenhuma preferência foi salva ainda.";
}
