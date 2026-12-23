import { request } from "../../shared/http/client.js";

export async function getRecommendedEvents({ signal } = {}) {
  return request("/eventos/recomendados/", { signal, cache: "no-store" });
}

export async function getRecommendationExplanation(eventoId, { signal } = {}) {
  return request("/ai/explicar-recomendacao/", {
    method: "POST",
    body: JSON.stringify({ evento_id: eventoId }),
    signal,
  });
}
