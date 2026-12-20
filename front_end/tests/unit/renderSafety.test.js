import assert from "node:assert/strict";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

test("event card renders untrusted text without creating HTML elements or handlers", async () => {
  const vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
    esbuild: { jsx: "automatic" },
  });
  try {
    const { default: EventCard } = await vite.ssrLoadModule(
      "/src/features/events/components/EventCard.jsx",
    );
    const html = renderToStaticMarkup(
      createElement(EventCard, {
        evento: {
          id: 1,
          titulo: '<img src=x onerror="alert(1)">',
          descricao: '<script>alert("x")</script> & ação 😊',
          categoria: "Saúde",
          endereco: "Rua <svg onload=alert(1)>",
        },
      }),
    );
    assert.ok(html.includes("&lt;img"));
    assert.ok(html.includes("&lt;script"));
    assert.ok(html.includes("&lt;svg"));
    assert.ok(html.includes("&amp; ação 😊"));
    assert.ok(!html.includes("<script>"));
    assert.ok(!html.includes("<img src=x"));
  } finally {
    await vite.close();
  }
});
