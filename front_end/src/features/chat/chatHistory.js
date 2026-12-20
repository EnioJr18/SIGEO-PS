export const CHAT_HISTORY_MESSAGE_LIMIT = 10;
export const CHAT_HISTORY_MESSAGE_LENGTH = 1000;
export const CHAT_HISTORY_TOTAL_LENGTH = 4000;

export function buildChatHistory(messages = []) {
  const validMessages = messages
    .filter(
      (item) =>
        (item?.role === "user" || item?.role === "assistant") &&
        typeof item?.text === "string" &&
        item.text.trim(),
    )
    .slice(-CHAT_HISTORY_MESSAGE_LIMIT)
    .map((item) => ({
      role: item.role,
      content: item.text.slice(-CHAT_HISTORY_MESSAGE_LENGTH),
    }));

  let totalLength = validMessages.reduce(
    (total, item) => total + item.content.length,
    0,
  );
  while (validMessages.length && totalLength > CHAT_HISTORY_TOTAL_LENGTH) {
    totalLength -= validMessages.shift().content.length;
  }

  return validMessages;
}

export function buildChatRequestPayload(message, previousMessages) {
  return {
    message,
    history: buildChatHistory(previousMessages),
  };
}

export function buildChatSessionKey({ authStatus, userId, userRole }) {
  return `${authStatus || "anonymous"}:${userId ?? "unknown"}:${userRole || "none"}`;
}
