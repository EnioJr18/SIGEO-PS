import { request } from "../../shared/http/client.js";

export async function listEventos({ search = "", categoria = "" } = {}) {
  const params = new URLSearchParams();

  if (search.trim()) {
    params.set("search", search.trim());
  }

  if (categoria.trim()) {
    params.set("categoria", categoria.trim());
  }

  const query = params.toString();
  return request(`/eventos/${query ? `?${query}` : ""}`);
}

export async function createEvento(payload) {
  return request("/eventos/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function sugerirDescricaoEvento(dados) {
  return request("/ai/sugerir-descricao-evento/", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export const deleteEvento = async (eventoId) => {
  await request(`/eventos/${eventoId}/`, {
    method: "DELETE",
  });

  return true;
};

export const updateEvento = async (eventoId, payload) => {
  return request(`/eventos/${eventoId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
};

export const getEvento = async (eventoId) => {
  return request(`/eventos/${eventoId}/`);
};
