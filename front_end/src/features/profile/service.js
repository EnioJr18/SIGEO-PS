import { request } from "../../shared/http/client.js";

export async function getProfile() {
  return request("/users/perfil/");
}

export const getPerfil = async () => {
  return request("/users/perfil/");
};

export const updatePerfil = async (dados) => {
  return request("/users/perfil/", {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
};
