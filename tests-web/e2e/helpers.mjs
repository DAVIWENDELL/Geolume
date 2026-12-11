import { expect } from "@playwright/test";

/**
 * Abre um destino da navegação: projeto, modelos, historico, ajuda (painel esquerdo) ou
 * textos, camadas, estilo, identidade (propriedades). Repetir o clique no painel esquerdo aberto
 * o recolhe, por isso só clica quando ele ainda não é o atual.
 */
export async function abrirPainel(page, id) {
  const item = page.locator(`[data-nav="${id}"]`);
  if ((await item.getAttribute("aria-current")) !== "true") await item.click();
  await expect(item).toHaveAttribute("aria-current", "true");
}

export const linhaDoJob = (page, taskId) => page.locator(`[data-testid="jobs-row"][data-task-id="${taskId}"]`);

export async function abrirJob(page, taskId) {
  await abrirPainel(page, "historico");
  // O nome do arquivo: o meio da linha tem os links de download.
  await linhaDoJob(page, taskId).locator("td").first().click();
}

export async function escolherLayout(page, valor) {
  await abrirPainel(page, "modelos");
  await page.getByTestId(`prancha-layout-${valor}`).check();
}

export async function escolherEstilo(page, id) {
  await abrirPainel(page, "estilo");
  await page.locator(`[data-testid="estilo-card"][data-estilo="${id}"] input`).check();
}

export async function sair(page) {
  await page.getByTestId("perfil").click();
  await page.getByTestId("logout").click();
}

/** Altura mínima de um alvo: 44 px no toque; 24 px no desktop (WCAG 2.2, 2.5.8). */
export const alvoMinimo = (largura) => (largura < 1024 ? 44 : 24);
