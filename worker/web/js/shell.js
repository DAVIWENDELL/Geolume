// Moldura do editor: navegação, painéis, abas, menus e aviso.
// Só apresentação: nada aqui conhece a API, o job ou a prancha. Escolhas ficam em memória, até o logout.

const ESTREITA = "(max-width: 1023px)";
// Itens da navegação que abrem as propriedades: aba e, quando há, a seção dentro dela.
const DIREITA = {
  textos: { aba: "propriedades", secao: "textos" },
  identidade: { aba: "propriedades", secao: "identidade" },
  camadas: { aba: "camadas" },
  estilo: { aba: "estilo" },
};

export function createShell(doc = document) {
  const $ = (sel) => doc.querySelector(sel);
  const $$ = (sel) => [...doc.querySelectorAll(sel)];
  const editor = $('[data-testid="app"]');
  const lados = { esquerda: $('[data-lado="esquerda"]'), direita: $('[data-lado="direita"]') };
  const itens = $$("[data-nav]");
  const paineis = $$("[data-painel]");
  const abas = $$("[data-aba]");
  const botaoFoco = $("[data-foco]");
  const botaoRail = $("[data-rail-recolher]");
  const centro = $("[data-centro]");
  const estreita = () => matchMedia(ESTREITA).matches;

  let painel = "projeto";
  let aba = "propriedades";
  let secao = "textos";
  let foco = false; // Pré-visualização: só a prancha, sem os painéis

  function pintar() {
    for (const el of paineis) el.hidden = el.dataset.painel !== painel;
    for (const el of abas) {
      const ativa = el.dataset.aba === aba;
      el.setAttribute("aria-selected", String(ativa));
      el.tabIndex = ativa ? 0 : -1;
      $(`[data-conteudo="${el.dataset.aba}"]`).hidden = !ativa;
    }
    for (const el of itens) {
      const id = el.dataset.nav;
      const direita = DIREITA[id];
      const ativo = direita
        ? !lados.direita.hidden && !foco && direita.aba === aba && (!direita.secao || direita.secao === secao)
        : !lados.esquerda.hidden && !foco && id === painel;
      if (ativo) el.setAttribute("aria-current", "true");
      else el.removeAttribute("aria-current");
    }
    editor.toggleAttribute("data-foco-ativo", foco);
    botaoFoco.setAttribute("aria-pressed", String(foco));
  }

  /** Abre um destino da navegação. Repetir o painel esquerdo aberto o recolhe (só na tela larga). */
  function ir(id, { alternar = false } = {}) {
    const direita = DIREITA[id];
    const lado = direita ? lados.direita : lados.esquerda;
    if (alternar && !direita && !foco && !lado.hidden && painel === id && !estreita()) {
      lado.hidden = true;
      pintar();
      return;
    }
    foco = false;
    lado.hidden = false;
    if (direita) {
      aba = direita.aba;
      if (direita.secao) secao = direita.secao;
    } else {
      painel = id;
    }
    pintar();
    const alvo = direita?.secao ? $(`[data-secao="${direita.secao}"]`) : null;
    if (alvo) alvo.open = true;
    if (estreita()) (alvo ?? lado).scrollIntoView({ block: "start" });
    else alvo?.scrollIntoView({ block: "nearest" });
  }

  function escolherAba(id, { focar = false } = {}) {
    aba = id;
    pintar();
    if (focar) abas.find((el) => el.dataset.aba === id).focus();
  }

  for (const el of itens) el.addEventListener("click", () => ir(el.dataset.nav, { alternar: true }));
  for (const el of $$("[data-nav-atalho]")) el.addEventListener("click", () => ir(el.dataset.navAtalho));
  for (const el of abas) {
    el.addEventListener("click", () => escolherAba(el.dataset.aba));
    el.addEventListener("keydown", (event) => {
      const passo = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!passo) return;
      event.preventDefault();
      escolherAba(abas[(abas.indexOf(el) + passo + abas.length) % abas.length].dataset.aba, { focar: true });
    });
  }
  for (const el of $$("[data-fechar]")) {
    el.addEventListener("click", () => {
      const lado = el.dataset.fechar;
      lados[lado].hidden = true;
      pintar();
      // O foco não some com o painel: volta para o item da navegação que o reabre.
      const volta = lado === "esquerda" ? painel : aba === "propriedades" ? secao : aba;
      itens.find((item) => item.dataset.nav === volta)?.focus();
    });
  }
  $("[data-abrir-textos]").addEventListener("click", () => {
    ir("textos");
    $("#prancha-projeto").focus();
  });
  botaoFoco.addEventListener("click", () => {
    foco = !foco;
    pintar();
  });
  botaoRail.addEventListener("click", () => {
    const recolhida = editor.toggleAttribute("data-rail-recolhida");
    botaoRail.setAttribute("aria-expanded", String(!recolhida));
    botaoRail.setAttribute("aria-label", recolhida ? "Expandir a navegação" : "Recolher a navegação");
  });

  // ---- Menus (Exportar e perfil) ------------------------------------------

  const menus = $$("[data-menu]").map((raiz) => ({
    raiz,
    botao: raiz.querySelector("[data-menu-botao]"),
    lista: raiz.querySelector("[data-menu-lista]"),
  }));
  function abrirMenu(menu, aberto) {
    menu.lista.hidden = !aberto;
    menu.botao.setAttribute("aria-expanded", String(aberto));
  }
  const fecharMenus = () => menus.forEach((menu) => abrirMenu(menu, false));
  for (const menu of menus) {
    menu.botao.addEventListener("click", () => {
      const abrir = menu.lista.hidden;
      fecharMenus();
      abrirMenu(menu, abrir);
    });
    menu.lista.addEventListener("click", (event) => event.target.closest("a, button") && abrirMenu(menu, false));
  }
  doc.addEventListener("click", (event) => {
    for (const menu of menus) if (!menu.raiz.contains(event.target)) abrirMenu(menu, false);
  });
  doc.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const aberto = menus.find((menu) => !menu.lista.hidden);
    if (aberto) {
      abrirMenu(aberto, false);
      aberto.botao.focus();
    } else if (foco && !doc.fullscreenElement) {
      foco = false;
      pintar();
    }
  });

  // ---- Tela cheia ---------------------------------------------------------

  const botaoTela = $("[data-tela-cheia]");
  botaoTela.hidden = !doc.fullscreenEnabled;
  botaoTela.addEventListener("click", () => {
    const pedido = doc.fullscreenElement ? doc.exitFullscreen() : centro.requestFullscreen();
    pedido.catch(() => {}); // o navegador pode recusar; a tela segue como está
  });
  doc.addEventListener("fullscreenchange", () => {
    const ativa = doc.fullscreenElement === centro;
    botaoTela.setAttribute("aria-pressed", String(ativa));
    botaoTela.setAttribute("aria-label", ativa ? "Sair da tela cheia" : "Tela cheia");
  });

  // ---- Notificação: o texto é de app.js (upload-message); aqui ela só aparece e some ----

  const caixa = $("[data-notificacao]");
  const texto = caixa.querySelector("p");
  let relogio;
  new MutationObserver(() => {
    clearTimeout(relogio);
    caixa.dataset.kind = texto.dataset.kind ?? "";
    caixa.toggleAttribute("data-visivel", Boolean(texto.textContent));
    // Erro fica até ser fechado ou resolvido; confirmação some sozinha.
    if (texto.dataset.kind === "ok") relogio = setTimeout(() => caixa.removeAttribute("data-visivel"), 6_000);
  }).observe(texto, { childList: true, characterData: true, subtree: true, attributes: true });
  $("[data-notificacao-fechar]").addEventListener("click", () => caixa.removeAttribute("data-visivel"));

  pintar();

  return {
    ir,
    /** Job aberto pelo histórico: na tela estreita, leva até o mapa e o resultado. */
    mostrarCentro() {
      if (estreita()) centro.scrollIntoView({ block: "start" });
    },
    /** Logout: tudo volta ao estado inicial para o próximo usuário. */
    reset() {
      fecharMenus();
      if (doc.fullscreenElement) doc.exitFullscreen().catch(() => {});
      painel = "projeto";
      aba = "propriedades";
      secao = "textos";
      foco = false;
      lados.esquerda.hidden = false;
      lados.direita.hidden = false;
      pintar();
    },
  };
}
