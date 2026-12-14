import { test, expect, request as playwrightRequest } from "@playwright/test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { abrirJob, abrirPainel, linhaDoJob } from "./helpers.mjs";

// Pular para o conteúdo, erros ligados aos campos, atalhos de teclado, ícones dos documentos e do
// estado dos jobs, e o botão de tema da barra superior. Usuário A (storageState padrão).
test.describe.configure({ mode: "serial" });

const AUTH = (name) => fileURLToPath(new URL(`../.auth/${name}`, import.meta.url));
const fixture = (name) => fileURLToPath(new URL(`../../worker/tests/fixtures/${name}`, import.meta.url));
const CSRF = { "X-GeoLume-CSRF": "1" };
const ARQUIVO = "gleba_rural_exemplo.geojson";
const html = (page) => page.locator("html");

async function abrir(page) {
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await expect(page.getByTestId("app")).toBeVisible();
}

/** Tira o foco de qualquer controle: o próximo atalho sai da página, não de um campo. */
const soltarFoco = (page) => page.evaluate(() => document.activeElement?.blur());

test("pular para o conteúdo: é o primeiro Tab e leva o foco à área da folha", async ({ page }) => {
  await abrir(page);
  const pular = page.getByRole("link", { name: "Pular para o conteúdo" });
  await expect(pular).not.toBeInViewport(); // escondido até receber o foco
  await soltarFoco(page);
  await page.keyboard.press("Tab");
  await expect(pular).toBeFocused();
  await expect(pular).toBeInViewport();
  await page.keyboard.press("Enter");
  await expect(page.locator("#conteudo")).toBeFocused();
});

test("erro na prancha e no arquivo fica ligado ao campo (aria-invalid e aria-describedby)", async ({ page }) => {
  await abrir(page);
  await abrirPainel(page, "textos");
  const projeto = page.getByTestId("prancha-input-projeto");
  // maxlength impede digitar além de 100; um valor colado por script ainda precisa ser recusado.
  await projeto.evaluate((el) => {
    el.value = "x".repeat(101);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await expect(page.getByTestId("prancha-message")).toContainText("no máximo 100");
  await expect(projeto).toHaveAttribute("aria-invalid", "true");
  await expect(projeto).toHaveAttribute("aria-describedby", /\bprancha-message\b/);
  await expect(page.getByTestId("prancha-input-responsavel")).not.toHaveAttribute("aria-invalid", /.*/);
  await projeto.fill("Loteamento Aurora");
  await expect(projeto).not.toHaveAttribute("aria-invalid", /.*/);
  await expect(projeto).not.toHaveAttribute("aria-describedby", /prancha-message/);

  await abrirPainel(page, "projeto");
  const input = page.getByTestId("upload-input");
  await input.setInputFiles({ name: "notas.txt", mimeType: "text/plain", buffer: Buffer.from("{}") });
  await expect(input).toHaveAttribute("aria-invalid", "true");
  await expect(input).toHaveAttribute("aria-describedby", /\barquivo-status\b/);
  await input.setInputFiles(fixture(ARQUIVO));
  await expect(input).not.toHaveAttribute("aria-invalid", /.*/);
});

test("atalhos: letras abrem painéis fora dos campos; dentro deles são digitação; ? mostra a lista", async ({ page }) => {
  await abrir(page);
  await soltarFoco(page);
  await page.keyboard.press("h");
  await expect(page.locator('[data-nav="historico"]')).toHaveAttribute("aria-current", "true");
  await page.keyboard.press("m");
  await expect(page.locator('[data-nav="modelos"]')).toHaveAttribute("aria-current", "true");
  await page.keyboard.press("p");
  await expect(page.locator('[data-nav="projeto"]')).toHaveAttribute("aria-current", "true");

  await page.keyboard.press("Shift+?");
  await expect(page.locator('[data-nav="ajuda"]')).toHaveAttribute("aria-current", "true");
  const lista = page.getByTestId("atalhos-lista");
  await expect(lista).toBeVisible();
  await expect(lista).toContainText("Ctrl");
  await expect(lista).toContainText("Processar");
  await expect(lista.locator("kbd")).toHaveCount(8); // Ctrl + Enter e as seis teclas

  // Digitando no campo de projeto, "h" é só uma letra.
  await abrirPainel(page, "textos");
  await page.getByTestId("prancha-input-projeto").fill("");
  await page.getByTestId("prancha-input-projeto").pressSequentially("hm");
  await expect(page.getByTestId("prancha-input-projeto")).toHaveValue("hm");
  await expect(page.locator('[data-nav="historico"]')).not.toHaveAttribute("aria-current", /.*/);

  // aria-keyshortcuts anuncia os atalhos para leitores de tela.
  await expect(page.locator('[data-nav="historico"]')).toHaveAttribute("aria-keyshortcuts", "H");
  await expect(page.getByTestId("upload-submit")).toHaveAttribute("aria-keyshortcuts", "Control+Enter");
});

test("atalhos podem ser desligados na acessibilidade (WCAG 2.1.4) e a escolha continua após recarregar", async ({ page }) => {
  await abrir(page);
  await page.getByTestId("perfil").click();
  const chave = page.getByRole("switch", { name: /Atalhos de teclado/ });
  await expect(chave).toBeChecked(); // ligados por padrão
  await chave.click();
  await expect(chave).not.toBeChecked();
  await page.keyboard.press("Escape");

  await page.reload();
  await expect(page.getByTestId("app")).toBeVisible();
  await soltarFoco(page);
  await page.keyboard.press("h");
  await expect(page.locator('[data-nav="projeto"]')).toHaveAttribute("aria-current", "true");
  await expect(page.locator('[data-nav="historico"]')).not.toHaveAttribute("aria-keyshortcuts", /.*/);
  await page.getByTestId("perfil").click();
  await expect(page.getByRole("switch", { name: /Atalhos de teclado/ })).not.toBeChecked();
});

test("Ctrl+Enter processa quando o arquivo está pronto, até de dentro de um campo; sem arquivo, nada sai", async ({ page }) => {
  await abrir(page);
  let envios = 0;
  page.on("request", (req) => req.method() === "POST" && req.url().endsWith("/jobs/async") && envios++);
  await soltarFoco(page);
  await page.keyboard.press("Control+Enter");
  await page.waitForTimeout(300);
  expect(envios).toBe(0); // Processar desabilitado: o atalho não força o envio

  await page.getByTestId("upload-input").setInputFiles(fixture(ARQUIVO));
  await expect(page.getByTestId("upload-submit")).toBeEnabled();
  await abrirPainel(page, "textos");
  await page.getByTestId("prancha-input-projeto").fill("Atalho");
  const envio = page.waitForRequest((req) => req.method() === "POST" && req.url().endsWith("/jobs/async"));
  await page.getByTestId("prancha-input-projeto").press("Control+Enter");
  await envio;
  expect(envios).toBe(1);
});

test.describe("job concluído", () => {
  let a;
  let taskId;
  test.beforeAll(async ({ baseURL }) => {
    a = await playwrightRequest.newContext({ baseURL, storageState: AUTH("a.json") });
    const res = await a.post("/jobs/async", {
      headers: CSRF,
      multipart: { file: { name: ARQUIVO, mimeType: "application/geo+json", buffer: readFileSync(fixture(ARQUIVO)) } },
    });
    expect(res.status()).toBe(202);
    taskId = (await res.json()).task_id;
    await expect.poll(async () => (await (await a.get(`/jobs/${taskId}`)).json()).status, { timeout: 90_000 }).toBe("completed");
  });
  test.afterAll(async () => a?.dispose());

  test("documentos do Resultado e estado no Histórico têm ícone, além do texto", async ({ page }) => {
    await abrir(page);
    await abrirPainel(page, "historico");
    const estado = linhaDoJob(page, taskId).locator(".status");
    await expect(estado).toHaveText("Concluído");
    await expect(estado.locator("svg use")).toHaveAttribute("href", /#circle-check$/);
    await expect(estado.locator("svg")).toHaveAttribute("aria-hidden", "true");

    await abrirJob(page, taskId);
    const icones = page.getByTestId("detail").locator(".doc svg use");
    await expect(icones).toHaveCount(3);
    expect(await icones.evaluateAll((uses) => uses.map((u) => u.getAttribute("href").split("#")[1])))
      .toEqual(["file-down", "file-text", "braces"]);
  });
});

test("botão de tema na barra superior alterna claro e escuro e acompanha o menu do perfil", async ({ page }) => {
  await abrir(page);
  const botao = page.getByTestId("tema-alternar");
  await expect(botao).toHaveAccessibleName("Tema escuro");
  await expect(botao).toHaveAttribute("aria-pressed", "false");

  await botao.click();
  await expect(html(page)).toHaveAttribute("data-tema", "escuro");
  await expect(botao).toHaveAttribute("aria-pressed", "true");
  await page.getByTestId("perfil").click();
  await expect(page.getByTestId("perfil-tema-escuro")).toBeChecked();
  await page.keyboard.press("Escape");

  await page.reload();
  await expect(page.getByTestId("app")).toBeVisible();
  await expect(page.getByTestId("tema-alternar")).toHaveAttribute("aria-pressed", "true");
  await page.getByTestId("tema-alternar").click();
  await expect(html(page)).not.toHaveAttribute("data-tema", /.*/);

  // Automático com o sistema escuro: o botão mostra escuro, e clicar fixa o claro.
  await page.emulateMedia({ colorScheme: "dark" });
  await page.getByTestId("perfil").click();
  await page.getByTestId("perfil-tema-auto").click();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("tema-alternar")).toHaveAttribute("aria-pressed", "true");
  await page.getByTestId("tema-alternar").click();
  await expect(html(page)).not.toHaveAttribute("data-tema", /.*/);
  await expect(page.getByTestId("tema-alternar")).toHaveAttribute("aria-pressed", "false");
});

test.describe("login", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("senha errada marca e-mail e senha como inválidos, ligados à mensagem; nova tentativa limpa", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("login")).toBeVisible();
    const email = page.getByTestId("login-email");
    const senha = page.getByTestId("login-password");
    await email.fill("ninguem@geolume.test");
    await senha.fill("senha-errada");
    await page.getByTestId("login-submit").click();
    await expect(page.getByTestId("login-message")).not.toBeEmpty();
    for (const campo of [email, senha]) {
      await expect(campo).toHaveAttribute("aria-invalid", "true");
      await expect(campo).toHaveAttribute("aria-describedby", /\blogin-message\b/);
    }
    await senha.fill("outra");
    await page.getByTestId("login-submit").click();
    // Durante a nova tentativa o estado é limpo; a resposta 401 marca de novo.
    await expect(email).toHaveAttribute("aria-invalid", "true");
  });
});
