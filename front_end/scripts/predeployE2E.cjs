/* Chrome DevTools Protocol E2E smoke test. Run only against the isolated local test DB. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const FRONTEND = 'http://127.0.0.1:5174';
const API = 'http://127.0.0.1:8000/api';
const PREFIX = '[SIGEO-PS PREDEPLOY E2E]';
const password = process.env.SIGEO_E2E_TEST_PASSWORD;
const username = process.env.SIGEO_E2E_TEST_USER || 'sigeo_e2e_participant';
const logoutOnly = process.argv.includes('--logout-only');
const rolesOnly = process.argv.includes('--roles-only');
if (!password || password.length < 20) throw new Error('Informe somente a senha sintética SIGEO_E2E_TEST_PASSWORD.');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function connect() {
  const tab = await (await fetch('http://127.0.0.1:9223/json/new?about:blank', { method: 'PUT' })).json();
  const socket = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  let counter = 0;
  const pending = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (!message.id || !pending.has(message.id)) return;
    const entry = pending.get(message.id);
    pending.delete(message.id);
    message.error ? entry.reject(new Error(message.error.message)) : entry.resolve(message.result);
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++counter;
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
  await send('Page.enable');
  async function evaluate(expression) {
    const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
    return result.result.value;
  }
  async function navigate(route) {
    await send('Page.navigate', { url: `${FRONTEND}${route}` });
    await waitFor(() => evaluate('document.readyState === "complete"'));
  }
  async function waitFor(predicate, timeout = 10000) {
    const end = Date.now() + timeout;
    while (Date.now() < end) {
      if (await predicate()) return;
      await sleep(150);
    }
    throw new Error('Tempo esgotado ao aguardar a interface.');
  }
  async function fill(selector, value) {
    const result = await evaluate(`(() => {
      const input = document.querySelector(${JSON.stringify(selector)});
      if (!input) return false;
      const setter = Object.getOwnPropertyDescriptor(input instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype, 'value').set;
      setter.call(input, ${JSON.stringify(value)});
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      return input.value === ${JSON.stringify(value)};
    })()`);
    assert.equal(result, true, `Campo ausente: ${selector}`);
  }
  async function click(selector, text) {
    const result = await evaluate(`(() => {
      const nodes = [...document.querySelectorAll(${JSON.stringify(selector)})];
      const node = nodes.find((item) => item.textContent.includes(${JSON.stringify(text)}));
      if (!node) return false;
      node.click(); return true;
    })()`);
    assert.equal(result, true, `Controle ausente: ${text}`);
  }
  async function screenshot(label) {
    const result = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    const output = path.join(os.tmpdir(), `sigeo-predeploy-${label}.png`);
    fs.writeFileSync(output, Buffer.from(result.data, 'base64'));
    return output;
  }
  async function close() {
    socket.close();
    await fetch(`http://127.0.0.1:9223/json/close/${tab.id}`);
  }
  return { send, evaluate, navigate, waitFor, fill, click, screenshot, close };
}

async function run() {
  const events = await (await fetch(`${API}/eventos/`)).json();
  assert.equal(events.length, 8);
  assert.ok(events.every((event) => event.titulo.startsWith(PREFIX)));
  const highEvent = events.find((event) => event.titulo.includes('Compatibilidade alta'));
  const waitlistEvent = events.find((event) => event.titulo.includes('Lista de espera'));
  assert.ok(highEvent && waitlistEvent);
  const browser = await connect();
  const { send, evaluate, navigate, waitFor, fill, click, screenshot } = browser;
  const results = [];
  const step = async (name, action) => {
    try { const detail = await action(); results.push({ name, status: 'PASS', detail }); }
    catch (error) { results.push({ name, status: 'FAIL', detail: error.message }); }
  };
  try {
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    if (!logoutOnly && !rolesOnly) await step('Páginas públicas móveis', async () => {
      for (const route of ['/login', '/cadastro', '/privacidade', '/termos']) {
        await navigate(route);
        await waitFor(() => evaluate('Boolean(document.querySelector("main h1, main form, article h1"))'));
        const width = await evaluate('document.body.scrollWidth');
        assert.ok(width <= 390, `${route} excede 390 px: ${width}`);
      }
      return await screenshot('publico-mobile');
    });
    await step(`Login de ${username} pela interface`, async () => {
      await navigate('/login');
      await waitFor(() => evaluate('Boolean(document.querySelector("#login-identifier"))'));
      await fill('#login-identifier', username);
      await fill('#login-password', password);
      await click('form button[type="submit"]', 'Entrar');
      await waitFor(() => evaluate('Boolean(localStorage.getItem("accessToken")) && location.pathname === "/"'), 15000);
      return 'JWT recebido e Home exibida';
    });
    if (rolesOnly) {
      await step(`Rotas e isolamento de ${username}`, async () => {
        if (username.includes('organizer')) {
          await navigate('/painel');
          await waitFor(() => evaluate('document.body.innerText.includes("Gerencie seus projetos sociais")'));
          assert.equal(await evaluate('document.body.innerText.includes("Projeto de outro organizador")'), false);
          await navigate('/criar-evento');
          await waitFor(() => evaluate('Boolean(document.querySelector("#evento-categoria"))'));
          await navigate('/dashboard');
          await waitFor(() => evaluate('document.body.innerText.includes("Dados dos seus projetos")'));
          assert.equal(await evaluate('document.body.innerText.includes("Projeto de outro organizador")'), false);
          return await screenshot('organizador-mobile');
        }
        if (username.includes('reviewer') || username.includes('executor')) {
          await navigate('/admin/encerramentos');
          await waitFor(() => evaluate('document.body.innerText.includes("Preparação operacional")'));
          await waitFor(() => evaluate('document.body.innerText.includes("Solicitação ")'));
          return await screenshot(`${username}-mobile`);
        }
        throw new Error('Perfil inesperado para --roles-only.');
      });
    }
    if (!logoutOnly && !rolesOnly) {
    await step('Recomendações futuras e compatibilidade', async () => {
      await navigate('/projetos');
      await waitFor(() => evaluate('document.querySelector("#recomendados")?.innerText.includes("Compatibilidade alta")'), 15000);
      const content = await evaluate('document.querySelector("#recomendados").innerText');
      assert.match(content, /compatível/);
      assert.match(content, /Compatibilidade parcial/);
      return await screenshot('recomendacoes-mobile');
    });
    await step('Perfil unificado e preferências', async () => {
      await navigate('/perfil');
      await waitFor(() => evaluate('Boolean(document.querySelector("#seguranca"))'));
      for (const selector of ['#informacoes', '#seguranca', '#preferencias', '#encerramento']) {
        assert.equal(await evaluate(`Boolean(document.querySelector(${JSON.stringify(selector)}))`), true);
      }
      return await screenshot('perfil-mobile');
    });
    await step('Avaliação de evento concluído no Histórico', async () => {
      await navigate('/agenda');
      await waitFor(() => evaluate('document.body.innerText.includes("Histórico de Impacto")'));
      await click('button[role="tab"]', 'Histórico de Impacto');
      await waitFor(() => evaluate('document.body.innerText.includes("Evento concluído") && document.body.innerText.includes("Avaliar evento")'));
      await click('button', 'Avaliar evento');
      await waitFor(() => evaluate('Boolean(document.querySelector("#comentario-avaliacao"))'));
      await click('[role="dialog"] [role="group"] button', '5');
      await fill('#comentario-avaliacao', 'Avaliação sintética de homologação local.');
      await click('[role="dialog"] button[type="submit"]', 'Enviar avaliação');
      await waitFor(() => evaluate('document.body.innerText.includes("Sua avaliação: 5 de 5 estrelas")'));
      return await screenshot('historico-avaliado-mobile');
    });
    await step('Inscrição e cancelamento na interface', async () => {
      await navigate('/projetos');
      await waitFor(() => evaluate(`Boolean(document.querySelector("#evento-card-${highEvent.id}"))`));
      await click(`#evento-card-${highEvent.id} button`, 'Ver detalhes');
      await waitFor(() => evaluate('Boolean(document.querySelector("[role=dialog]"))'));
      await click('[role="dialog"] button', 'Inscrever-se');
      await waitFor(() => evaluate('document.querySelector("[role=dialog]")?.innerText.includes("Inscrição confirmada")'));
      await click('[role="dialog"] button', 'Cancelar inscrição');
      await waitFor(() => evaluate('document.querySelector("[role=dialog]")?.innerText.includes("Inscrição cancelada")'));
      return 'Status confirmado e depois cancelado';
    });
    await step('Lista de espera pela interface', async () => {
      await navigate('/projetos');
      await waitFor(() => evaluate(`Boolean(document.querySelector("#evento-card-${waitlistEvent.id}"))`));
      await click(`#evento-card-${waitlistEvent.id} button`, 'Ver detalhes');
      await click('[role="dialog"] button', 'Inscrever-se');
      await waitFor(() => evaluate('document.querySelector("[role=dialog]")?.innerText.includes("Lista de espera")'));
      return 'Inscrição pendente exibida';
    });
    await step('Solicitação de encerramento sintética', async () => {
      await navigate('/perfil');
      await waitFor(() => evaluate('document.body.innerText.includes("Solicitar encerramento")'));
      await click('#encerramento button', 'Solicitar encerramento');
      await waitFor(() => evaluate('document.querySelector("#encerramento")?.innerText.includes("Solicitada")'));
      return 'Pedido registrado no banco de teste';
    });
    }
    await step('Logout pela interface', async () => {
      await click('button[aria-label="Abrir menu"]', '');
      await click('#menu-principal button', 'Sair da conta');
      await waitFor(() => evaluate('!localStorage.getItem("accessToken") && !localStorage.getItem("refreshToken")'));
      assert.ok(['/', '/login'].includes(await evaluate('location.pathname')));
      return 'Dados de sessão removidos';
    });
  } finally {
    await browser.close();
    for (const result of results) process.stdout.write(`${result.status} ${result.name}: ${result.detail}\n`);
  }
  if (results.some((result) => result.status === 'FAIL')) process.exitCode = 1;
}

run().catch((error) => { process.stderr.write(`${error.message}\n`); process.exitCode = 1; });
