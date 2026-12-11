import { test, expect } from "@playwright/test";

// Interface nova não pode ser misturada com CSS/JS antigo guardado pelo navegador:
// os arquivos da tela sempre revalidam (ETag), e o HTML pede o CSS e o app.js com a versão no endereço.
test("arquivos da interface pedem revalidação ao navegador", async ({ request }) => {
  for (const caminho of ["/", "/styles.css", "/tokens.css", "/js/app.js", "/js/render.js", "/js/prancha.js"]) {
    const res = await request.get(caminho);
    expect(res.status(), caminho).toBe(200);
    expect(res.headers()["cache-control"], caminho).toBe("no-cache");
    expect(res.headers().etag, caminho).toBeTruthy();
  }
});

test("o HTML pede CSS e app.js com versão no endereço, e a versão existe", async ({ request }) => {
  const html = await (await request.get("/")).text();
  for (const recurso of ["/tokens.css", "/styles.css", "/js/app.js"]) {
    const [url] = html.match(new RegExp(`${recurso.replace(".", "\\.")}\\?v=[0-9a-z-]+`)) ?? [];
    expect(url, recurso).toBeTruthy();
    expect((await request.get(url)).status(), url).toBe(200);
  }
});

test("todo módulo JS importado pelo app.js também vem com a versão (import map)", async ({ request }) => {
  const { readdirSync } = await import("node:fs");
  const modulos = readdirSync(new URL("../../worker/web/js/", import.meta.url)).filter((f) => f.endsWith(".js"));
  const html = await (await request.get("/")).text();
  const [, json] = html.match(/<script type="importmap">([\s\S]*?)<\/script>/) ?? [];
  expect(json, "import map no index.html").toBeTruthy();
  const { imports } = JSON.parse(json);
  const versao = html.match(/\/js\/app\.js\?v=([0-9a-z-]+)/)[1];
  for (const modulo of modulos.filter((m) => m !== "app.js")) {
    expect(imports[`/js/${modulo}`], modulo).toBe(`/js/${modulo}?v=${versao}`);
  }
  // O import map vem antes do primeiro módulo, senão o navegador o ignora.
  expect(html.indexOf('type="importmap"')).toBeLessThan(html.indexOf('type="module"'));
});

test("na página, os módulos carregados são os versionados", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("app")).toBeVisible();
  const urls = await page.evaluate(() => performance.getEntriesByType("resource").map((r) => new URL(r.name).pathname + new URL(r.name).search)
    .filter((u) => u.startsWith("/js/")));
  expect(urls.length).toBeGreaterThanOrEqual(10);
  for (const url of urls) expect(url, url).toMatch(/\?v=/);
});
