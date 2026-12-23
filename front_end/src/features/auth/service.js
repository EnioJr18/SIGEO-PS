import { request, API_BASE } from "../../shared/http/client.js";
import { revokeAndClearSession } from "./authSession.js";
export async function registerUser(payload) {
  return request("/users/register/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginUser(payload) {
  return request("/users/login/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logoutUser() {
  return revokeAndClearSession(API_BASE);
}

export const changePassword = async (payload) =>
  request("/users/password/change/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
