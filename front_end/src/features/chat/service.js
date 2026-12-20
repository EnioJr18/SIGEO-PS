import { request } from "../../shared/http/client.js";

export async function sendChatMessage(message, { history = [], signal } = {}) {
  return request("/ai/chat/", {
    method: "POST",
    body: JSON.stringify({ message, history }),
    signal,
  });
}
