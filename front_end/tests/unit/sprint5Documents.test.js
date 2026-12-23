import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { createServer } from "vite";

let vite;
let DocumentosLegais;
let PasswordChangeForm;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
  ({ default: DocumentosLegais } = await vite.ssrLoadModule(
    "/src/features/privacy/pages/DocumentosLegais.jsx",
  ));
  ({ default: PasswordChangeForm } = await vite.ssrLoadModule(
    "/src/features/auth/components/PasswordChangeForm.jsx",
  ));
});

after(async () => {
  await vite.close();
});

for (const path of ["/privacidade", "/termos"]) {
  test(`${path} identifica o texto como rascunho e liga os documentos`, () => {
    const html = renderToStaticMarkup(
      createElement(
        MemoryRouter,
        { initialEntries: [path] },
        createElement(DocumentosLegais),
      ),
    );
    assert.match(html, /Rascunho informativo em revisão/);
    assert.match(html, /href="\/privacidade"/);
    assert.match(html, /href="\/termos"/);
    assert.doesNotMatch(html, /juridicamente aprovado/i);
  });
}

test("alteração de senha pede as três credenciais sem exibir valores", () => {
  const html = renderToStaticMarkup(
    createElement(MemoryRouter, null, createElement(PasswordChangeForm)),
  );
  for (const field of [
    "current_password",
    "new_password",
    "confirm_password",
  ]) {
    assert.match(html, new RegExp(`name="${field}"`));
  }
  assert.match(html, /Segurança da conta/);
  assert.match(html, /type="password"/);
});
