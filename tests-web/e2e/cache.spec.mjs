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
