import { test, expect } from "@playwright/test";

// Usuário A (storageState padrão). Cada teste começa sem foto e com as preferências padrão.
test.describe.configure({ mode: "serial" });

const CSRF = { "X-GeoLume-CSRF": "1" };
// PNG real de 1×1; o servidor devolve a versão normalizada (256×256).
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", "base64");

test.beforeEach(async ({ page, request }) => {
  expect((await request.delete("/auth/me/avatar", { headers: CSRF })).status()).toBe(204);
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await expect(page.getByTestId("app")).toBeVisible();
});

test.afterAll(async ({ request }) => {
  await request.delete("/auth/me/avatar", { headers: CSRF });
});

test("clicar no perfil abre o menu; Esc fecha e devolve o foco ao botão", async ({ page }) => {
  const botao = page.getByTestId("perfil-botao");
  const menu = page.getByTestId("perfil-menu");
  await expect(menu).toBeHidden();
  await botao.click();
  await expect(menu).toBeVisible();
  await expect(botao).toHaveAttribute("aria-expanded", "true");
  await expect(menu.getByRole("heading", { name: /@geolume\.test/ })).toBeVisible();
  await expect(menu).toContainText("Membro");
  await expect(page.getByTestId("perfil-foto-trocar")).toBeFocused();

  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await expect(botao).toHaveAttribute("aria-expanded", "false");
  await expect(botao).toBeFocused();
});

test("clicar fora fecha o menu", async ({ page }) => {
  await page.getByTestId("perfil-botao").click();
  await expect(page.getByTestId("perfil-menu")).toBeVisible();
  await page.locator(".topbar-logo").click(); // fora do menu também no celular, onde ele cobre a largura da tela
  await expect(page.getByTestId("perfil-menu")).toBeHidden();
});

test("tamanho do texto, alto contraste e foco visível valem na hora e continuam após recarregar", async ({ page }) => {
  const html = page.locator("html");
  const fonteDoCorpo = () => page.evaluate(() => getComputedStyle(document.body).fontSize);
  expect(await fonteDoCorpo()).toBe("15px");

  await page.getByTestId("perfil-botao").click();
  await page.getByTestId("perfil-texto-130").click(); // A muito grande
  await expect(page.getByTestId("perfil-texto-130")).toBeChecked();
  await expect(html).toHaveAttribute("data-texto", "130");
  expect(await fonteDoCorpo()).toBe("19.5px");

  await page.getByRole("switch", { name: /Alto contraste/ }).click();
  await expect(html).toHaveAttribute("data-contraste", "alto");
  await page.getByRole("switch", { name: /Foco bem visível/ }).click();
  await expect(html).toHaveAttribute("data-foco", "visivel");

  await page.reload();
  await expect(page.getByTestId("app")).toBeVisible();
  await expect(html).toHaveAttribute("data-texto", "130");
  await expect(html).toHaveAttribute("data-contraste", "alto");
  await expect(html).toHaveAttribute("data-foco", "visivel");
  await page.getByTestId("perfil-botao").click();
  await expect(page.getByTestId("perfil-texto-130")).toBeChecked();
  await expect(page.getByTestId("perfil-contraste")).toBeChecked();
  await expect(page.getByTestId("perfil-foco")).toBeChecked();

  await page.getByTestId("perfil-texto-100").click(); // volta ao normal
  await page.getByRole("switch", { name: /Alto contraste/ }).click();
  await page.getByRole("switch", { name: /Foco bem visível/ }).click();
  await expect(html).not.toHaveAttribute("data-texto", /.*/);
  await expect(html).not.toHaveAttribute("data-contraste", /.*/);
  await expect(html).not.toHaveAttribute("data-foco", /.*/);
  expect(await fonteDoCorpo()).toBe("15px");
});

test("trocar a foto mostra a imagem no botão e no menu, continua após recarregar e pode ser removida", async ({ page }) => {
  const fotos = page.locator("[data-perfil-foto]");
  await expect(fotos.first()).toBeHidden();
  await page.getByTestId("perfil-botao").click();
  await expect(page.getByTestId("perfil-foto-remover")).toBeHidden();

  await page.getByTestId("perfil-input-foto").setInputFiles({ name: "eu.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByTestId("perfil-mensagem")).toHaveText("Foto atualizada.");
  for (const foto of await fotos.all()) {
    await expect(foto).toHaveAttribute("src", /^\/auth\/me\/avatar\?v=\d+$/);
    await expect.poll(() => foto.evaluate((img) => img.naturalWidth)).toBe(256);
  }
  await expect(page.getByTestId("perfil-foto-remover")).toBeVisible();

  await page.reload();
  await expect(page.getByTestId("app")).toBeVisible();
  await expect.poll(() => fotos.first().evaluate((img) => img.naturalWidth)).toBe(256);

  await page.getByTestId("perfil-botao").click();
  await page.getByTestId("perfil-foto-remover").click();
  await expect(page.getByTestId("perfil-mensagem")).toHaveText("Foto removida.");
  await expect(fotos.first()).toBeHidden();
  await expect(page.getByTestId("perfil-foto-remover")).toBeHidden();
  await expect(page.getByTestId("perfil-foto-trocar")).toBeFocused();
});

test("arquivo que não é PNG/JPEG é recusado no navegador, sem envio", async ({ page }) => {
  let enviou = false;
  page.on("request", (req) => { if (req.method() === "POST" && req.url().endsWith("/auth/me/avatar")) enviou = true; });
  await page.getByTestId("perfil-botao").click();
  await page.getByTestId("perfil-input-foto").setInputFiles({ name: "eu.gif", mimeType: "image/gif", buffer: Buffer.from("GIF89a") });
  await expect(page.getByTestId("perfil-mensagem")).toHaveText("A foto deve ser PNG ou JPEG.");
  expect(enviou).toBe(false);
});

test("imagem falsa com extensão .png é recusada pelo servidor", async ({ page }) => {
  await page.getByTestId("perfil-botao").click();
  await page.getByTestId("perfil-input-foto").setInputFiles({ name: "falsa.png", mimeType: "image/png", buffer: Buffer.from("<svg onload=alert(1)>") });
  await expect(page.getByTestId("perfil-mensagem")).toHaveText(
    "Não foi possível trocar a foto: Foto deve ser uma imagem PNG ou JPEG válida.");
  await expect(page.locator("[data-perfil-foto]").first()).toBeHidden();
});
