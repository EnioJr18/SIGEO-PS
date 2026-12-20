import assert from "node:assert/strict";
import { test } from "node:test";
import { isUpcomingEvent } from "../../src/shared/utils/eventos.js";

const now = Date.parse("2026-12-16T12:00:00Z");

test("past and cancelled events are excluded from upcoming groups", () => {
  assert.equal(
    isUpcomingEvent(
      { data_hora: "2026-12-17T12:00:00Z", cancelado: false },
      now,
    ),
    true,
  );
  assert.equal(
    isUpcomingEvent(
      { data_hora: "2026-12-15T12:00:00Z", cancelado: false },
      now,
    ),
    false,
  );
  assert.equal(
    isUpcomingEvent(
      { data_hora: "2026-12-17T12:00:00Z", cancelado: true },
      now,
    ),
    false,
  );
  assert.equal(isUpcomingEvent({ data_hora: null }, now), false);
});
