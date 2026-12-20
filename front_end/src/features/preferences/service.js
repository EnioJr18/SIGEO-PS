import { request } from "../../shared/http/client.js";

export async function getPreferencias() {
  return request("/users/preferencias/");
}

export async function updatePreferencias(preferencias) {
  return request("/users/preferencias/", {
    method: "PATCH",
    body: JSON.stringify(preferencias),
  });
}

export async function deletePreferencias() {
  return request("/users/preferencias/", { method: "DELETE" });
}
