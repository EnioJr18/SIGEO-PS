import assert from "node:assert/strict";
import test from "node:test";
import { validateProductionApiUrl } from "../../vite.config.js";

test("requires an explicit API URL for production builds", () => {
  assert.throws(() => validateProductionApiUrl(undefined), /VITE_API_URL/);
  assert.throws(() => validateProductionApiUrl(" "), /VITE_API_URL/);
});

test("rejects insecure, local or credential-bearing URLs", () => {
  for (const url of [
    "http://api.example.invalid/api",
    "https://localhost/api",
    "https://user:password@api.example.invalid/api",
    "https://api.example.invalid/api?key=test",
    "https://api.example.invalid",
    "https://api.example.invalid/wrong",
  ]) {
    assert.throws(() => validateProductionApiUrl(url), /VITE_API_URL/);
  }
  assert.doesNotThrow(() =>
    validateProductionApiUrl("https://api.example.invalid/api"),
  );
});
