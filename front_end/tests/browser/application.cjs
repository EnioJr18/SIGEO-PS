// Run against a local Vite server. Playwright is supplied externally; no app dependency.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const assert = require("node:assert/strict");
const base = process.env.SIGEO_BROWSER_URL || "http://127.0.0.1:5182";
const events = Array.from({ length: 24 }, (_, i) => ({
  id: i + 1,
  titulo: `Projeto ${String(i + 1).padStart(2, "0")}`,
  descricao: "Atividade simulada local",
  categoria: i % 2 ? "educacao" : "saude",
  data_hora: new Date(
    Date.now() + (i < 16 ? i + 1 : -i) * 86400000,
  ).toISOString(),
  cancelado: i === 22,
  vagas: 10,
  endereco: "Local simulado",
  localizacao: { type: "Point", coordinates: [-35.7, -9.6] },
  organizador: 2,
}));
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const context = await browser.newContext({
      viewport: { width: 1366, height: 900 },
    });
    let role = "comum",
      enrollments = [],
      calls = [];
    await context.route("**/*", async (route) => {
      const req = route.request(),
        url = new URL(req.url());
      if (url.origin !== base) return route.abort();
      if (!url.pathname.startsWith("/api/")) return route.continue();
      const path = url.pathname.slice(4),
        method = req.method();
      calls.push({ path, method });
      let data = [];
      if (path === "/users/login/") {
        role =
          JSON.parse(req.postData()).username === "organizador"
            ? "organizador"
            : "comum";
        data = { access: "local-test-access", refresh: "local-test-refresh" };
      } else if (path === "/users/perfil/")
        data = {
          id: role === "comum" ? 1 : 2,
          username: role === "comum" ? "participante" : "organizador",
          first_name: "Teste",
          email: "teste@example.invalid",
          role,
          can_manage_closure: false,
        };
      else if (path === "/users/preferencias/")
        data = {
          categorias_interesse: [],
          habilidades: [],
          dias_disponiveis: [],
          periodos_disponiveis: [],
          personalizacao_ativa: false,
        };
      else if (path === "/users/encerramento/") data = { results: [] };
      else if (path === "/ai/chat/")
        data = {
          response: "Resposta simulada do assistente",
          origem: "fallback",
        };
      else if (path === "/eventos/recomendados/")
        data = {
          estado: "ok",
          resultados: [
            {
              evento: events[0],
              pontuacao: 85,
              justificativas: ["Categoria compatível"],
              detalhamento: {},
              dimensoes_nao_avaliadas: [],
            },
          ],
        };
      else if (path === "/eventos/inscricoes/" && method === "POST") {
        enrollments = [{ id: 1, evento: 1, status: "confirmada" }];
        data = enrollments[0];
      } else if (path.includes("cancelar-inscricao")) {
        enrollments = [];
        data = { status: "cancelada" };
      } else if (path.includes("minhas-inscricoes")) data = enrollments;
      else if (path === "/eventos/") data = events;
      else if (/^\/eventos\/\d+\/$/.test(path))
        data = events[Number(path.split("/")[2]) - 1];
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(data),
      });
    });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(base + "/perfil");
    await page.waitForURL("**/login");
    console.log("PASS protected anonymous route");
    const login = async (name) => {
      await page.goto(base + "/login");
      await page.getByLabel("E-mail ou usuário").fill(name);
      await page
        .getByLabel("Senha", { exact: true })
        .fill("Local-Test-Password-Only!");
      await page.getByRole("button", { name: "Entrar na plataforma" }).click();
      await page.waitForURL(base + "/");
    };
    await login("participante");
    console.log("PASS participant login");
    await page.locator(".leaflet-container").waitFor();
    console.log("PASS lazy map mounted without remote tiles");
    await page.goto(base + "/projetos");
    await page.getByText("Mostrando 1–10 de 24 projetos").waitFor();
    await page
      .getByRole("heading", { name: "Projetos recomendados para você" })
      .waitFor();
    console.log("PASS authenticated recommendations");
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      ),
      false,
    );
    await page.getByRole("button", { name: "Abrir menu", exact: true }).click();
    await page
      .getByRole("button", { name: "Fechar menu", exact: true })
      .click();
    await page.setViewportSize({ width: 1366, height: 900 });
    console.log("PASS mobile projects and menu");

    await page.getByRole("button", { name: "Próxima" }).click();
    await page.getByText("Página 2 de 3").waitFor();
    await page.getByRole("button", { name: "Próxima" }).click();
    await page.getByText("Página 3 de 3").waitFor();
    await page
      .getByRole("combobox", { name: "Ordenar projetos" })
      .selectOption("name-desc");
    await page.getByText("Página 1 de 3").waitFor();
    console.log("PASS pagination and sorting reset");
    await page
      .getByRole("button", { name: "Ver detalhes de Projeto 16" })
      .click();
    await page.getByRole("dialog").waitFor();
    await page
      .getByRole("button", { name: "Inscrever-se", exact: true })
      .click();
    await page.getByText("Inscrição confirmada com sucesso!").waitFor();
    console.log("PASS enrollment service and feedback");
    await page
      .getByRole("button", { name: "Fechar detalhes do projeto" })
      .click();
    await page
      .getByRole("button", { name: "Abrir assistente virtual" })
      .click();
    await page
      .getByLabel("Mensagem para o assistente de IA")
      .fill("Quais projetos?");
    await page.getByRole("button", { name: "Enviar mensagem" }).click();
    await page.getByText("Resposta simulada do assistente").waitFor();
    console.log("PASS chatbot");
    await page.goto(base + "/perfil");
    await page.getByRole("button", { name: "Salvar Alterações" }).waitFor();
    await page
      .getByLabel("Senha atual", { exact: true })
      .fill("Local-Old-Password!");
    await page
      .getByLabel("Nova senha", { exact: true })
      .fill("Local-New-Password!");
    await page
      .getByLabel("Confirmar nova senha", { exact: true })
      .fill("Local-New-Password!");
    await page
      .getByRole("button", { name: "Alterar senha", exact: true })
      .click();
    await page.waitForURL("**/login");
    console.log("PASS password change clears session");
    await login("organizador");
    await page.goto(base + "/painel");
    await page
      .getByRole("button", { name: "Novo Projeto", exact: true })
      .click();
    await page.waitForURL("**/criar-evento");
    console.log("PASS organizer panel and create navigation");
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "Abrir menu", exact: true }).click();
    await page.getByRole("button", { name: "Sair da conta" }).click();
    await page.waitForFunction(
      () =>
        !localStorage.getItem("accessToken") &&
        !localStorage.getItem("refreshToken"),
    );
    await page.goto(base + "/perfil");
    await page.waitForURL("**/login");
    console.log("PASS mobile menu logout and protected route");
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      ),
      false,
    );
    assert.deepEqual(errors, []);
    console.log(
      "PASS no horizontal overflow or uncaught errors; requests=" +
        calls.length,
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
