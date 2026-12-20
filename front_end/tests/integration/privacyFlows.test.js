import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { createServer } from "vite";

const values = new Map();
globalThis.localStorage = {
  getItem: (key) => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, String(value)),
  removeItem: (key) => values.delete(key),
  clear: () => values.clear(),
};
globalThis.window = new EventTarget();

let vite;
let api;
let Cadastro;
let AddressAutocomplete;
let CriarEvento;
let RecomendacaoCard;
let preferenceState;
let enrollmentErrors;

before(async () => {
  vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false },
    esbuild: { jsx: "automatic" },
  });
  [
    api,
    { default: Cadastro },
    { default: AddressAutocomplete },
    { default: CriarEvento },
    { default: RecomendacaoCard },
    preferenceState,
    enrollmentErrors,
  ] = await Promise.all([
    vite.ssrLoadModule("/src/api.js"),
    vite.ssrLoadModule("/src/features/auth/pages/Cadastro.jsx"),
    vite.ssrLoadModule("/src/features/location/AddressAutocomplete.jsx"),
    vite.ssrLoadModule("/src/features/events/pages/CriarEvento.jsx"),
    vite.ssrLoadModule(
      "/src/features/recommendations/components/RecomendacaoCard.jsx",
    ),
    vite.ssrLoadModule(
      "/src/features/preferences/components/preferenceState.js",
    ),
    vite.ssrLoadModule("/src/shared/utils/inscricoesRecebidas.js"),
  ]);
});
after(async () => {
  await vite.close();
});

test("registration requires ten characters in both password fields and shows factual notice", () => {
  const html = renderToStaticMarkup(
    createElement(
      MemoryRouter,
      null,
      createElement(Cadastro, { onSubmit: async () => {} }),
    ),
  );
  assert.equal((html.match(/minLength="10"/g) || []).length, 2);
  assert.match(html, /A senha deve ter pelo menos 10 caracteres/);
  assert.match(
    html,
    /nome de usuário e e-mail podem ser exibidos ao organizador/,
  );
});

test("address search explains external transmission without claiming a privacy policy", () => {
  const html = renderToStaticMarkup(
    createElement(AddressAutocomplete, {
      value: "",
      onChange: () => {},
    }),
  );
  assert.match(html, /O texto pesquisado é enviado/);
  assert.match(html, /Nominatim/);
  assert.doesNotMatch(html, /Política de Privacidade/);
});

test("event description and recommendation cards explain possible Gemini transmission", () => {
  const eventForm = renderToStaticMarkup(
    createElement(MemoryRouter, null, createElement(CriarEvento, {})),
  );
  assert.match(eventForm, /podem ser enviados ao Gemini/);

  const recommendation = renderToStaticMarkup(
    createElement(
      MemoryRouter,
      null,
      createElement(RecomendacaoCard, {
        resultado: {
          evento: {
            id: 1,
            titulo: "Projeto",
            descricao: "Descrição",
            categoria: "educacao",
            vagas: 2,
          },
          pontuacao: 80,
          detalhamento: {},
          justificativas: [],
        },
        onDetails: () => {},
      }),
    ),
  );
  assert.match(
    recommendation,
    /resumo da compatibilidade pode ser enviado ao Gemini/,
  );
});

test("received enrollments request only the selected event", async () => {
  let requestedUrl;
  globalThis.fetch = async (url) => {
    requestedUrl = url;
    return new Response(JSON.stringify([{ id: 1, evento: 7 }]), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };
  assert.deepEqual(await api.getInscricoesRecebidas(7), [{ id: 1, evento: 7 }]);
  assert.ok(requestedUrl.endsWith("/eventos/inscricoes-recebidas/?evento=7"));
  await api.getInscricoesRecebidas();
  assert.ok(requestedUrl.endsWith("/eventos/inscricoes-recebidas/"));
});

test("received enrollments distinguish forbidden and missing events", async () => {
  for (const [status, expected] of [
    [403, /não tem permissão/],
    [404, /não encontrado/],
  ]) {
    globalThis.fetch = async () =>
      new Response(JSON.stringify({ detail: "Erro" }), {
        status,
        headers: { "Content-Type": "application/json" },
      });
    await assert.rejects(api.getInscricoesRecebidas(7), (error) => {
      assert.equal(error.status, status);
      assert.match(
        enrollmentErrors.inscricoesRecebidasErrorMessage(error),
        expected,
      );
      return true;
    });
  }
});

test("preference state distinguishes missing, saved inactive and saved active", () => {
  assert.equal(
    preferenceState.savedPreferenceState({ cadastradas: false }),
    "absent",
  );
  assert.equal(
    preferenceState.savedPreferenceState({
      cadastradas: true,
      personalizacao_ativa: false,
    }),
    "inactive",
  );
  assert.equal(
    preferenceState.savedPreferenceState({
      cadastradas: true,
      personalizacao_ativa: true,
    }),
    "active",
  );
  assert.match(
    preferenceState.savedPreferenceLabel("absent"),
    /Nenhuma preferência/,
  );
  assert.match(preferenceState.savedPreferenceLabel("inactive"), /desativada/);
  assert.match(preferenceState.savedPreferenceLabel("active"), /ativa/);
});
