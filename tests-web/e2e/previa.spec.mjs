import { test, expect, request as playwrightRequest } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { abrirPainel, escolherLayout } from "./helpers.mjs";
import { LAYOUTS, paginaEsquema } from "../../worker/web/js/prancha.js";

// Prévia esquemática na folha central: mapa e quadros do modelo, nas medidas das miniaturas (e do PDF).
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
const IMOVEIS = ["imovel_alongado.geojson", "imovel_muitos_vertices.geojson"];
const NOTA = "Prévia esquemática da folha: posição do mapa e dos quadros neste modelo. O mapa.pdf gerado no processamento é o resultado final.";

const polygon = (page) => page.getByTestId("preview-map").locator("path.geolume-poligono");

async function abrir(page) {
  await page.route(TILE, (route) => route.fulfill({ status: 200, contentType: "image/png", body: PNG }));
  await page.goto("/");
  await expect(page.getByTestId("app")).toBeVisible();
}

/** Caixas na tela: corpo da folha, mapa e cada quadro (com as medidas do título). */
function medir(page) {
  return page.evaluate(() => {
    const caixa = (el) => {
      const r = el.getBoundingClientRect();
      return { x: r.x, y: r.y, w: r.width, h: r.height };
    };
    return {
      corpo: caixa(document.querySelector("[data-pagina-corpo]")),
      mapa: caixa(document.querySelector('[data-testid="preview-map"]')),
      poligono: caixa(document.querySelector("path.geolume-poligono")),
      quadros: [...document.querySelectorAll("[data-quadros] .quadro")].map((q) => {
        const titulo = q.querySelector(".quadro-titulo");
        return {
          nome: q.dataset.quadro, texto: titulo.textContent, ...caixa(q),
          fonte: parseFloat(getComputedStyle(titulo).fontSize),
          fundo: getComputedStyle(q).backgroundColor,
          cortadoX: titulo.scrollWidth > titulo.clientWidth + 1,
          tituloDentro: titulo.getBoundingClientRect().bottom <= q.getBoundingClientRect().bottom + 0.5,
        };
      }),
      rolagem: document.documentElement.scrollWidth - innerWidth,
    };
  });
}

test("a folha mostra mapa e quadros de cada modelo, nas medidas das miniaturas, e se diz esquemática", async ({ page, isMobile }) => {
  await abrir(page);
  await page.getByTestId("upload-input").setInputFiles(fixture("gleba_rural_exemplo.geojson"));
  await expect(polygon(page)).toHaveCount(1);
  await expect(page.getByTestId("previa-nota")).toHaveText(NOTA);
  for (const layout of LAYOUTS) {
    await escolherLayout(page, layout.valor);
    const esquema = paginaEsquema(layout);
    await expect(page.locator("[data-folha]")).toHaveAttribute("data-layout", layout.valor);
    await expect(page.locator("[data-quadros] .quadro")).toHaveCount(esquema.quadros.length);
    const m = await medir(page);
    expect(m.quadros.map((q) => [q.nome, q.texto]), layout.valor).toEqual(esquema.quadros.map((q) => [q.nome, q.titulo]));
    // Posições em % do corpo; no celular o corpo cresce na altura até o mapa ter 200 px, então a proporção só vale no desktop.
    const confere = (box, c, rotulo) => {
      expect(Math.abs((box.x - m.corpo.x) / m.corpo.w * 100 - c.left), `${rotulo} left`).toBeLessThan(0.6);
      expect(Math.abs(box.w / m.corpo.w * 100 - c.width), `${rotulo} width`).toBeLessThan(0.6);
      expect(Math.abs((box.y - m.corpo.y) / m.corpo.h * 100 - c.top), `${rotulo} top`).toBeLessThan(0.6);
      expect(Math.abs(box.h / m.corpo.h * 100 - c.height), `${rotulo} height`).toBeLessThan(0.6);
    };
    confere(m.mapa, esquema.mapa, `${layout.valor}/mapa`);
    for (const [i, q] of esquema.quadros.entries()) confere(m.quadros[i], q.caixa, `${layout.valor}/${q.nome}`);
    if (!isMobile) expect(Math.abs(m.corpo.w / m.corpo.h - esquema.proporcao) / esquema.proporcao, layout.valor).toBeLessThan(0.02);
    else expect(m.mapa.h, layout.valor).toBeGreaterThanOrEqual(199.5);
    expect(m.rolagem, layout.valor).toBeLessThanOrEqual(0);

    if (layout.valor === "nenhuma") {
      await expect(page.locator('[data-quadro="autoria"]')).toHaveAttribute("aria-label", "Autoria: Gerado pelo GeoLume");
    }

    // Faixa de título em todos os modelos; o Moderno mantém a faixa verde mais escura.
    const fundo = await page.getByTestId("prancha-head").evaluate((el) => getComputedStyle(el).backgroundColor);
    if (layout.moderna) {
      expect(fundo, layout.valor).toBe("rgb(9, 61, 48)");
      await expect(page.getByTestId("prancha-title")).toHaveCSS("color", "rgb(255, 255, 255)");
    } else {
      expect(fundo, layout.valor).toBe("rgb(227, 241, 232)");
      await expect(page.getByTestId("prancha-title")).toHaveCSS("color", "rgb(9, 61, 48)");
    }
  }
  // Escolha explícita: não depende da ordem de LAYOUTS nem do último modelo do laço.
  await escolherLayout(page, "moderno");
  await expect(page.locator('[data-quadros] [data-quadro="tabela"]')).toHaveCount(1); // Moderno tem tabela
  await escolherLayout(page, "aberto");
  const compacto = await medir(page);
  for (const q of compacto.quadros) {
    const sobrepoeMapa = q.x < compacto.mapa.x + compacto.mapa.w && compacto.mapa.x < q.x + q.w &&
      q.y < compacto.mapa.y + compacto.mapa.h && compacto.mapa.y < q.y + q.h;
    expect(sobrepoeMapa, `Compacto/${q.nome}`).toBe(true);
    expect(q.fundo, `Compacto/${q.nome}`).not.toBe("rgba(0, 0, 0, 0)");
  }
  await expect(page.locator('[data-quadros] [data-quadro="tabela"]')).toHaveCount(0);
});

for (const comLogo of [false, true]) {
  test(`título e responsável no centro da faixa e dentro dela em todos os modelos, ${comLogo ? "com" : "sem"} logo`, async ({ page }) => {
    await abrir(page);
    await page.getByTestId("upload-input").setInputFiles(fixture("gleba_rural_exemplo.geojson"));
    await expect(polygon(page)).toHaveCount(1);
    await abrirPainel(page, "textos");
    await page.getByTestId("prancha-input-projeto").fill("Loteamento Fictício");
    await page.getByTestId("prancha-input-responsavel").fill("Eng. Fictícia");
    if (comLogo) {
      const logo = await page.evaluate(() => {
        const c = Object.assign(document.createElement("canvas"), { width: 400, height: 100 });
        c.getContext("2d").fillRect(0, 0, 400, 100);
        return c.toDataURL("image/png").split(",")[1];
      });
      await page.getByTestId("prancha-input-logo").setInputFiles({ name: "l.png", mimeType: "image/png", buffer: Buffer.from(logo, "base64") });
      await expect(page.getByTestId("prancha-logo")).toBeVisible();
    }
    for (const { valor } of LAYOUTS) {
      await escolherLayout(page, valor);
      const m = await page.evaluate(() => {
        const el = (id) => document.querySelector(`[data-testid="${id}"]`);
        const texto = (no) => {
          const r = document.createRange();
          r.selectNodeContents(no);
          return r.getBoundingClientRect().toJSON();
        };
        return {
          faixa: el("prancha-head").getBoundingClientRect().toJSON(),
          textos: ["prancha-title", "prancha-responsavel"].map((id) => texto(el(id))),
          lados: ["prancha-legenda", "prancha-logo"].map(el).filter((n) => !n.hidden).map((n) => n.getBoundingClientRect().toJSON()),
        };
      });
      for (const t of m.textos) {
        expect(Math.abs((t.left + t.right) / 2 - (m.faixa.left + m.faixa.right) / 2), `${valor}: centro`).toBeLessThanOrEqual(2);
        expect(t.top, `${valor}: topo`).toBeGreaterThanOrEqual(m.faixa.top - 0.5);
        expect(t.bottom, `${valor}: base`).toBeLessThanOrEqual(m.faixa.bottom + 0.5);
        for (const l of m.lados) expect(l.right <= t.left + 0.5 || l.left >= t.right - 0.5, `${valor}: lado sobre o texto`).toBe(true);
      }
      for (const l of m.lados) {
        expect(l.left, `${valor}: lado`).toBeGreaterThanOrEqual(m.faixa.left);
        expect(l.right, `${valor}: lado`).toBeLessThanOrEqual(m.faixa.right);
      }
    }
  });
}

test("Compacto e Mapa alto: o polígono fica inteiro fora dos quadros sobre o mapa, ao trocar de modelo, enquadrar e centralizar", async ({ page }) => {
  await abrir(page);
  for (const arquivo of ["gleba_rural_exemplo.geojson", ...IMOVEIS]) {
    await escolherLayout(page, "largo");
    await page.getByTestId("upload-input").setInputFiles(fixture(arquivo));
    await expect(polygon(page)).toHaveCount(1);
    for (const valor of ["aberto", "retrato"]) {
      await escolherLayout(page, valor);
      for (const botao of [null, "polygon-fit", "map-center"]) {
        if (botao) await page.getByTestId(botao).click();
        await page.waitForTimeout(500); // fim da animação
        const m = await medir(page);
        const rotulo = `${arquivo}/${valor}/${botao}`;
        const p = m.poligono;
        expect(p.x, rotulo).toBeGreaterThanOrEqual(m.mapa.x);
        expect(p.y, rotulo).toBeGreaterThanOrEqual(m.mapa.y);
        for (const q of m.quadros) {
          expect(p.x + p.w <= q.x || q.x + q.w <= p.x || p.y + p.h <= q.y || q.y + q.h <= p.y, `${rotulo}/${q.nome}`).toBe(true);
        }
      }
    }
  }
});

test("miniaturas mostram o encarte onde o modelo tem um", async ({ page }) => {
  await abrir(page);
  await abrirPainel(page, "modelos");
  for (const { valor, encarte } of LAYOUTS) {
    const cartao = page.locator(".prancha-layout-card", { has: page.getByTestId(`prancha-layout-${valor}`) });
    await expect(cartao.locator(".mini-encarte"), valor).toHaveCount(encarte ? 1 : 0);
  }
});

test("legibilidade na tela: imóvel alongado e com muitos vértices em pé, deitado e no Moderno", async ({ page }) => {
  await abrir(page);
  for (const arquivo of IMOVEIS) {
    await page.getByTestId("upload-input").setInputFiles(fixture(arquivo));
    await expect(polygon(page)).toHaveCount(1);
    for (const valor of ["retrato", "nenhuma", "moderno"]) {
      await escolherLayout(page, valor);
      await page.getByTestId("polygon-fit").click();
      await page.waitForTimeout(400); // fim da animação do enquadramento
      const m = await medir(page);
      const rotulo = `${arquivo}/${valor}`;
      // Polígono inteiro dentro do quadro do mapa e grande o bastante para ler a forma.
      expect(m.poligono.x, rotulo).toBeGreaterThanOrEqual(m.mapa.x - 1);
      expect(m.poligono.y, rotulo).toBeGreaterThanOrEqual(m.mapa.y - 1);
      expect(m.poligono.x + m.poligono.w, rotulo).toBeLessThanOrEqual(m.mapa.x + m.mapa.w + 1);
      expect(m.poligono.y + m.poligono.h, rotulo).toBeLessThanOrEqual(m.mapa.y + m.mapa.h + 1);
      expect(m.poligono.w >= m.mapa.w * 0.4 || m.poligono.h >= m.mapa.h * 0.4, rotulo).toBe(true);
      expect(m.mapa.h, rotulo).toBeGreaterThanOrEqual(120);
      // Títulos dos quadros: pelo menos 11 px, sem corte na largura nem para fora do quadro.
      for (const q of m.quadros) {
        expect(q.fonte, `${rotulo}/${q.nome}`).toBeGreaterThanOrEqual(11);
        expect(q.cortadoX, `${rotulo}/${q.nome}`).toBe(false);
        expect(q.tituloDentro, `${rotulo}/${q.nome}`).toBe(true);
      }
      expect(m.rolagem, rotulo).toBeLessThanOrEqual(0);
    }
  }
});

// ---- PDF A4 dos mesmos imóveis: o resultado final ----------------------------------------------

function poppler(args, pdf) {
  return execFileSync("docker", ["compose", "exec", "-T", "api", ...args], { input: pdf, cwd: REPO, maxBuffer: 64 * 1024 * 1024 });
}

/** Caixa (mm) dos pixels magenta dentro do quadro do mapa (a amostra da legenda, com a mesma cor, fica fora),
 *  no PDF rasterizado a 150 dpi: o preenchimento opaco do polígono. */
function caixaDoPoligono(pdf, [mx, my, mw, mh]) {
  const ppm = poppler(["pdftoppm", "-r", "150", "-"], pdf);
  const [cabecalho, largura, altura] = ppm.subarray(0, 64).toString("latin1").match(/^P6\s+(\d+)\s+(\d+)\s+255\s/);
  const px = ppm.subarray(cabecalho.length);
  let [x0, y0, x1, y1] = [Infinity, Infinity, -1, -1];
  const px150 = (mm) => Math.round((mm * 150) / 25.4);
  for (let y = px150(my); y < Math.min(Number(altura), px150(my + mh)); y += 1) {
    for (let x = px150(mx); x < Math.min(Number(largura), px150(mx + mw)); x += 1) {
      const i = (y * Number(largura) + x) * 3;
      if (px[i] > 240 && px[i + 1] < 20 && px[i + 2] > 240) {
        x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      }
    }
  }
  const mm = (v) => (v * 25.4) / 150;
  return { x: mm(x0), y: mm(y0), w: mm(x1 - x0), h: mm(y1 - y0) };
}

test("legibilidade no PDF A4: os dois imóveis cabem no quadro do mapa, grandes, com o aviso dos vértices", async ({ baseURL }, info) => {
  test.skip(info.project.name !== "chrome-desktop", "PDF não depende da tela");
  test.setTimeout(300_000);
  const a = await playwrightRequest.newContext({ baseURL, storageState: AUTH("a.json") });
  try {
    for (const arquivo of IMOVEIS) {
      for (const valor of ["retrato", "largo", "nenhuma"]) {
        const rotulo = `${arquivo}/${valor}`;
        const res = await a.post("/jobs/async", {
          headers: CSRF,
          multipart: {
            file: { name: arquivo, mimeType: "application/geo+json", buffer: readFileSync(fixture(arquivo)) },
            legenda: valor, cor_contorno: "#FF00FF", cor_preenchimento: "#FF00FF", alfa_preenchimento: "1",
          },
        });
        expect(res.status(), rotulo).toBe(202);
        const taskId = (await res.json()).task_id;
        await expect.poll(async () => (await (await a.get(`/jobs/${taskId}`)).json()).status, { timeout: 90_000 }).toBe("completed");
        const pdf = await (await a.get(`/jobs/${taskId}/files/mapa`)).body();
        expect(poppler(["pdfinfo", "-"], pdf).toString("utf-8"), rotulo).toMatch(/^Pages:\s+1$/m);

        const [x, y, w, h] = LAYOUTS.find((l) => l.valor === valor).mapa;
        // Inteiro no quadro: sem encostar na moldura (encostar = polígono cortado pelo mapa).
        const p = caixaDoPoligono(pdf, [x, y, w, h]);
        expect(p.x, rotulo).toBeGreaterThan(x + 1);
        expect(p.y, rotulo).toBeGreaterThan(y + 1);
        expect(p.x + p.w, rotulo).toBeLessThan(x + w - 1);
        expect(p.y + p.h, rotulo).toBeLessThan(y + h - 1);
        expect(p.w >= w * 0.6 || p.h >= h * 0.6, `${rotulo}: ${JSON.stringify(p)}`).toBe(true);

        const texto = poppler(["pdftotext", "-layout", "-", "-"], pdf).toString("utf-8").replace(/\s+/g, " ");
        if (arquivo === "imovel_muitos_vertices.geojson" && valor !== "retrato") {
          expect(texto, rotulo).toMatch(/Exibidos \d+ de 240 vértices/);
        } else {
          expect(texto, rotulo).not.toContain("Exibidos");
        }
        if (valor === "retrato") expect(texto, rotulo).toContain("(lista no memorial)");
        expect(texto, rotulo).toContain("Fictícia");
      }
    }
  } finally {
    await a.dispose();
  }
});
