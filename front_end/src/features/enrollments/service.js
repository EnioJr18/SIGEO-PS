import { request } from "../../shared/http/client.js";
export async function inscreverEvento(eventoId) {
  return request("/eventos/inscricoes/", {
    method: "POST",
    body: JSON.stringify({ evento: eventoId }),
  });
}

export async function getInscricoesRecebidas(eventoId) {
  const query =
    eventoId == null ? "" : `?evento=${encodeURIComponent(eventoId)}`;
  return request(`/eventos/inscricoes-recebidas/${query}`);
}

export const cancelarInscricao = async (eventoId) => {
  await request(`/eventos/${eventoId}/cancelar-inscricao/`, {
    method: "DELETE",
  });

  return true;
};

export async function getMinhasInscricoes() {
  return request("/eventos/minhas-inscricoes/");
}

export async function avaliarEvento(eventoId, payload) {
  return request(`/eventos/${eventoId}/avaliar/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export const getMinhasAvaliacoes = async () =>
  request("/eventos/minhas-avaliacoes/", { cache: "no-store" });
