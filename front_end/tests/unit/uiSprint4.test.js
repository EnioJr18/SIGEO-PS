import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

let vite;
let Input;
let ConfirmDialog;
let EventCard;
let Button;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
  });
  ({ default: Input } = await vite.ssrLoadModule("/src/shared/ui/Input.jsx"));
  ({ default: ConfirmDialog } = await vite.ssrLoadModule(
    "/src/shared/ui/ConfirmDialog.jsx",
  ));
  ({ default: EventCard } = await vite.ssrLoadModule(
    "/src/features/events/components/EventCard.jsx",
  ));
  ({ default: Button } = await vite.ssrLoadModule("/src/shared/ui/Button.jsx"));
});

after(async () => {
  await vite.close();
});

test("input links its label, helper text and validation error without a supplied id", () => {
  const html = renderToStaticMarkup(
    createElement(Input, {
      label: "Seu nome",
      error: "Informe seu nome",
      "aria-describedby": "name-help",
    }),
  );
  const id = html.match(/<label for="([^"]+)"/)?.[1];
  assert.ok(id);
  assert.match(html, new RegExp(`id="${id}"`));
  assert.match(html, new RegExp(`aria-describedby="name-help ${id}-error"`));
  assert.match(html, /aria-invalid="true"/);
});

test("confirmation dialog announces title and details, while a closed dialog stays absent", () => {
  const props = {
    open: true,
    title: "Excluir projeto?",
    description: "Confirme a exclusão.",
    onCancel() {},
    onConfirm() {},
  };
  const html = renderToStaticMarkup(createElement(ConfirmDialog, props));
  assert.match(html, /role="dialog"/);
  assert.match(html, /aria-modal="true"/);
  assert.match(html, /aria-labelledby="[^"]+"/);
  assert.match(html, /aria-describedby="[^"]+"/);
  assert.equal(
    renderToStaticMarkup(
      createElement(ConfirmDialog, { ...props, open: false }),
    ),
    "",
  );
});

test("event cards keep category and location readable on narrow layouts", () => {
  const html = renderToStaticMarkup(
    createElement(EventCard, {
      evento: {
        id: 12,
        titulo: "Projeto",
        categoria: "assistencia_social",
        cidade: "Cidade de exemplo",
        vagas: 4,
      },
      onDetails() {},
    }),
  );
  assert.match(html, /assistencia_social/);
  assert.match(html, /Cidade de exemplo/);
  assert.doesNotMatch(html, /class="truncate"/);
});

test("only identified demonstration events receive the visual badge", () => {
  const base = { id: 12, titulo: "Projeto", categoria: "cultura", vagas: 4 };
  const demo = renderToStaticMarkup(
    createElement(EventCard, {
      evento: { ...base, demonstrativo: true },
      onDetails() {},
    }),
  );
  const regular = renderToStaticMarkup(
    createElement(EventCard, {
      evento: base,
      onDetails() {},
    }),
  );
  assert.match(demo, /Evento demonstrativo/);
  assert.doesNotMatch(regular, /Evento demonstrativo/);
});

test("button variants keep explicit colors, focus and disabled states", () => {
  const emerald = renderToStaticMarkup(
    createElement(
      Button,
      { variant: "primary", disabled: true },
      "Novo Projeto",
    ),
  );
  assert.match(emerald, /bg-emerald-600/);
  assert.match(emerald, /hover:bg-emerald-500/);
  assert.match(emerald, /text-white/);
  assert.match(emerald, /focus-visible:ring-2/);
  assert.match(emerald, /disabled:opacity-70/);
  assert.match(emerald, /disabled=""/);

  const dark = renderToStaticMarkup(
    createElement(
      Button,
      { variant: "dark", type: "submit" },
      "Salvar Alterações",
    ),
  );
  assert.match(dark, /bg-slate-800/);
  assert.match(dark, /hover:bg-slate-700/);
  assert.match(dark, /text-white/);
  assert.match(dark, /border-slate-800/);
  assert.match(dark, /focus-visible:ring-2/);
});
