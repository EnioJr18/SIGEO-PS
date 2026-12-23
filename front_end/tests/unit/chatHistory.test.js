import assert from "node:assert/strict";
import test from "node:test";

import {
  buildChatHistory,
  buildChatRequestPayload,
  buildChatSessionKey,
} from "../../src/features/chat/chatHistory.js";

test("history keeps only supported roles and preserves chronological order", () => {
  const history = buildChatHistory([
    { role: "user", text: "primeira" },
    { role: "system", text: "não enviar" },
    { role: "assistant", text: "segunda" },
  ]);

  assert.deepEqual(history, [
    { role: "user", content: "primeira" },
    { role: "assistant", content: "segunda" },
  ]);
});

test("history drops old messages beyond the ten-message window", () => {
  const history = buildChatHistory(
    Array.from({ length: 12 }, (_, index) => ({
      role: "user",
      text: `mensagem-${index}`,
    })),
  );

  assert.equal(history.length, 10);
  assert.equal(history[0].content, "mensagem-2");
  assert.equal(history.at(-1).content, "mensagem-11");
});

test("history stays under individual and total character limits", () => {
  const history = buildChatHistory(
    Array.from({ length: 5 }, (_, index) => ({
      role: "assistant",
      text: String(index).repeat(1200),
    })),
  );

  assert.equal(history.length, 4);
  assert.ok(history.every((item) => item.content.length <= 1000));
  assert.ok(
    history.reduce((total, item) => total + item.content.length, 0) <= 4000,
  );
});

test("request payload contains the current message once and previous turns separately", () => {
  const payload = buildChatRequestPayload("mensagem atual", [
    { role: "assistant", text: "mensagem anterior" },
  ]);

  assert.equal(payload.message, "mensagem atual");
  assert.deepEqual(payload.history, [
    { role: "assistant", content: "mensagem anterior" },
  ]);
  assert.equal(
    payload.history.some((item) => item.content === payload.message),
    false,
  );
});

test("session key changes for logout, role or account changes", () => {
  const participant = buildChatSessionKey({
    authStatus: "authenticated",
    userId: 10,
    userRole: "comum",
  });

  assert.notEqual(
    participant,
    buildChatSessionKey({
      authStatus: "anonymous",
      userId: null,
      userRole: "",
    }),
  );
  assert.notEqual(
    participant,
    buildChatSessionKey({
      authStatus: "authenticated",
      userId: 11,
      userRole: "comum",
    }),
  );
  assert.notEqual(
    participant,
    buildChatSessionKey({
      authStatus: "authenticated",
      userId: 10,
      userRole: "organizador",
    }),
  );
});
