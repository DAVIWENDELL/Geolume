import { test, expect, request as playwrightRequest } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { abrirJob, abrirPainel, escolherLayout } from "./helpers.mjs";

// Comparativo de dois anos (Modelo 3 do guia): do formulário à prévia, ao PDF, ao histórico e à nova versão.
test.describe.configure({ mode: "serial" });

const AUTH = (name) => fileURLToPath(new URL(`../.auth/${name}`, import.meta.url));
const fixture = (name) => fileURLToPath(new URL(`../../worker/tests/fixtures/${name}`, import.meta.url));
const REPO = fileURLToPath(new URL("../../", import.meta.url));
const CSRF = { "X-GeoLume-CSRF": "1" };
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", "base64");
const IMOVEL = fixture("gleba_rural_exemplo.geojson");
const ARQUIVOS = { inicial: fixture("cobertura_inicial.geojson"), final: fixture("cobertura_final.geojson") };
const CLASSES = ["Campo Alagado", "Floresta Alagável", "Formação Florestal", "Formação Savânica", "Pastagem"];

const mapa = (page, final = false) => page.getByTestId(final ? "preview-map-final" : "preview-map");
const contorno = (page, final) => mapa(page, final).locator("path.geolume-poligono");
const areas = (page, final) => mapa(page, final).locator(".leaflet-geolume-cobertura-pane path");
const pdftotext = (pdf) =>
  execFileSync("docker", ["compose", "exec", "-T", "api", "pdftotext", "-", "-"], { cwd: REPO, input: pdf }).toString("utf-8");

let a;
let b;
let taskId;

test.beforeAll(async ({ baseURL }) => {
  a = await playwrightRequest.newContext({ baseURL, storageState: AUTH("a.json") });
  b = await playwrightRequest.newContext({ baseURL, storageState: AUTH("b.json") });
});
test.afterAll(async () => Promise.all([a?.dispose(), b?.dispose()]));

async function abrir(page) {
  await page.route(/^https:\/\/tile\.openstreetmap\.org\//, (r) => r.fulfill({ status: 200, contentType: "image/png", body: PNG }));
  await page.goto("/");
  await expect(page.getByTestId("app")).toBeVisible();
}

async function preencher(page, { inicial = "1985", final = "2024" } = {}) {
  await abrirPainel(page, "projeto");
  await page.getByTestId("periodo-arquivo-inicial").setInputFiles(ARQUIVOS.inicial);
  await page.getByTestId("periodo-arquivo-final").setInputFiles(ARQUIVOS.final);
  await page.getByTestId("periodo-ano-inicial").fill(inicial);
  await page.getByTestId("periodo-ano-final").fill(final);
}

/** Os dois mapas desenhados, com o imóvel do mesmo tamanho e no mesmo lugar de cada quadro. */
async function conferirMapas(page) {
  await expect(contorno(page)).toHaveCount(1);
  await expect(contorno(page, true)).toHaveCount(1);
  await expect(areas(page)).not.toHaveCount(0);
  await expect(areas(page, true)).not.toHaveCount(0);
  const vista = (final) => page.evaluate((id) => {
    const quadro = document.querySelector(`[data-testid="${id}"]`);
    const [q, p] = [quadro, quadro.querySelector("path.geolume-poligono")].map((e) => e.getBoundingClientRect());
    return [p.x - q.x, p.y - q.y, p.width, p.height, q.width, q.height].map(Math.round);
  }, final ? "preview-map-final" : "preview-map");
  await expect.poll(async () => {
    const [x, y] = [await vista(false), await vista(true)];
    return Math.max(...x.map((v, i) => Math.abs(v - y[i])));
  }).toBeLessThanOrEqual(1);
}

test("escolher o modelo pede os dois anos; a prévia mostra os dois mapas com a mesma vista e as classes", async ({ page }) => {
  await abrir(page);
  await page.getByTestId("upload-input").setInputFiles(IMOVEL);
  await expect(page.getByTestId("periodos")).toBeHidden();
  await expect(mapa(page, true)).toBeHidden();

  await escolherLayout(page, "comparativo");
  await abrirPainel(page, "projeto");
  await expect(page.getByTestId("periodos")).toBeVisible();
  await expect(page.getByTestId("upload-submit")).toBeDisabled();
  await expect(page.getByTestId("envio-motivo")).toHaveText("No painel Projeto, escolha o GeoJSON do ano inicial.");

  await preencher(page, { inicial: "2024", final: "1985" });
  await expect(page.getByTestId("envio-motivo")).toHaveText("O ano inicial deve ser anterior ao ano final.");
  await expect(page.getByTestId("periodo-ano-final")).toHaveAttribute("aria-invalid", "true");
  await preencher(page);
  await expect(page.getByTestId("periodo-status-inicial")).toHaveText("cobertura_inicial.geojson: 144 áreas, 4 classes.");
  await expect(page.getByTestId("periodo-status-final")).toHaveText("cobertura_final.geojson: 144 áreas, 5 classes.");
  await expect(page.getByTestId("upload-submit")).toBeEnabled();
  await conferirMapas(page);
  await expect(page.locator('[data-quadro="ano-inicial"]')).toHaveText("Ano inicial: 1985");
  await expect(page.locator('[data-quadro="ano-final"]')).toHaveText("Ano final: 2024");
  expect((await page.getByTestId("classes-legenda").locator("li").allTextContents()).sort()).toEqual(CLASSES);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);

  // O ano aparece inteiro entre o título e o mapa, também no celular, e os botões do Leaflet não cobrem os mapas pequenos.
  for (const ano of await page.locator('[data-quadro^="ano-"]').all()) {
    const [corta, sobra] = await ano.evaluate((el) => {
      const titulo = el.querySelector(".quadro-titulo").getBoundingClientRect();
      const mapaTopo = document.querySelector('[data-testid="preview-map"]').getBoundingClientRect().top;
      const caixa = el.getBoundingClientRect();
      const folha = document.querySelector('[data-testid="prancha-head"]').getBoundingClientRect().bottom;
      const passa = Math.max(caixa.top - titulo.top, titulo.bottom - caixa.bottom);
      return [getComputedStyle(el).overflow !== "visible" && passa > 0.5, Math.max(folha - titulo.top, titulo.bottom - mapaTopo)];
    });
    expect(corta).toBe(false);
    expect(sobra).toBeLessThanOrEqual(1);
  }
  for (const final of [false, true]) await expect(mapa(page, final).locator(".leaflet-control-zoom")).toBeHidden();

  // Aproximar um leva o outro junto.
  await page.locator('[data-zoom="1"]').click();
  await conferirMapas(page);

  // Arrastar qualquer um dos dois também leva o outro. Enquadrado antes: aproximado, o Leaflet recorta o contorno.
  await page.getByRole("button", { name: "Enquadrar polígono" }).click();
  await page.waitForTimeout(600); // animação do enquadramento
  for (const final of [true, false]) {
    await mapa(page, final).scrollIntoViewIfNeeded();
    const quadro = await mapa(page, final).boundingBox();
    const x = quadro.x + quadro.width / 2;
    const y = quadro.y + quadro.height / 2;
    const antes = (await contorno(page, !final).boundingBox()).x;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x - 15, y - 10, { steps: 5 });
    await page.waitForTimeout(200); // parado antes de soltar: sem inércia
    await page.mouse.up();
    await expect.poll(async () => Math.abs((await contorno(page, !final).boundingBox()).x - antes)).toBeGreaterThan(5);
    await conferirMapas(page);
  }

  // O imóvel sai só com o contorno: os controles de preenchimento não valem neste modelo, e a tela diz isso.
  await expect(page.getByTestId("prancha-input-preenchimento")).toBeDisabled();
  await expect(page.getByTestId("prancha-input-alfa")).toBeDisabled();
  await expect(page.getByTestId("sem-preenchimento")).toHaveText("No Comparativo, o imóvel sai só com o contorno.");
  await expect(page.getByTestId("prancha-input-contorno")).toBeEnabled();

  // Voltar a outro modelo tira o segundo mapa, as classes e os campos.
  await escolherLayout(page, "quadros");
  await expect(mapa(page, true)).toBeHidden();
  await expect(areas(page)).toHaveCount(0);
  await expect(mapa(page).locator(".leaflet-control-zoom")).toBeVisible();
  await expect(page.getByTestId("classes-legenda")).toBeHidden();
  await expect(page.getByTestId("periodos")).toBeHidden();
  await expect(page.getByTestId("prancha-input-preenchimento")).toBeEnabled();
  await expect(page.getByTestId("prancha-input-alfa")).toBeEnabled();
  await expect(page.getByTestId("sem-preenchimento")).toBeHidden();
  await expect(page.getByTestId("upload-submit")).toBeEnabled();
});

test("processar gera o mapa.pdf comparativo e o histórico mostra os dois anos", async ({ page }) => {
  test.slow();
  await abrir(page);
  await page.getByTestId("upload-input").setInputFiles(IMOVEL);
  await escolherLayout(page, "comparativo");
  await preencher(page);
  const resposta = page.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === "/jobs/async");
  await page.getByTestId("upload-submit").click();
  const res = await resposta;
  expect(res.status()).toBe(202);
  taskId = (await res.json()).task_id;
  await expect(page.getByTestId("detail-status")).toHaveText("Concluído", { timeout: 90_000 });

  const job = await (await a.get(`/jobs/${taskId}`)).json();
  expect([job.prancha.legenda, job.prancha.ano_inicial, job.prancha.ano_final]).toEqual(["comparativo", 1985, 2024]);
  const texto = pdftotext(await (await a.get(`/jobs/${taskId}/files/mapa`)).body()).normalize("NFKC").replace(/\s+/g, " "); // NFKC: ligadura "ﬁ" do PDF
  for (const esperado of ["Ano inicial: 1985", "Ano final: 2024", "Legenda dos dois anos", "Períodos: 1985 e 2024", ...CLASSES]) {
    expect(texto).toContain(esperado);
  }
  const escalas = texto.match(/Escala 1:[\d.]+/g);
  expect(escalas).toHaveLength(2);
  expect(escalas[0]).toBe(escalas[1]);

  // Página nova: a prévia vem só do servidor.
  await abrir(page);
  await abrirJob(page, taskId);
  await conferirMapas(page);
  await expect(page.locator('[data-quadro="ano-final"]')).toHaveText("Ano final: 2024");
  expect((await page.getByTestId("classes-legenda").locator("li").allTextContents()).sort()).toEqual(CLASSES);
});

test("os períodos do job só saem para quem pode ver o job, com os mesmos bytes", async () => {
  for (const qual of ["inicial", "final"]) {
    const res = await a.get(`/jobs/${taskId}/periodos/${qual}`);
    expect(res.status()).toBe(200);
    expect((await res.body()).equals(readFileSync(ARQUIVOS[qual]))).toBe(true);
    expect((await b.get(`/jobs/${taskId}/periodos/${qual}`)).status()).toBe(404);
  }
  expect((await a.get(`/jobs/${taskId}/periodos/outro`)).status()).toBe(404);
});

test("nova versão traz os anos e as duas coberturas e gera outro job", async ({ page }) => {
  test.slow();
  await abrir(page);
  await abrirJob(page, taskId);
  await expect(page.getByTestId("detail-status")).toHaveText("Concluído");
  await page.getByTestId("nova-versao").click();
  await abrirPainel(page, "projeto");
  await expect(page.getByTestId("periodo-ano-inicial")).toHaveValue("1985");
  await expect(page.getByTestId("periodo-status-inicial")).toHaveText("ano-1985.geojson: 144 áreas, 4 classes.");
  await expect(page.getByTestId("periodo-status-final")).toHaveText("ano-2024.geojson: 144 áreas, 5 classes.");
  await conferirMapas(page);
  await page.getByTestId("periodo-ano-inicial").fill("1990");
  const resposta = page.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === "/jobs/async");
  await page.getByTestId("upload-submit").click();
  const novo = (await (await resposta).json()).task_id;
  expect(novo).not.toBe(taskId);
  await expect(page.getByTestId("detail-status")).toHaveText("Concluído", { timeout: 90_000 });
  expect((await (await a.get(`/jobs/${novo}`)).json()).prancha.ano_inicial).toBe(1990);
  expect((await (await a.get(`/jobs/${taskId}`)).json()).prancha.ano_inicial).toBe(1985);
  expect((await (await a.get(`/jobs/${novo}/periodos/final`)).body()).equals(readFileSync(ARQUIVOS.final))).toBe(true);
});

test("arquivo sem classe: aviso na tela e, se enviado, falha que diz o ano e a feição", async ({ page }) => {
  test.slow();
  await abrir(page);
  await page.getByTestId("upload-input").setInputFiles(IMOVEL);
  await escolherLayout(page, "comparativo");
  await preencher(page);
  const dados = JSON.parse(readFileSync(ARQUIVOS.final, "utf-8"));
  delete dados.features[2].properties.classe;
  await page.getByTestId("periodo-arquivo-final").setInputFiles({
    name: "sem-classe.geojson", mimeType: "application/geo+json", buffer: Buffer.from(JSON.stringify(dados)) });
  await expect(page.getByTestId("periodo-status-final")).toHaveText('sem-classe.geojson: Feição 3: informe a classe na propriedade "classe".');
  await page.getByTestId("upload-submit").click();
  await expect(page.getByTestId("detail-status")).toHaveText("Falhou", { timeout: 90_000 });
  await expect(page.getByTestId("detail")).toContainText('Ano final, feição 3: informe a classe na propriedade "classe".');
});

test("a API recusa o Comparativo sem um dos arquivos", async () => {
  const res = await a.post("/jobs/async", { headers: CSRF, multipart: {
    file: { name: "l.geojson", mimeType: "application/geo+json", buffer: readFileSync(IMOVEL) },
    legenda: "comparativo", ano_inicial: "1985", ano_final: "2024",
  } });
  expect(res.status()).toBe(422);
  expect((await res.json()).detail).toBe("periodo_ausente: Envie o GeoJSON do ano inicial e o do ano final.");
});
