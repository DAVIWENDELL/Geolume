// Renderização: dados da API entram no DOM só por textContent e atributos.
import { formatMetrics } from "./geo.js";
import { camadaAtivavel, grupos, legendItems } from "./layers.js";
import { fileLinks, formatBytes, isTerminal, mensagemErro, normalizeStatus, statusLabel } from "./model.js";
import { rotuloPapel } from "./perfil.js";
import { formatoTexto, layoutDe, paginaEsquema, pranchaTitle, responsavelLine } from "./prancha.js";

const STEPS = ["queued", "started", "end"];
const STEP_INDEX = { queued: 0, started: 1, completed: 2, failed: 2 };

function el(tag, props = {}, text) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
  if (text != null) node.textContent = text;
  return node;
}

export function formatDate(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export function renderHealth(root, ok) {
  root.dataset.state = ok ? "ok" : "down";
  root.querySelector(".health-text").textContent = ok ? "API online" : "API indisponível";
}

export function renderUploadFile(root, file) {
  if (file) {
    root.textContent = `${file.name} (${formatBytes(file.size)})`;
    root.dataset.selected = "";
  } else {
    root.textContent = "Nenhum arquivo selecionado";
    delete root.dataset.selected;
  }
}

export function renderSession(root, user) {
  root.hidden = !user;
  const name = root.querySelector('[data-testid="session-user"]');
  name.textContent = user ? user.email : "";
  if (user) name.dataset.role = user.role;
  else delete name.dataset.role;
  root.querySelector("[data-perfil-email]").textContent = user ? user.email : "";
  root.querySelector("[data-perfil-papel]").textContent = user ? rotuloPapel(user.role) : "";
  renderAvatar(root, user?.avatar ?? null);
}

/** Foto do perfil (botão e menu); sem foto, ou se a imagem falhar, fica o ícone padrão. */
export function renderAvatar(root, url) {
  if (typeof url !== "string" || !url.startsWith("/auth/me/avatar?")) url = null; // só a rota da própria API
  for (const img of root.querySelectorAll("[data-perfil-foto]")) {
    if (url) {
      img.onerror = () => { img.hidden = true; img.removeAttribute("src"); };
      img.src = url;
      img.hidden = false;
    } else {
      img.onerror = null;
      img.removeAttribute("src");
      img.hidden = true;
    }
  }
  root.querySelector('[data-testid="perfil-foto-remover"]').hidden = !url;
}

export function renderMessage(root, text, kind) {
  root.textContent = text ?? "";
  if (kind) root.dataset.kind = kind;
  else delete root.dataset.kind;
}

function renderScalebar(bar, status) {
  bar.dataset.status = status;
  const reached = STEP_INDEX[status] ?? -1;
  bar.querySelectorAll("li").forEach((li, i) => {
    if (i < reached || (i === reached && isTerminal(status))) li.dataset.state = "done";
    else if (i === reached) li.dataset.state = "current";
    else delete li.dataset.state;
  });
  bar.querySelector('[data-step="end"] span').textContent = status === "failed" ? "Falhou" : "Concluído";
}

/**
 * Campo com erro: aria-invalid e a mensagem ligada por aria-describedby, sem perder as descrições que ele
 * já tinha. Corrigido, volta ao que era. `campo` é um elemento (ou algo com get/set/removeAttribute).
 */
export function marcarInvalido(campo, invalido, mensagemId) {
  const ids = (campo.getAttribute("aria-describedby") ?? "").split(/\s+/).filter((id) => id && id !== mensagemId);
  if (invalido) {
    campo.setAttribute("aria-invalid", "true");
    ids.push(mensagemId);
  } else {
    campo.removeAttribute("aria-invalid");
  }
  if (ids.length) campo.setAttribute("aria-describedby", ids.join(" "));
  else campo.removeAttribute("aria-describedby");
}

/** Cartão de download: título e descrição para quem lê; o link (o cartão inteiro, por CSS) tem o nome do arquivo. */
function docCard({ kind, filename, href, titulo, descricao }) {
  const card = el("div", { class: "doc", "data-kind": kind });
  const tituloId = `doc-${kind}-titulo`;
  const descId = `doc-${kind}-desc`;
  card.append(
    icone(ICONE_DOC[kind], "doc-ico"),
    el("span", { class: "doc-titulo", id: tituloId }, titulo),
    el("span", { class: "doc-desc", id: descId }, descricao),
    el("a", { class: "doc-link", href, download: filename, "data-kind": kind, "aria-describedby": `${tituloId} ${descId}` }, filename),
  );
  return card;
}

/**
 * job: { task_id, job_id?, input_filename?, status (normalizado), erro? } | null
 * view: { loading, warning }
 */
export function renderDetail(root, job, view = {}) {
  const q = (sel) => root.querySelector(sel);
  q("[data-detail-empty]").hidden = Boolean(job);
  q("[data-detail-body]").hidden = !job;
  q("[data-activity]").hidden = !view.loading;
  if (!job) {
    // Nada do job anterior fica no DOM, nem escondido (troca de usuário na mesma aba).
    for (const sel of ["[data-detail-file]", '[data-testid="detail-job-id"]', '[data-testid="detail-task-id"]',
      '[data-testid="detail-status"]', "[data-status-announcer]", "[data-poll-warning]", '[data-testid="detail-error"]',
      "[data-docs-hint]"]) {
      q(sel).textContent = "";
    }
    q('[data-testid="detail-links"]').replaceChildren();
    return;
  }

  q("[data-detail-file]").textContent = job.input_filename ?? "";
  q('[data-testid="detail-job-id"]').textContent = job.job_id ?? "—";
  q('[data-testid="detail-task-id"]').textContent = job.task_id;

  const status = q('[data-testid="detail-status"]');
  status.textContent = statusLabel(job.status);
  status.dataset.status = job.status;
  // Única região viva do painel: só muda quando o estado muda, não a cada consulta.
  const announcer = q("[data-status-announcer]");
  const announcement = `Estado: ${statusLabel(job.status)}`;
  if (announcer.textContent !== announcement) announcer.textContent = announcement;
  renderScalebar(q("[data-scalebar]"), job.status);

  const warning = q("[data-poll-warning]");
  warning.hidden = !view.warning;
  warning.textContent = view.warning
    ? `Não foi possível atualizar o estado (${view.warning}). Mostrando o último estado conhecido.`
    : "";

  const error = q('[data-testid="detail-error"]');
  const showError = job.status === "failed";
  error.hidden = !showError;
  error.textContent = showError ? mensagemErro(job.erro) || "O worker não informou o motivo da falha." : "";

  const links = q('[data-testid="detail-links"]');
  const completed = job.status === "completed";
  links.replaceChildren(...(completed ? fileLinks(job.task_id, { tabela: Boolean(layoutDe(job.prancha?.legenda).quadros.tabela) }).map(docCard) : []));
  q("[data-docs-hint]").textContent = completed
    ? ""
    : job.status === "failed"
      ? "Nenhum documento gerado."
      : "Os documentos aparecem aqui quando o processamento terminar.";
}

/**
 * Painel de pré-visualização (o mapa em si fica com map.js).
 * view: { message, kind?, metrics?: { areaHa, perimetroM } | null }
 */
export function renderPreview(root, view) {
  const message = root.querySelector('[data-testid="preview-message"]');
  // Região viva: só reescreve quando o texto muda, para não repetir o anúncio.
  if (message.textContent !== view.message || message.dataset.kind !== view.kind) {
    renderMessage(message, view.message, view.kind);
  }

  const box = root.querySelector('[data-testid="preview-metrics"]');
  box.hidden = !view.metrics;
  const { area, perimetro } = view.metrics ? formatMetrics(view.metrics) : { area: "", perimetro: "" };
  root.querySelector('[data-testid="metric-area"]').textContent = area;
  root.querySelector('[data-testid="metric-perimetro"]').textContent = perimetro;
}

/** "#RRGGBB" validado → rgba com o alfa do preenchimento. */
function rgba(hex, alpha) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/**
 * Cabeçalho da prancha acima do mapa, como sai no mapa.pdf, e a miniatura do modelo ao lado do formato.
 * view: null (oculto) | { projeto, responsavel, legenda, logo: URL | null, colors: { contorno, preenchimento }, opacity }
 */
export function renderPranchaHead(root, mini, view) {
  root.hidden = !view;
  root.querySelector('[data-testid="prancha-title"]').textContent = view ? pranchaTitle(view.projeto) : "";
  const responsavel = root.querySelector('[data-testid="prancha-responsavel"]');
  responsavel.textContent = view ? responsavelLine(view.responsavel) : "";
  responsavel.hidden = !responsavel.textContent;

  const logo = root.querySelector('[data-testid="prancha-logo"]');
  if (!view?.logo) {
    logo.hidden = true;
    logo.removeAttribute("src");
  } else if (logo.getAttribute("src") !== view.logo) {
    logo.hidden = false; // o handler de erro da imagem volta a esconder
    logo.src = view.logo;
  }

  const layout = view?.legenda || "nenhuma";
  mini.hidden = !view;
  if (mini.dataset.layout !== layout || !mini.firstChild) {
    mini.dataset.layout = layout;
    mini.replaceChildren(miniatura(layoutDe(layout)));
  }
  const legenda = root.querySelector('[data-testid="prancha-legenda"]');
  legenda.hidden = layout === "nenhuma";
  legenda.dataset.posicao = layout;
  const swatch = root.querySelector('[data-testid="prancha-swatch"]');
  swatch.style.borderColor = view ? view.colors.contorno : "";
  swatch.style.backgroundColor = view ? rgba(view.colors.preenchimento, view.opacity) : "";
}

/** Amostra "Polígono do imóvel" da legenda do mapa com o estilo que o mapa aplicou (polygonStyle). */
export function renderAmostraPoligono(root, { color, fillColor, fillOpacity }) {
  root.style.setProperty("--poligono-contorno", color);
  root.style.setProperty("--poligono-preenchimento", rgba(fillColor, fillOpacity));
}

const SVG = "http://www.w3.org/2000/svg";

/** Ícone do conjunto local (vendor/lucide/icons.svg); nome sempre fixo no código. */
function icone(nome, classe = "") {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", `ico ${classe}`.trim());
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG, "use");
  use.setAttribute("href", `/vendor/lucide/icons.svg#${nome}`);
  svg.append(use);
  return svg;
}

/** Desenho esquemático da folha: só título, área do mapa e quadros, nas posições do PDF. Sem nenhum mapa. */
function miniatura({ pagina: [largura, altura], mapa, quadros, encarte, moderna, solto, guia, mapaFinal, anos = [], rodapes = [] }) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", "mini");
  svg.setAttribute("viewBox", `0 0 ${largura} ${altura}`);
  svg.setAttribute("aria-hidden", "true");
  if (moderna) svg.dataset.moderna = "";
  if (solto) svg.dataset.solto = "";
  const ret = (pai, classe, x, y, w, h) => {
    const r = document.createElementNS(SVG, "rect");
    for (const [nome, valor] of Object.entries({ class: classe, x, y, width: w, height: h })) r.setAttribute(nome, valor);
    pai.append(r);
  };
  ret(svg, "mini-folha", 0, 0, largura, altura);
  ret(svg, "mini-faixa", ...(guia ? [10, 10, largura - 20, 14] : [8, 6, largura - 16, 18])); // guia: margem de 10 mm
  ret(svg, "mini-titulo", largura * 0.18, guia ? 12 : 8, largura * 0.64, 6);
  ret(svg, "mini-mapa", ...mapa);
  if (mapaFinal) ret(svg, "mini-mapa", ...mapaFinal);
  for (const [x, y, w, h] of anos) {
    ret(svg, "mini-quadro", x, y, w, h);
    ret(svg, "mini-cabeca", x + w * 0.35, y + 1.5, w * 0.3, 4);
  }
  for (const [x, y, w, h] of rodapes) {
    ret(svg, "mini-quadro", x, y, w, h);
    ret(svg, "mini-linha", x + 4, y + 8, w * 0.5, 2.4);
  }
  for (const [nome, caixa] of Object.entries(quadros)) {
    if (!caixa) continue;
    const [x, y, w, h] = caixa;
    const grupo = document.createElementNS(SVG, "g");
    grupo.setAttribute("class", `mini-${nome}`);
    ret(grupo, "mini-quadro", x, y, w, h);
    ret(grupo, "mini-cabeca", x + 4, y + 4, Math.min(w * 0.5, 34), 4);
    for (let linha = y + 12, i = 0; linha + 3 < y + h - 2 && i < 6; linha += 6.5, i += 1) {
      ret(grupo, "mini-linha", x + 4, linha, (w - 8) * (i % 2 ? 0.7 : 0.9), 2.4);
    }
    svg.append(grupo);
  }
  if (encarte) ret(svg, "mini-encarte", ...encarte);
  return svg;
}

/** Folha do centro no formato do layout: orientação, rótulo do tamanho, esquema do estado vazio e o
 *  corpo da folha (mapa e quadros nas posições do modelo, as mesmas da miniatura). */
export function renderFormato(doc, layout) {
  const { nome, medida } = formatoTexto(layout);
  const folha = doc.querySelector("[data-folha]");
  folha.dataset.orientacao = nome === "A4 retrato" ? "retrato" : "paisagem";
  doc.querySelector("[data-formato]").textContent = nome;
  doc.querySelector("[data-formato-mm]").textContent = medida;
  if (folha.dataset.layout === layout.valor) return;
  folha.dataset.layout = layout.valor;
  doc.querySelector("[data-folha-vazia]").replaceChildren(miniatura(layout));
  renderPagina(doc, folha, paginaEsquema(layout));
}

const posicao = (node, { left, top, width, height }) => {
  Object.assign(node.style, { left: `${left}%`, top: `${top}%`, width: `${width}%`, height: `${height}%` });
};

/** Corpo da folha: proporção, mapa no lugar do modelo e um quadro por caixa, com o título do PDF. */
function renderPagina(doc, folha, esquema) {
  folha.toggleAttribute("data-moderna", esquema.moderna);
  folha.toggleAttribute("data-solto", esquema.solto);
  const corpo = doc.querySelector("[data-pagina-corpo]");
  corpo.style.setProperty("--proporcao", String(esquema.proporcao));
  corpo.style.setProperty("--fracao-mapa", String(esquema.fracaoMapa));
  posicao(doc.querySelector('[data-testid="preview-map"]'), esquema.mapa);
  posicao(doc.querySelector('[data-testid="preview-map-final"]'), esquema.mapaFinal ?? esquema.mapa);
  doc.querySelector("[data-quadros]").replaceChildren(...esquema.quadros.map(({ nome, titulo, caixa }) => {
    const atributos = { class: "quadro", "data-quadro": nome };
    if (nome === "autoria") atributos["aria-label"] = "Autoria: Gerado pelo GeoLume";
    if (titulo === "N") atributos["aria-label"] = "Norte";
    const quadro = el("div", atributos);
    posicao(quadro, caixa);
    quadro.append(el("span", { class: "quadro-titulo" }, titulo));
    return quadro;
  }));
}

/** Comparativo: o ano em cima de cada mapa, no nome acessível deles e as classes na legenda embaixo da folha.
 *  anos: [inicial, final] ou null fora do Comparativo; classes: [[nome, cor]]. */
export function renderComparativo(doc, anos, classes = []) {
  const [inicial, final] = ["Ano inicial", "Ano final"].map((rotulo, i) => (anos?.[i] ? `${rotulo}: ${anos[i]}` : rotulo));
  doc.querySelector('[data-testid="preview-map"]').setAttribute("aria-label", anos ? `Mapa da pré-visualização, ${inicial}` : "Mapa da pré-visualização");
  doc.querySelector('[data-testid="preview-map-final"]').setAttribute("aria-label", `Mapa da pré-visualização, ${final}`);
  for (const [nome, texto] of [["ano-inicial", inicial], ["ano-final", final]]) {
    const titulo = doc.querySelector(`[data-quadro="${nome}"] .quadro-titulo`);
    if (titulo) titulo.textContent = texto;
  }
  const lista = doc.querySelector('[data-testid="classes-legenda"]');
  lista.hidden = !classes.length;
  lista.replaceChildren(...classes.map(([nome, cor]) => {
    const item = el("li", { "data-kind": "classe" }, nome);
    item.style.setProperty("--classe", cor);
    return item;
  }));
}

/** Situação do arquivo de um ano do Comparativo ({ estado, texto } de periodoStatus). */
export function renderPeriodo(root, { estado, texto }) {
  root.dataset.estado = estado;
  const status = root.querySelector("[data-periodo-status]");
  if (status.textContent !== texto) status.textContent = texto;
}

/** Cartões de layout, uma vez: um rádio por layout, nome como rótulo e descrição acessível. */
export function renderLayoutCards(root, layouts, selecionado) {
  for (const layout of layouts) {
    const { valor, nome, descricao } = layout;
    const card = el("label", { class: "prancha-layout-card" });
    const radio = el("input", {
      type: "radio",
      name: "prancha-legenda",
      value: valor,
      "data-testid": `prancha-layout-${valor}`,
      "aria-labelledby": `prancha-layout-nome-${valor}`,
      "aria-describedby": `prancha-layout-desc-${valor}`,
    });
    radio.checked = valor === selecionado;
    const texto = el("span", { class: "modelo-texto" });
    texto.append(
      el("span", { class: "modelo-nome", id: `prancha-layout-nome-${valor}` }, nome),
      el("span", { class: "dica", id: `prancha-layout-desc-${valor}` }, descricao),
    );
    const img = el("span", { class: "modelo-img" });
    img.append(miniatura(layout));
    card.append(radio, img, texto, icone("circle-check", "modelo-marca"));
    root.append(card);
  }
}

const ICONE_DOC = { mapa: "file-down", memorial: "file-text", resultado: "braces" };
/** Estado do job: o ícone acompanha o texto (nunca só a cor). */
export const ICONE_STATUS = Object.freeze({ queued: "clock", started: "loader-circle", completed: "circle-check", failed: "circle-x" });

/** Ajuda: lista de atalhos (ATALHOS de atalhos.js), cada tecla num <kbd>. */
export function renderAtalhos(root, atalhos) {
  root.replaceChildren(...atalhos.map(({ teclas, descricao }) => {
    const dt = el("dt");
    teclas.forEach((tecla, i) => {
      if (i) dt.append(" + ");
      dt.append(el("kbd", {}, tecla));
    });
    const linha = el("div", { class: "atalho" });
    linha.append(dt, el("dd", {}, descricao));
    return linha;
  }));
}

/**
 * Barra superior e barra de status. Exportar e Memorial só valem para o job concluído que está no mapa.
 * view: { titulo, arquivo, tamanho, selo: { tom, texto }, validacao, processamento, editavel, taskId }
 */
export function renderDocumento(doc, view) {
  const q = (sel) => doc.querySelector(sel);
  q("[data-topo-titulo]").textContent = view.titulo;
  q("[data-topo-titulo]").title = view.titulo;
  q("[data-topo-arquivo]").textContent = view.arquivo || "";
  q("[data-abrir-textos]").hidden = !view.editavel;
  q("[data-topo-selo]").dataset.tom = view.selo.tom;
  q("[data-topo-selo-texto]").textContent = view.selo.texto;
  q('[data-barra="arquivo"]').textContent = view.arquivo;
  q('[data-barra="tamanho"]').textContent = view.tamanho;
  q('[data-barra="validacao"]').textContent = view.validacao;
  q('[data-barra="processamento"]').textContent = view.processamento;

  const lista = q("[data-exportar-lista]");
  const links = view.taskId ? fileLinks(view.taskId) : [];
  q('[data-testid="exportar"]').disabled = !links.length;
  if (lista.dataset.taskId !== (view.taskId ?? "")) {
    lista.dataset.taskId = view.taskId ?? ""; // só refaz ao trocar de job: um menu aberto não pisca a cada consulta
    lista.replaceChildren(...links.map(({ kind, filename, titulo, href }) => {
      const item = el("a", { class: "menu-item", href, download: filename });
      const texto = el("span");
      texto.append(el("strong", {}, titulo), el("span", { class: "dica" }, filename));
      item.append(icone(ICONE_DOC[kind]), texto);
      return item;
    }));
  }
  const memorial = q("[data-memorial]");
  const link = links.find(({ kind }) => kind === "memorial");
  if (link) {
    memorial.setAttribute("href", link.href);
    memorial.setAttribute("download", link.filename);
    memorial.removeAttribute("aria-disabled");
  } else {
    memorial.removeAttribute("href");
    memorial.removeAttribute("download");
    memorial.setAttribute("aria-disabled", "true");
  }
}

const TILES_FAILED = "Mapa-base indisponível no momento; o polígono continua visível.";

const CATALOGO_ERRO = "Camadas indisponíveis no momento. O polígono continua visível, sem mapa-base.";
const GRUPOS = [
  ["disponiveis", "disponiveis", "Disponíveis"],
  ["dependemFonte", "fonte-oficial", "Dependem de fonte oficial"],
  ["planejadas", "planejadas", "Planejadas"],
];

/** Um item do painel: mapa-base é rádio (escolha única), sobreposição é caixa de seleção.
 *  O que não está disponível fica desabilitado, com o aviso do catálogo ligado ao controle. */
function camadaItem(camada) {
  const ativavel = camadaAtivavel(camada);
  const item = el("div", {
    class: "camada-item",
    "data-testid": "camada-item",
    "data-camada-id": camada.id,
    "aria-disabled": String(!ativavel),
  });
  const input = camada.grupo === "base"
    ? el("input", { type: "radio", name: "map-base", value: camada.id })
    : el("input", { type: "checkbox", value: camada.id });
  if (camada.id === "poligono") input.dataset.testid = "polygon-toggle";
  input.disabled = !ativavel;
  const label = el("label", { class: "map-choice" });
  label.append(input, ` ${camada.nome}`);
  item.append(label);
  if (typeof camada.aviso === "string" && camada.aviso) {
    const id = `camada-aviso-${camada.id}`;
    input.setAttribute("aria-describedby", id);
    item.append(el("span", { class: "camada-aviso", id }, camada.aviso));
  }
  return item;
}

/**
 * Painel "Camadas do mapa", a cada catálogo novo (não a cada mudança do mapa, para não perder o foco).
 * catalogo: o de parseCatalogo; erro: GET /camadas falhou e o mapa está sem mapa-base.
 */
export function renderCamadasPanel(root, catalogo, { erro = false } = {}) {
  const aviso = root.querySelector('[data-testid="camadas-erro"]');
  aviso.hidden = !erro;
  aviso.textContent = erro ? CATALOGO_ERRO : "";
  const porGrupo = grupos(catalogo);
  const montarGrupo = ([chave, testid, titulo]) => {
    const grupo = el("div", {
      class: "camadas-grupo",
      role: "group",
      "data-testid": `camadas-grupo-${testid}`,
      "aria-labelledby": `camadas-grupo-${testid}-titulo`,
    });
    const itens = el("div", { class: "camadas-itens" });
    itens.append(...porGrupo[chave].map(camadaItem));
    grupo.append(el("p", { class: "camadas-grupo-titulo", id: `camadas-grupo-${testid}-titulo` }, titulo), itens);
    return grupo;
  };
  const comItens = ([chave]) => porGrupo[chave].length;
  // Disponíveis à vista; o que ainda não existe fica recolhido em "Outras camadas", sem perder o aviso.
  root.querySelector("[data-camadas-grupos]").replaceChildren(...GRUPOS.slice(0, 1).filter(comItens).map(montarGrupo));
  const outros = GRUPOS.slice(1).filter(comItens);
  root.querySelector("[data-camadas-mais]").replaceChildren(...outros.map(montarGrupo));
  root.querySelector('[data-testid="camadas-mais"]').hidden = !outros.length;
}

/**
 * Controles e legenda do mapa a partir do estado do mapView.
 * mapState: { visible, view: { base, polygon }, tilesFailed }; catalogo: o mesmo do mapView.
 */
export function renderMapTools(root, { visible, view, tilesFailed }, catalogo) {
  root.querySelector('[data-testid="map-tools"]').hidden = !visible;
  root.querySelector('[data-testid="map-info"]').hidden = !visible;

  for (const radio of root.querySelectorAll('input[name="map-base"]')) radio.checked = radio.value === view.base;
  const toggle = root.querySelector('[data-testid="polygon-toggle"]');
  if (toggle) toggle.checked = view.polygon;

  root.querySelector('[data-testid="map-legend"]').replaceChildren(
    ...legendItems(view, catalogo, { tilesFailed }).map((item) => el("li", { "data-kind": item.kind }, item.text)),
  );
  // Região viva: só reescreve quando muda, para não repetir o anúncio a cada tile.
  const status = root.querySelector('[data-testid="map-tiles-status"]');
  const base = catalogo.camadas.find((camada) => camada.id === view.base && camada.grupo === "base");
  const text = tilesFailed && camadaAtivavel(base) && base.tipo === "raster" ? TILES_FAILED : "";
  if (status.textContent !== text) status.textContent = text;
}

const ESTILOS_INDISPONIVEIS = "Estilos indisponíveis no momento; o polígono usa o estilo Padrão.";
const mm = (valor) => (Number.isFinite(valor) && valor > 0 ? `Contorno ${String(valor).replace(".", ",")} mm` : "");

/** Cartões de estilo do polígono (estilos do catálogo): rádio, amostra com as cores e a espessura, nome. */
export function renderEstiloCards(root, estilos, selecionado) {
  const cards = root.querySelector("[data-estilos-cards]");
  if (!estilos.length) {
    cards.replaceChildren(el("p", { class: "hint" }, ESTILOS_INDISPONIVEIS));
    return;
  }
  cards.replaceChildren(
    ...estilos.map((estilo) => {
      const card = el("label", { class: "estilo-card", "data-testid": "estilo-card", "data-estilo": estilo.id });
      const radio = el("input", {
        type: "radio",
        name: "prancha-estilo",
        value: estilo.id,
        "aria-labelledby": `prancha-estilo-nome-${estilo.id}`,
      });
      radio.checked = estilo.id === selecionado;
      // Cores e espessura já conferidas por parseCatalogo (#RRGGBB e inteiro positivo).
      const amostra = el("span", { class: "estilo-amostra", "aria-hidden": "true" });
      amostra.style.borderColor = estilo.contorno;
      amostra.style.borderWidth = `${estilo.espessura_px}px`;
      amostra.style.backgroundColor = estilo.preenchimento;
      const texto = el("span", { class: "estilo-texto" });
      texto.append(el("span", { class: "estilo-nome", id: `prancha-estilo-nome-${estilo.id}` }, estilo.nome));
      const descricao = mm(estilo.espessura_mm);
      if (descricao) texto.append(el("span", { class: "estilo-desc" }, descricao));
      card.append(radio, amostra, texto);
      return card;
    }),
  );
}

/** Etapa 2 (arquivo e validação): etapa = etapaArquivo(...) de model.js. */
export function renderArquivo(root, etapa) {
  root.dataset.estado = etapa.estado;
  root.querySelector('[data-testid="arquivo-status"]').textContent = etapa.texto;
}

/** Etapa 4: resumo das escolhas (resumoEnvio de prancha.js), por textContent. */
export function renderResumo(root, itens) {
  root.replaceChildren(...itens.map(({ rotulo, valor }) => {
    const linha = el("div", { class: "resumo-item" });
    linha.append(el("dt", {}, rotulo), el("dd", {}, valor));
    return linha;
  }));
}

export function renderSummary(root, counts) {
  for (const [status, count] of Object.entries(counts)) {
    const target = root.querySelector(`[data-status="${status}"] [data-count]`);
    if (target) target.textContent = String(count);
  }
}

function jobRow(job, selectedTaskId, onSelect) {
  const status = normalizeStatus(job.status);
  const row = el("tr", {
    class: "job-row",
    "data-testid": "jobs-row",
    "data-task-id": job.task_id ?? "",
    tabindex: "0",
    "aria-current": String(job.task_id === selectedTaskId),
  });

  const docs = el("td", { "data-label": "Documentos" });
  if (status === "completed" && job.task_id) {
    const wrap = el("div", { class: "row-links" });
    for (const link of fileLinks(job.task_id)) {
      wrap.append(el("a", { href: link.href, download: link.filename, "data-kind": link.kind }, link.filename));
    }
    docs.append(wrap);
  } else {
    docs.append(el("span", { class: "muted" }, "—"));
  }

  const statusCell = el("td", { "data-label": "Estado" });
  const selo = el("span", { class: "status", "data-status": status });
  if (ICONE_STATUS[status]) selo.append(icone(ICONE_STATUS[status], "status-ico"));
  selo.append(statusLabel(status));
  statusCell.append(selo);

  row.append(
    el("td", { "data-label": "Arquivo" }, job.input_filename ?? "—"),
    statusCell,
    el("td", { "data-label": "Criado em" }, formatDate(job.created_at)),
    docs,
  );

  row.addEventListener("click", (event) => {
    if (event.target.closest("a")) return; // download não troca a seleção
    onSelect(job);
  });
  row.addEventListener("keydown", (event) => {
    if (event.target !== row || (event.key !== "Enter" && event.key !== " ")) return;
    event.preventDefault();
    onSelect(job);
  });
  return row;
}

/** Reconstrói as linhas preservando o foco do teclado na mesma linha. */
export function renderJobs(tbody, jobs, selectedTaskId, onSelect) {
  const active = document.activeElement;
  const focusedId = active?.dataset?.testid === "jobs-row" ? active.dataset.taskId : undefined;
  tbody.replaceChildren(...jobs.map((job) => jobRow(job, selectedTaskId, onSelect)));
  if (focusedId) {
    const again = [...tbody.children].find((row) => row.dataset.taskId === focusedId);
    again?.focus();
  }
}

export function markSelectedRow(tbody, selectedTaskId) {
  for (const row of tbody.children) {
    if (row.dataset.taskId !== undefined) row.setAttribute("aria-current", String(row.dataset.taskId === selectedTaskId));
  }
}
