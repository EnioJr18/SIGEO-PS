import assert from "node:assert/strict";
import test from "node:test";

import { getLinkComprovacao } from "../../src/shared/utils/eventos.js";

test("event links accept absolute HTTP and HTTPS URLs", () => {
  assert.equal(
    getLinkComprovacao({ link_comprovacao: " https://example.org/path?q=1 " }),
    "https://example.org/path?q=1",
  );
  assert.equal(
    getLinkComprovacao({ link: "http://localhost:8000/evento" }),
    "http://localhost:8000/evento",
  );
});

test("event links reject dangerous or malformed destinations", () => {
  for (const link of [
    "javascript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "file:///etc/passwd",
    "//example.org",
    "/evento",
    "https://",
    "",
  ]) {
    assert.equal(getLinkComprovacao({ link_comprovacao: link }), "", link);
  }
});
