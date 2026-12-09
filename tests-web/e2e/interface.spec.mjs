import { test, expect } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { abrirJob, abrirPainel } from "./helpers.mjs";

// Moldura do editor: navegação, painéis, abas, barra superior, modelos e tamanhos de tela.
const fixture = (name) => fileURLToPath(new URL(`../../worker/tests/fixtures/${name}`, import.meta.url));
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", "base64");
const nav = (page, id) => page.locator(`[data-nav="${id}"]`);
const lado = (page, qual) => page.locator(`[data-lado="${qual}"]`);
const polygon = (page) => page.getByTestId("preview-map").locator("path.geolume-poligono");
const largura = (page) => page.viewportSize().width;

async function escolher(page, nome = "gleba_rural_exemplo.geojson") {
  await page.getByTestId("upload-input").setInputFiles(fixture(nome));
  await expect(polygon(page)).toHaveCount(1);
}

async function processar(page) {
  await escolher(page, "lote_simples.geojson");
  await page.getByTestId("upload-submit").click();
  await expect(page.getByTestId("detail-status")).toHaveText("Concluído", { timeout: 90_000 });
}

test.beforeEach(async ({ page }) => {
  await page.route(/^https:\/\/tile\.openstreetmap\.org\//, (route) => route.fulfill({ status: 200, contentType: "image/png", body: PNG }));
  await page.goto("/");
  await expect(page.getByTestId("app")).toBeVisible();
});

test("cada item da navegação abre o painel dele", async ({ page }) => {
  for (const id of ["modelos", "historico", "ajuda", "projeto"]) {
    await abrirPainel(page, id);
    await expect(page.locator(`[data-painel="${id}"]`)).toBeVisible();
    await expect(page.locator("[data-painel]:visible")).toHaveCount(1);
  }
  for (const [id, aba] of [["camadas", "camadas"], ["estilo", "estilo"], ["identidade", "propriedades"], ["textos", "propriedades"]]) {
    await abrirPainel(page, id);
    await expect(page.locator(`[data-aba="${aba}"]`)).toHaveAttribute("aria-selected", "true");
    await expect(page.locator(`[data-conteudo="${aba}"]`)).toBeVisible();
  }
});

test("painéis recolhem, o mapa ocupa o espaço e o foco volta para a navegação", async ({ page }) => {
  test.skip(largura(page) < 1024, "abaixo de 1024 px os painéis ficam em uma coluna");
  const centro = async () => (await page.locator("[data-centro]").boundingBox()).width;
  const inicial = await centro();
  await nav(page, "projeto").click();
  await expect(lado(page, "esquerda")).toBeHidden();
  expect(await centro()).toBeGreaterThan(inicial + 200);
  await nav(page, "projeto").click();
  await expect(lado(page, "esquerda")).toBeVisible();

  await page.getByRole("button", { name: "Fechar as propriedades" }).click();
  await expect(lado(page, "direita")).toBeHidden();
  await expect(nav(page, "textos")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(lado(page, "direita")).toBeVisible();

  await page.getByRole("button", { name: "Recolher a navegação" }).click();
  await expect.poll(async () => (await page.locator(".rail").boundingBox()).width).toBeLessThanOrEqual(64);
  await expect(page.getByRole("button", { name: "Modelos", exact: true })).toBeVisible(); // o nome continua acessível
  await page.getByRole("button", { name: "Expandir a navegação" }).click();
});

test("abas pelo teclado", async ({ page }) => {
  await page.getByRole("tab", { name: "Propriedades" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Camadas" })).toBeFocused();
  await expect(page.getByRole("tab", { name: "Camadas" })).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowLeft");
  await expect(page.getByRole("tab", { name: "Estilo" })).toHaveAttribute("aria-selected", "true");
});

test("Pré-visualização mostra só a prancha e Esc volta", async ({ page }) => {
  test.skip(largura(page) < 1024, "o botão só existe na tela larga");
  await escolher(page);
  await page.getByRole("button", { name: "Pré-visualização" }).click();
  await expect(lado(page, "esquerda")).toBeHidden();
  await expect(lado(page, "direita")).toBeHidden();
  await expect(polygon(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(lado(page, "esquerda")).toBeVisible();
  await expect(lado(page, "direita")).toBeVisible();
});

test("Exportar e Memorial só valem para o job concluído que está na tela", async ({ page, request }) => {
  const exportar = page.getByTestId("exportar");
  const memorial = page.getByTestId("memorial");
  const bloqueados = async () => {
    await expect(exportar).toBeDisabled();
    await expect(memorial).toHaveAttribute("aria-disabled", "true");
    await expect(memorial).not.toHaveAttribute("href", /./);
  };
  await bloqueados();
  await processar(page);
  const taskId = await page.getByTestId("detail-task-id").textContent();
  await expect(memorial).toHaveAttribute("href", `/jobs/${taskId}/files/memorial`);
  await exportar.click();
  const itens = page.locator("[data-exportar-lista] a");
  await expect(itens).toHaveCount(3);
  for (const item of await itens.all()) {
    await expect(item).toBeVisible();
    expect((await request.get(await item.getAttribute("href"))).status()).toBe(200);
  }
  const download = page.waitForEvent("download");
  await itens.first().click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);

  // Arquivo novo na tela: os documentos do job anterior não podem parecer dele.
  await escolher(page);
  await bloqueados();
});

test("menu do usuário fecha com Esc e com clique fora", async ({ page }) => {
  const perfil = page.getByTestId("perfil");
  await perfil.click();
  await expect(page.getByTestId("session-user")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("session-user")).toBeHidden();
  await expect(perfil).toBeFocused();
  await perfil.click();
  await page.locator(".topo-logo").click();
  await expect(page.getByTestId("session-user")).toBeHidden();
});

test("remover o arquivo volta ao estado vazio e permite escolher o mesmo de novo", async ({ page }) => {
  await escolher(page);
  await page.getByTestId("upload-remove").click();
  await expect(page.getByTestId("upload-file")).toHaveText("Nenhum arquivo selecionado");
  await expect(page.getByTestId("preview-map")).toBeHidden();
  await expect(page.getByTestId("upload-submit")).toBeDisabled();
  await escolher(page);
  await expect(page.getByTestId("upload-submit")).toBeEnabled();
});

test("ferramentas do mapa: desabilitadas sem polígono; zoom, centralizar e ocultar funcionam", async ({ page }) => {
  for (const botao of await page.locator("[data-mapa]").all()) await expect(botao).toBeDisabled();
  await escolher(page);
  const nivel = async () => Number(await page.getByTestId("zoom-valor").textContent());
  const antes = await nivel();
  await page.getByRole("button", { name: "Diminuir o zoom" }).click();
  await expect.poll(nivel).toBe(antes - 1);
  await page.getByRole("button", { name: "Aumentar o zoom" }).click();
  await expect.poll(nivel).toBe(antes);
  await page.getByTestId("map-center").click();
  await expect(polygon(page)).toBeVisible();
  await page.getByTestId("polygon-button").click();
  await expect(polygon(page)).toHaveCount(0);
  await page.getByTestId("polygon-button").click();
  await expect(polygon(page)).toHaveCount(1);
});

test("a marca é só GeoLume", async ({ page }) => {
  expect(await page.locator("html").evaluate((el) => el.innerHTML)).not.toMatch(/studio|estúdio/i);
});

test("controles têm nome acessível e o texto visível tem contraste de 4,5:1", async ({ page }) => {
  await processar(page);
  const problemas = [];
  for (const id of ["projeto", "modelos", "historico", "ajuda", "textos", "camadas", "estilo"]) {
    await abrirPainel(page, id);
    await page.mouse.move(0, 0);
    await page.waitForTimeout(350); // transições de cor
    problemas.push(...await page.evaluate((painel) => {
      const rgba = (s) => (s.match(/[\d.]+/g) ?? [0, 0, 0, 0]).map(Number);
      const lum = (c) => {
        const [r, g, b] = c.map((v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      };
      const sobre = ([r, g, b, a = 1], base) => [r, g, b].map((v, i) => v * a + base[i] * (1 - a));
      const fundo = (el) => {
        const pilha = [];
        for (let e = el; e; e = e.parentElement) pilha.push(rgba(getComputedStyle(e).backgroundColor));
        return pilha.reverse().reduce((base, c) => sobre(c, base), [255, 255, 255]);
      };
      const achados = [];
      for (const el of document.querySelectorAll("body *")) {
        if (!el.checkVisibility({ visibilityProperty: true, opacityProperty: true }) || el.closest(".map, svg, [data-testid=prancha-head]")) continue;
        if (el.matches("button, a[href], input, [role=tab]")) {
          const nome = el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") || el.labels?.length || el.textContent.trim();
          if (!nome) achados.push(`${painel}: sem nome ${el.outerHTML.slice(0, 90)}`);
        }
        if (el.matches(":disabled, :disabled *, [aria-disabled=true], [aria-disabled=true] *")) continue;
        if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
        const base = fundo(el);
        const [a, b] = [lum(sobre(rgba(getComputedStyle(el).color), base)), lum(base)].sort((x, y) => y - x);
        const razao = (a + 0.05) / (b + 0.05);
        if (razao < 4.5) achados.push(`${painel}: ${razao.toFixed(2)} "${el.textContent.trim().slice(0, 40)}"`);
      }
      return achados;
    }, id));
  }
  expect([...new Set(problemas)]).toEqual([]);
});

const TAMANHOS = [[1024, 768], [1280, 720], [1366, 768], [1440, 900], [1920, 1080], [2560, 1080]];
for (const [width, height] of TAMANHOS) {
  test(`editor cabe na tela ${width}x${height}, sem rolagem da página nem sobreposição`, async ({ page, isMobile }) => {
    test.skip(isMobile, "tamanhos de desktop");
    await page.setViewportSize({ width, height });
    await processar(page);
    const taskId = await page.getByTestId("detail-task-id").textContent();
    await abrirJob(page, taskId);
    const medidas = await page.evaluate(() => {
      const raiz = document.documentElement;
      const caixas = [".rail", '[data-lado="esquerda"]', "[data-centro]", '[data-lado="direita"]'].map((s) => document.querySelector(s).getBoundingClientRect());
      const cortados = [...document.querySelectorAll(".topo-acoes .btn, .aba, .doc, .metric dd, .grupo, .rail-item, [data-fechar]")]
        .filter((el) => el.checkVisibility())
        .filter((el) => {
          const r = el.getBoundingClientRect();
          const transborda = !el.querySelector("[data-dica]") && el.scrollWidth > el.clientWidth + 1; // a dica flutuante, invisível, conta na rolagem
          return transborda || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5;
        }).map((el) => el.className + " " + el.textContent.trim().slice(0, 30));
      const r = (s) => document.querySelector(s).getBoundingClientRect();
      return {
        rolagem: [raiz.scrollWidth - innerWidth, raiz.scrollHeight - innerHeight],
        emOrdem: caixas.every((c, i) => i === 0 || c.left >= caixas[i - 1].right - 1),
        resultadoDentro: r(".detail").bottom <= r(".barra").top + 1 && r(".folha").bottom <= r(".rodape-mapa").top + 1,
        docsLivres: r(".docs").left >= r(".metrics dl").right - 1 || r(".docs").top >= r(".metrics").bottom - 1,
        mapa: r(".map").height,
        mapaLargura: r(".map").width,
        cortados,
      };
    });
    expect(medidas.rolagem[0]).toBeLessThanOrEqual(0);
    expect(medidas.rolagem[1]).toBeLessThanOrEqual(0);
    expect(medidas).toMatchObject({ emOrdem: true, resultadoDentro: true, docsLivres: true, cortados: [] });
    // A folha é a prévia do modelo (Padrão: mapa de 200 × 125 mm): o mapa guarda essa proporção e, na tela
    // mais apertada (1024×768, painéis e Resultado abertos), fica com cerca de 125 px. Abaixo de 120 px, falha.
    expect(medidas.mapa).toBeGreaterThanOrEqual(120);
    expect(Math.abs(medidas.mapaLargura / medidas.mapa - 200 / 125)).toBeLessThan(0.05);
  });
}
