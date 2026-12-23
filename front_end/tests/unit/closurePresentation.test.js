import assert from "node:assert/strict";
import { test } from "node:test";
import { presentClosureRequest } from "../../src/features/privacy/components/closurePresentation.js";

test("all closure states have factual labels and eligibility", () => {
  for (const [status, canCancel, canRequest] of [
    ["solicitada", true, false],
    ["em_analise", true, false],
    ["suspensa", true, false],
    ["indeferida", false, true],
    ["cancelada", false, true],
  ]) {
    const value = presentClosureRequest({
      status,
      public_message: "Conta ativa.",
    });
    assert.equal(value.canCancel, canCancel);
    assert.equal(value.canRequest, canRequest);
    assert.ok(value.label);
    assert.equal(value.message, "Conta ativa.");
    assert.doesNotMatch(value.label, /concluída|eliminada|encerrada/i);
  }
});

test("unknown state does not offer an unsafe action", () => {
  const value = presentClosureRequest({ status: "future" });
  assert.equal(value.canCancel, false);
  assert.equal(value.canRequest, false);
});

test("authorization and deactivation states never offer subject cancellation", () => {
  for (const status of ["autorizada", "concluida"]) {
    const value = presentClosureRequest({
      status,
      public_message: "Estado atualizado.",
    });
    assert.equal(value.canCancel, false);
    assert.equal(value.canRequest, false);
  }
  assert.equal(
    presentClosureRequest({ status: "em_analise", can_cancel: false })
      .canCancel,
    false,
  );
  assert.equal(presentClosureRequest({ status: "reativada" }).canRequest, true);
});
