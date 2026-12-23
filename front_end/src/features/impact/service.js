import { request } from "../../shared/http/client.js";
export async function getImpactoSocial() {
  return request("/eventos/impacto-social/");
}
