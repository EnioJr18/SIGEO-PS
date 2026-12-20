import { request } from "../../shared/http/client.js";
export async function geocodificarEndereco(query) {
  const params = new URLSearchParams();
  params.set("q", query.trim());

  return request(`/eventos/geocodificar/?${params.toString()}`);
}
