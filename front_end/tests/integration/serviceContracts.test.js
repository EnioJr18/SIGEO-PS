import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createServer } from "vite";
let vite;
before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
});
after(async () => {
  await vite.close();
});
test("compatibility facade preserves the exports and shared client of every feature service", async () => {
  const api = await vite.ssrLoadModule("/src/api.js");
  const all = new Set(["API_BASE"]);
  for (const feature of [
    "auth",
    "chat",
    "enrollments",
    "events",
    "impact",
    "location",
    "preferences",
    "privacy",
    "profile",
    "recommendations",
  ]) {
    const service = await vite.ssrLoadModule(
      `/src/features/${feature}/service.js`,
    );
    for (const name of Object.keys(service)) {
      assert.equal(
        api[name],
        service[name],
        `Facade must preserve ${feature}.${name}`,
      );
      assert.equal(all.has(name), false, `Duplicate API ownership: ${name}`);
      all.add(name);
    }
  }
  assert.deepEqual(Object.keys(api).sort(), [...all].sort());
});
