import { test, expect, request as playwrightRequest } from "@playwright/test";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { abrirJob, abrirPainel, escolherLayout } from "./helpers.mjs";

// Nova versão pelo Histórico: rascunho com o GeoJSON e a prancha do job, novo job no envio.
test.describe.configure({ mode: "serial" });

const AUTH = (name) => fileURLToPath(new URL(`../.auth/${name}`, import.meta.url));
const fixture = (name) => fileURLToPath(new URL(`../../worker/tests/fixtures/${name}`, import.meta.url));
const REPO = fileURLToPath(new URL("../../", import.meta.url));
const CSRF = { "X-GeoLume-CSRF": "1" };
const TILE = /^https:\/\/tile\.openstreetmap\.org\//;
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);
const ARQUIVO = "gleba_rural_exemplo.geojson";
const PRANCHA = {
  projeto: "Loteamento Fictício Aurora",
  responsavel: "Eng. Fictícia Clara",
  cor_contorno: "#123456",
  cor_preenchimento: "#2E8B57",
  legenda: "largo",
  estilo: "tecnico",
  alfa_preenchimento: "0.6",
};

const campo = (page, nome) => page.getByTestId(`prancha-input-${nome}`);
const polygon = (page) => page.getByTestId("preview-map").locator("path.geolume-poligono");
const sha = (buffer) => createHash("sha256").update(buffer).digest("hex");

let a;

async function enviar({ logo = true } = {}) {
  const res = await a.post("/jobs/async", {
    headers: CSRF,
    multipart: {
      file: { name: ARQUIVO, mimeType: "application/geo+json", buffer: readFileSync(fixture(ARQUIVO)) },
      ...PRANCHA,
      ...(logo ? { logo: { name: "marca.png", mimeType: "image/png", buffer: PNG } } : {}),
    },
  });
  expect(res.status()).toBe(202);
  return res.json();
}

async function concluido(taskId) {
  await expect.poll(async () => (await (await a.get(`/jobs/${taskId}`)).json()).status, { timeout: 90_000 }).toBe("completed");
  return (await a.get(`/jobs/${taskId}`)).json();
}

/** Os três downloads do job, por hash: provam que a nova versão não mexeu neles. */
async function downloads(taskId) {
  const hashes = {};
  for (const tipo of ["mapa", "memorial", "resultado"]) {
    const res = await a.get(`/jobs/${taskId}/files/${tipo}`);
    expect(res.status(), tipo).toBe(200);
    hashes[tipo] = sha(await res.body());
  }
  return hashes;
}

async function abrir(page) {
  await page.route(TILE, (route) => route.fulfill({ status: 200, contentType: "image/png", body: PNG }));
  await page.goto("/");
  await expect(page.getByTestId("app")).toBeVisible();
}

test.beforeAll(async ({ baseURL }) => {
  a = await playwrightRequest.newContext({ baseURL, storageState: AUTH("a.json") });
});
test.afterAll(async () => a?.dispose());

test("criar nova versão: rascunho com GeoJSON e prancha do job; processar cria outro job e preserva o anterior", async ({ page }) => {
  test.slow();
  const { task_id: origem } = await enviar();
  await concluido(origem);
  const antes = await downloads(origem);

  await abrir(page);
  await abrirJob(page, origem);
  await expect(page.getByTestId("detail-status")).toHaveText("Concluído");
  const botao = page.getByTestId("nova-versao");
  await expect(botao).toBeVisible();
  await botao.click();

  // Rascunho: identificado, com o arquivo do job e as opções salvas nos controles.
  const rascunho = page.getByTestId("rascunho");
  await expect(rascunho).toBeVisible();
  await expect(rascunho).toContainText(`Nova versão de ${ARQUIVO}`);
  await expect(page.getByTestId("rascunho-modelo")).toHaveText("Mapa largo");
  await expect(page.getByTestId("upload-file")).toContainText(ARQUIVO);
  await expect(polygon(page)).toHaveCount(1);
  await expect(polygon(page)).toHaveAttribute("stroke", "#123456");
  await expect(polygon(page)).toHaveAttribute("fill-opacity", "0.6");
  await expect(page.getByTestId("prancha-title")).toHaveText(`${PRANCHA.projeto} — MAPA DE LOCALIZAÇÃO`.toLocaleUpperCase("pt-BR"));
  await expect(page.getByTestId("prancha-logo")).toBeVisible();
  await abrirPainel(page, "textos");
  await expect(campo(page, "projeto")).toHaveValue(PRANCHA.projeto);
  await expect(campo(page, "responsavel")).toHaveValue(PRANCHA.responsavel);
  await expect(campo(page, "preenchimento")).toHaveValue("#2e8b57");
  await expect(campo(page, "alfa")).toHaveValue("60");
  await expect(page.getByTestId("prancha-logo-remove")).toBeVisible();
  await abrirPainel(page, "modelos");
  await expect(page.getByTestId("prancha-layout-largo")).toBeChecked();
  await expect(page.locator("[data-aviso-job]:visible")).toHaveCount(0); // não é mais o job pronto
  await expect(page.getByTestId("upload-submit")).toBeEnabled();

  // Trocar de modelo aparece no rascunho e na folha.
  await escolherLayout(page, "retrato");
  await expect(page.getByTestId("rascunho-modelo")).toHaveText("Mapa alto");
  await expect(page.getByTestId("formato")).toHaveText("A4 retrato");

  const envio = page.waitForRequest((req) => new URL(req.url()).pathname === "/jobs/async" && req.method() === "POST");
  const resposta = page.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === "/jobs/async");
  await page.getByTestId("upload-submit").click();
  const corpo = (await envio).postDataBuffer();
  expect(corpo.includes(readFileSync(fixture(ARQUIVO))), "mesmo GeoJSON, byte a byte").toBe(true);
  expect(corpo.toString("utf-8")).toMatch(/name="legenda"\r\n\r\nretrato\r\n/);
  expect(corpo.toString("latin1")).toMatch(/name="logo"; filename="[^"]+\.png"/);
  const res = await resposta;
  expect(res.status()).toBe(202);
  const nova = (await res.json()).task_id;
  expect(nova).not.toBe(origem);

  await expect(rascunho).toBeHidden();
  await expect(page.getByTestId("detail-task-id")).toHaveText(nova);
  const job = await concluido(nova);
  expect(job.prancha).toMatchObject({ ...PRANCHA, alfa_preenchimento: 0.6, legenda: "retrato", logo: `/jobs/${nova}/logo` });
  expect(job.input_filename).toBe(ARQUIVO);
  const mapa = await (await a.get(`/jobs/${nova}/files/mapa`)).body();
  expect(sha(mapa)).not.toBe(antes.mapa);

  // O anterior continua igual: prancha, estado e os três downloads.
  const anterior = await (await a.get(`/jobs/${origem}`)).json();
  expect(anterior.prancha.legenda).toBe("largo");
  expect(await downloads(origem)).toEqual(antes);
  await abrirPainel(page, "historico");
  for (const id of [origem, nova]) {
    await expect(page.locator(`[data-testid="jobs-row"][data-task-id="${id}"]`)).toHaveCount(1);
  }
});

test("original indisponível: o rascunho mantém a prancha e pede o GeoJSON de novo", async ({ page }) => {
  test.slow();
  const { task_id: origem, job_id: jobId } = await enviar({ logo: false });
  await concluido(origem);
  const antes = await downloads(origem);
  // Só o GeoJSON de entrada deste job de teste some; os resultados dele ficam.
  execFileSync("docker", ["compose", "exec", "-T", "api", "rm", "--", `/saida/inputs/${jobId}-${ARQUIVO}`], { cwd: REPO });
  expect((await a.get(`/jobs/${origem}/input`)).status()).toBe(404);

  await abrir(page);
  await abrirJob(page, origem);
  await page.getByTestId("nova-versao").click();
  await expect(page.getByTestId("rascunho")).toBeVisible();
  await expect(page.getByTestId("rascunho-aviso")).toHaveText(
    "O GeoJSON original deste processamento não está mais disponível. As opções da prancha foram mantidas: escolha o arquivo de novo para processar.",
  );
  await expect(page.getByTestId("rascunho-modelo")).toHaveText("Mapa largo");
  await expect(page.getByTestId("formato")).toHaveText("A4 paisagem");
  await expect(page.getByTestId("upload-file")).toHaveText("Nenhum arquivo selecionado");
  await expect(page.getByTestId("upload-submit")).toBeDisabled();
  await abrirPainel(page, "textos");
  await expect(campo(page, "projeto")).toHaveValue(PRANCHA.projeto);

  await page.getByTestId("upload-input").setInputFiles(fixture(ARQUIVO));
  await expect(page.getByTestId("rascunho-aviso")).toBeHidden();
  await expect(page.getByTestId("upload-submit")).toBeEnabled();
  const resposta = page.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === "/jobs/async");
  await page.getByTestId("upload-submit").click();
  const nova = (await (await resposta).json()).task_id;
  expect(nova).not.toBe(origem);
  expect((await concluido(nova)).prancha).toMatchObject({ projeto: PRANCHA.projeto, legenda: "largo", estilo: "tecnico" });
  expect(await downloads(origem)).toEqual(antes);
});

test("descartar o rascunho volta ao job aberto; job com falha não oferece nova versão", async ({ page }) => {
  const res = await a.post("/jobs/async", {
    headers: CSRF,
    multipart: { file: { name: "autointersecao.geojson", mimeType: "application/geo+json", buffer: readFileSync(fixture("autointersecao.geojson")) } },
  });
  const falha = (await res.json()).task_id;
  const { task_id: origem } = await enviar({ logo: false });
  await concluido(origem);
  await expect.poll(async () => (await (await a.get(`/jobs/${falha}`)).json()).status, { timeout: 90_000 }).toBe("failed");

  await abrir(page);
  await abrirJob(page, falha);
  await expect(page.getByTestId("detail-status")).toHaveText("Falhou");
  await expect(page.getByTestId("nova-versao")).toBeHidden();

  await abrirJob(page, origem);
  await page.getByTestId("nova-versao").click();
  await expect(page.getByTestId("upload-file")).toContainText(ARQUIVO);
  await page.getByTestId("rascunho-descartar").click();
  await expect(page.getByTestId("rascunho")).toBeHidden();
  await expect(page.getByTestId("upload-file")).toHaveText("Nenhum arquivo selecionado");
  await expect(page.getByTestId("detail-task-id")).toHaveText(origem);
  await expect(page.locator("[data-aviso-job]").first()).toBeAttached();
  await abrirPainel(page, "textos");
  await expect(campo(page, "projeto")).toHaveValue("");
});
