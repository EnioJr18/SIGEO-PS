import assert from "node:assert/strict";
import test from "node:test";

import {
  deleteEventAndUpdate,
  eventDeletionErrorMessage,
} from "../../src/features/events/eventDeletion.js";

test("event deletion conflict gives clear feedback without exposing server data", () => {
  const error = Object.assign(new Error("server detail"), {
    status: 409,
    data: { code: "event_deletion_conflict" },
  });
  assert.equal(
    eventDeletionErrorMessage(error),
    "Este projeto possui inscrições ou avaliações e não pode ser excluído.",
  );
});

test("other deletion failures keep their existing message", () => {
  assert.equal(
    eventDeletionErrorMessage(new Error("Falha de conexão")),
    "Falha de conexão",
  );
  assert.equal(
    eventDeletionErrorMessage(null),
    "Não foi possível excluir o projeto.",
  );
});

test("successful deletion refreshes the event list and removes its enrollment rows", async () => {
  const calls = [];
  let rows = [{ evento: 1 }, { evento: 2 }];
  await deleteEventAndUpdate(1, {
    deleteEvent: async (id) => {
      calls.push(`delete:${id}`);
    },
    refreshEvents: async () => {
      calls.push("refresh");
    },
    removeEnrollmentRows: (id) => {
      calls.push("remove");
      rows = rows.filter((row) => row.evento !== id);
    },
  });
  assert.deepEqual(calls, ["delete:1", "refresh", "remove"]);
  assert.deepEqual(rows, [{ evento: 2 }]);
});

test("409 leaves the event and enrollment rows visible without a success update", async () => {
  const calls = [];
  const rows = [{ evento: 1 }];
  const conflict = Object.assign(new Error("Conflict"), {
    status: 409,
    data: { code: "event_deletion_conflict" },
  });
  await assert.rejects(
    deleteEventAndUpdate(1, {
      deleteEvent: async () => {
        throw conflict;
      },
      refreshEvents: async () => {
        calls.push("refresh");
      },
      removeEnrollmentRows: () => {
        calls.push("remove");
      },
    }),
    (error) => error === conflict,
  );
  assert.deepEqual(calls, []);
  assert.deepEqual(rows, [{ evento: 1 }]);
});
