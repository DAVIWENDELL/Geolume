// Estado e ligações da tela principal (envio, pré-visualização, resultado e histórico).
import { createApi } from "./api.js";
import { ATALHOS, acaoDoAtalho } from "./atalhos.js";
import { compararCoberturas, motivoPeriodos, parseCobertura, periodoStatus } from "./cobertura.js";
import { parseGeoJsonPreview, parseMetrics } from "./geo.js";
import { CATALOGO_VAZIO, parseCatalogo } from "./layers.js";
import { createDualView, createMapView } from "./map.js";
import {
  etapaArquivo,
  formatBytes,
  isCurrent,
  isTerminal,
  mensagemErro,
  motivoProcessar,
  normalizeStatus,
  seloDocumento,
  statusLabel,
  summarize,
  validateUpload,
} from "./model.js";
import { aplicarPreferencias, lerPreferencias, salvarPreferencias, validarFoto } from "./perfil.js";
import { createPoller } from "./poller.js";
import {
  COMPARATIVO,
  LAYOUTS,
  PRANCHA_PADRAO,
  alfaFromPercent,
  coresDoEstilo,
  espessuraTexto,
  formatoTexto,
  layoutDe,
  legendaTexto,
  pranchaFields,
  pranchaTitle,
  polygonStyle,
  margensLivres,
  resumoEnvio,
  validateLogo,
  validatePrancha,
} from "./prancha.js";
import {
  marcarInvalido,
  markSelectedRow,
  renderAmostraPoligono,
  renderArquivo,
  renderAtalhos,
  renderAvatar,
  renderCamadasPanel,
  renderComparativo,
  renderDetail,
  renderDocumento,
  renderEstiloCards,
  renderHealth,
  renderJobs,
  renderLayoutCards,
  renderMapTools,
  renderMessage,
  renderPeriodo,
  renderPranchaHead,
  renderPreview,
  renderFormato,
  renderResumo,
  renderSession,
  renderSummary,
  renderUploadFile,
} from "./render.js";
import { createShell } from "./shell.js";

const JOB_INTERVAL = 2_000;
const LIST_INTERVAL = 5_000;
const HEALTH_INTERVAL = 15_000;
const MAX_INTERVAL = 15_000;

const EXPIRED = "Sua sessão expirou. Entre novamente.";

// 401 fora do login: a sessão acabou no servidor (expirou, logout em outra aba, usuário desativado).
const api = createApi(undefined, { onUnauthorized: () => state.user && signOut(EXPIRED) });
const $ = (testid) => document.querySelector(`[data-testid="${testid}"]`);
const shell = createShell();

const ui = {
  health: $("health"),
  input: $("upload-input"),
  drop: $("upload-drop"),
  file: $("upload-file"),
  message: $("upload-message"),
  submit: $("upload-submit"),
  submitTexto: document.querySelector("[data-submit-texto]"),
  fileRemove: $("upload-remove"),
  folha: document.querySelector("[data-folha]"),
  soApp: document.querySelectorAll("[data-so-app]"), // barra superior, editor e barra de status
  poligono: $("polygon-button"),
  mapaBotoes: document.querySelectorAll("[data-mapa]"),
  zoom: $("zoom-valor"),
  barraZoom: document.querySelector('[data-barra="zoom"]'),
  espessura: document.querySelector("[data-espessura]"),
  legendaTexto: document.querySelector("[data-legenda-texto]"),
  paginaTexto: document.querySelector("[data-pagina-texto]"),
  elementosTexto: document.querySelector("[data-elementos-texto]"),
  avisosJob: document.querySelectorAll("[data-aviso-job]"),
  detail: $("detail"),
  summary: $("summary"),
  jobsBody: document.querySelector("[data-jobs-body]"),
  jobsEmpty: $("jobs-empty"),
  jobsError: $("jobs-error"),
  jobsErrorText: document.querySelector("[data-jobs-error-text]"),
  jobsRetry: document.querySelector("[data-jobs-retry]"),
  refresh: $("jobs-refresh"),
  preview: $("preview"),
  app: $("app"),
  login: $("login"),
  loginForm: document.querySelector("[data-login-form]"),
  loginEmail: $("login-email"),
  loginPassword: $("login-password"),
  loginSubmit: $("login-submit"),
  loginMessage: $("login-message"),
  session: $("session"),
  logout: $("logout"),
  perfil: document.querySelector("[data-perfil]"),
  perfilBotao: $("perfil"),
  perfilMenu: $("perfil-menu"),
  perfilTrocar: $("perfil-foto-trocar"),
  perfilRemover: $("perfil-foto-remover"),
  perfilInput: $("perfil-input-foto"),
  perfilMensagem: $("perfil-mensagem"),
  perfilContraste: $("perfil-contraste"),
  perfilFoco: $("perfil-foco"),
  perfilAtalhos: $("perfil-atalhos"),
  temaAlternar: $("tema-alternar"),
  polygonFit: $("polygon-fit"),
  pranchaHead: $("prancha-head"),
  pranchaMessage: $("prancha-message"),
  pranchaLogo: $("prancha-input-logo"),
  pranchaLogoRemove: $("prancha-logo-remove"),
  pranchaReset: $("prancha-reset"),
  pranchaAlfa: $("prancha-input-alfa"),
  pranchaAlfaValor: $("prancha-alfa-valor"),
  pranchaEstilos: $("prancha-estilos"),
  camadas: $("camadas-painel"),
  arquivo: document.querySelector("[data-arquivo]"),
  resumo: $("envio-resumo"),
  envioMotivo: $("envio-motivo"),
  novaVersao: $("nova-versao"),
  rascunho: $("rascunho"),
  rascunhoOrigem: document.querySelector("[data-rascunho-origem]"),
  rascunhoModelo: $("rascunho-modelo"),
  rascunhoAviso: $("rascunho-aviso"),
  periodos: $("periodos"),
  semPreenchimento: $("sem-preenchimento"),
};

// Comparativo: ano e arquivo de cada período, dentro do painel Projeto.
const PERIODOS = ["inicial", "final"];
const PERIODO_UI = Object.fromEntries(PERIODOS.map((qual) => [qual, {
  root: document.querySelector(`[data-periodo="${qual}"]`),
  ano: $(`periodo-ano-${qual}`),
  arquivo: $(`periodo-arquivo-${qual}`),
}]));

// Campos da prancha pelo nome que a API espera.
const PRANCHA_INPUTS = {
  projeto: $("prancha-input-projeto"),
  responsavel: $("prancha-input-responsavel"),
  cor_contorno: $("prancha-input-contorno"),
  cor_preenchimento: $("prancha-input-preenchimento"),
};
// Layout: rádios montados a partir de LAYOUTS; o marcado vai como "legenda".
renderLayoutCards($("prancha-layouts"), LAYOUTS, PRANCHA_PADRAO.legenda);
const LAYOUT_RADIOS = [...document.querySelectorAll('input[name="prancha-legenda"]')];

const jobsLoadingRow = ui.jobsBody.querySelector("[data-jobs-loading]").cloneNode(true);

// Catálogo de GET /camadas, pedido só depois do login. Até chegar (ou se falhar), CATALOGO_VAZIO:
// polígono sem mapa-base e nenhum tile. Escolhas de camadas só em memória, até o logout.
let catalogo = CATALOGO_VAZIO;
const rodaDoMouse = () => matchMedia("(min-width: 1024px)").matches;
const mapaFinal = createMapView($("preview-map-final"), { onMove: (vista) => mapaPrincipal.acompanhar(vista), rodaDoMouse });
const mapaPrincipal = createMapView($("preview-map"), {
  onChange: showMapTools,
  onMove: (vista) => mapaFinal.acompanhar(vista),
  onZoom(nivel) {
    ui.zoom.textContent = nivel ?? "—";
    ui.barraZoom.textContent = nivel == null ? "" : `Zoom ${nivel}`;
  },
  // Na tela larga a página não rola, então a roda do mouse pode dar zoom; nas menores ela rola a página.
  rodaDoMouse,
});
// Um mapa só, ou os dois do Comparativo com o mesmo enquadramento.
const mapView = createDualView(mapaPrincipal, mapaFinal);
// Painéis abrem e fecham: o mapa acompanha o espaço que sobrou.
const redimensionou = new ResizeObserver(() => mapView.resize());
for (const id of ["preview-map", "preview-map-final"]) redimensionou.observe($(id));

/** Aba Camadas, legenda e botões do mapa a partir do estado do mapa. */
function showMapTools(mapState) {
  renderMapTools(ui.app, mapState, catalogo);
  for (const botao of ui.mapaBotoes) botao.disabled = !mapState.visible;
  ui.poligono.setAttribute("aria-pressed", String(mapState.view.polygon));
}

const estiloEscolhido = () => ui.pranchaEstilos.querySelector('input[name="prancha-estilo"]:checked')?.value ?? "";

/** Painel, cartões de estilo e mapa a partir do catálogo; erro = GET /camadas falhou (não 401). */
function showCatalogo(next, { erro = false } = {}) {
  catalogo = next;
  renderCamadasPanel(ui.camadas, catalogo, { erro });
  renderEstiloCards(ui.pranchaEstilos, catalogo.estilos, estiloEscolhido() || PRANCHA_PADRAO.estilo);
  mapView.setCatalogo(catalogo); // avisa showMapTools, já com o catálogo novo
  showEnvio(); // os nomes dos estilos do resumo vêm do catálogo
}

const state = {
  user: null, // { email, role } da sessão atual
  session: 0, // muda a cada saída: respostas de antes dela são descartadas
  file: null,
  sending: false,
  selectedTaskId: null,
  job: null, // último estado conhecido do job selecionado
  warning: null, // falha da última consulta do job selecionado
  jobPoller: null,
  jobsKey: null,
  preview: null, // { file, result } do arquivo selecionado, depois de lido
  previewGen: 0, // descarta leituras superadas por outro arquivo
  shapes: new Map(), // task_id -> { name, geometry, bounds } (envios desta sessão ou GET /input)
  inputs: new Map(), // task_id -> { loading } | { message, retry? } enquanto não há shape
  metrics: new Map(), // task_id -> { areaHa, perimetroM } | null
  periodos: { inicial: null, final: null }, // Comparativo: { file, result } de cada ano; result nulo enquanto lê
  coberturas: new Map(), // task_id -> { inicial, final } (parseCobertura) | { loading } | { message }
  logo: null, // { file, url } da logo escolhida; url (de objeto) só se passou na checagem
  // Nova versão de um job concluído: { gen, origem (task_id), nome, avisoArquivo, avisoLogo }. Enquanto existe, a tela
  // mostra o rascunho (arquivo e opções do formulário), não o job aberto, mesmo sem arquivo.
  rascunho: null,
  rascunhoGen: 0, // descarta cargas de um rascunho superado
};

/** O centro mostra o job aberto (e não o que está sendo editado para o próximo envio)? */
const vendoJob = () => !state.file && !state.rascunho && state.selectedTaskId != null;

showCatalogo(CATALOGO_VAZIO);

async function loadCatalogo() {
  const session = state.session;
  let corpo;
  try {
    corpo = await api.getCamadas();
  } catch (err) {
    if (session !== state.session || err.status === 401) return; // 401: onUnauthorized já levou ao login
    showCatalogo(CATALOGO_VAZIO, { erro: true });
    return;
  }
  if (session !== state.session) return;
  const parsed = parseCatalogo(corpo);
  if (!parsed || !parsed.camadas.length) showCatalogo(CATALOGO_VAZIO, { erro: true });
  else showCatalogo(parsed);
  pranchaChanged(); // estilo escolhido passa a ser conferido contra os estilos do catálogo
}

// ---- Saúde da API -------------------------------------------------------

const healthPoller = createPoller({
  interval: HEALTH_INTERVAL,
  maxInterval: MAX_INTERVAL,
  task: async () => {
    try {
      await api.health();
      renderHealth(ui.health, true);
    } catch (err) {
      renderHealth(ui.health, false);
      throw err;
    }
    return true;
  },
});

// ---- Histórico ----------------------------------------------------------

async function refreshJobs({ isStale }) {
  try {
    const jobs = await api.listJobs(20);
    if (isStale()) return false; // lista recarregada enquanto esta consulta rodava
    ui.jobsError.hidden = true;
    renderSummary(ui.summary, summarize(jobs));
    ui.jobsEmpty.hidden = jobs.length > 0;

    const key = JSON.stringify(jobs);
    if (key !== state.jobsKey) {
      state.jobsKey = key;
      renderJobs(ui.jobsBody, jobs, state.selectedTaskId, (job) => {
        selectJob(job);
        shell.mostrarCentro();
      });
    }
  } catch (err) {
    if (isStale()) return false;
    ui.jobsErrorText.textContent = `Não foi possível carregar o histórico: ${err.message}.`;
    ui.jobsError.hidden = false;
    if (state.jobsKey === null) ui.jobsBody.replaceChildren();
    throw err;
  }
  return true;
}

const listPoller = createPoller({ task: refreshJobs, interval: LIST_INTERVAL, maxInterval: MAX_INTERVAL });

function reloadJobs() {
  listPoller.stop();
  listPoller.start();
}

// ---- Job selecionado ----------------------------------------------------

function toJob(data, fallback = {}) {
  return {
    task_id: data.task_id ?? fallback.task_id,
    job_id: data.job_id ?? data.id ?? fallback.job_id,
    input_filename: data.input_filename ?? fallback.input_filename,
    status: normalizeStatus(data.status),
    erro: data.erro ?? fallback.erro,
    prancha: data.prancha !== undefined ? data.prancha : fallback.prancha ?? null,
  };
}

function pollSelected(taskId) {
  return createPoller({
    interval: JOB_INTERVAL,
    maxInterval: MAX_INTERVAL,
    task: async ({ isStale }) => {
      renderDetail(ui.detail, state.job, { loading: true, warning: state.warning });
      let data;
      try {
        data = await api.getJob(taskId);
      } catch (err) {
        if (!isStale() && isCurrent(state.selectedTaskId, taskId)) {
          state.warning = err.message;
          renderDetail(ui.detail, state.job, { warning: state.warning });
        }
        throw err;
      }
      if (isStale() || !isCurrent(state.selectedTaskId, taskId)) return false; // resposta superada
      const previous = state.job.status;
      state.warning = null;
      state.job = toJob(data, state.job);
      renderDetail(ui.detail, state.job);
      showDocumento();
      if (state.job.status !== previous) reloadJobs();
      if (state.job.status === "completed" && previous !== "completed") loadMetrics(taskId);
      return !isTerminal(state.job.status);
    },
  });
}

function selectJob(raw) {
  state.jobPoller?.stop();
  state.selectedTaskId = raw.task_id;
  state.warning = null;
  state.job = toJob(raw);
  renderDetail(ui.detail, state.job);
  markSelectedRow(ui.jobsBody, state.selectedTaskId);
  showPreview();
  loadInput(raw.task_id, state.job.input_filename);
  if (state.job.prancha?.legenda === COMPARATIVO) loadCoberturas(raw.task_id);
  if (state.job.status === "completed") loadMetrics(raw.task_id);

  state.jobPoller = isTerminal(state.job.status) ? null : pollSelected(raw.task_id);
  if (!document.hidden) state.jobPoller?.start();
}

// ---- Pré-visualização ---------------------------------------------------

const PREVIEW_IDLE = "Selecione um GeoJSON para ver o polígono no mapa.";

function drawOrNotice(shape, message) {
  if (mapView.show(shape.geometry, shape.bounds)) return message;
  return `${message} Mapa indisponível no momento; o processamento não é afetado.`;
}

/** Cabeçalho e estilo do polígono; prancha nula = padrão (jobs sem personalização e jobs antigos). */
function showPrancha(prancha, visible = true) {
  mapView.setStyle(prancha);
  const estilo = polygonStyle(prancha, catalogo.estilos); // o mesmo que o mapa acabou de aplicar
  const colors = { contorno: estilo.color, preenchimento: estilo.fillColor };
  renderAmostraPoligono(ui.preview, estilo);
  renderPranchaHead(ui.pranchaHead, $("prancha-miniatura"), visible ? { ...prancha, colors, opacity: estilo.fillOpacity } : null);
}

/** Prancha do job vinda da API: a logo só pela rota autenticada do próprio job. */
function jobPrancha(prancha) {
  if (!prancha || typeof prancha !== "object") return null;
  const logo = typeof prancha.logo === "string" && prancha.logo.startsWith("/jobs/") ? prancha.logo : null;
  return { ...prancha, logo };
}

function etapaAtual() {
  const file = state.file;
  const preview = state.preview?.file === file ? state.preview.result : null;
  return etapaArquivo({ file, check: validateUpload(file), preview });
}

/** Barra superior e barra de status: o arquivo escolhido tem prioridade; senão, o job aberto (como no mapa). */
function showDocumento() {
  const file = state.file;
  const job = vendoJob() ? state.job : null;
  ui.novaVersao.hidden = state.job?.status !== "completed";
  const selo = seloDocumento({ estado: etapaAtual().estado, status: job?.status ?? null });
  renderDocumento(document, {
    titulo: pranchaTitle(job ? job.prancha?.projeto : PRANCHA_INPUTS.projeto.value),
    arquivo: file?.name ?? job?.input_filename ?? "",
    tamanho: file ? formatBytes(file.size) : "",
    selo,
    validacao: file ? `Validação: ${selo.texto}` : "",
    processamento: state.job ? `Processamento: ${statusLabel(state.job.status)}` : "",
    editavel: !job,
    taskId: job?.status === "completed" ? job.task_id : null,
  });
  for (const aviso of ui.avisosJob) aviso.hidden = !job;
}

/** Painel Projeto e propriedades: situação do arquivo e o que vai para o mapa.pdf. */
function showEnvio() {
  const values = pranchaValues();
  renderArquivo(ui.arquivo, etapaAtual());
  ui.fileRemove.hidden = !state.file;
  renderResumo(ui.resumo, resumoEnvio(values, { estilos: catalogo.estilos, logo: Boolean(state.logo?.url) }));
  for (const campo of ["cor_contorno", "cor_preenchimento"]) {
    document.querySelector(`[data-hex="${campo}"]`).textContent = values[campo].toUpperCase();
  }
  ui.espessura.textContent = espessuraTexto(values.estilo, catalogo.estilos);
  const layout = layoutDe(values.legenda);
  const formato = formatoTexto(layout);
  ui.legendaTexto.textContent = legendaTexto(layout);
  ui.paginaTexto.textContent = `${formato.nome}, ${formato.medida}`;
  ui.elementosTexto.textContent = `Norte, escala e dados do imóvel${layout.quadros.tabela ? "; tabela de vértices" : ". Vértices só no memorial"}`;
  // A folha segue o que está na tela: o job aberto usa o layout dele; sem job, o escolhido em Modelos.
  const daFolha = vendoJob() ? layoutDe(state.job?.prancha?.legenda) : layout;
  renderFormato(document, daFolha);
  const comparativo = layout.valor === COMPARATIVO;
  ui.periodos.hidden = !comparativo;
  // O Comparativo desenha só o contorno do imóvel: cor e opacidade do preenchimento não valem nele.
  PRANCHA_INPUTS.cor_preenchimento.disabled = ui.pranchaAlfa.disabled = comparativo;
  ui.semPreenchimento.hidden = !comparativo;
  for (const qual of PERIODOS) {
    renderPeriodo(PERIODO_UI[qual].root, periodoStatus(state.periodos[qual]?.file, state.periodos[qual]?.result));
  }
  showComparativo(daFolha);
  mapView.setReserva(margensLivres(daFolha));
  renderRascunho(layout);
  showDocumento();
}

/** Coberturas, anos e classes dos dois mapas: do job aberto ou do formulário. Fora do Comparativo, um mapa só. */
function showComparativo(folha) {
  if (folha.valor !== COMPARATIVO) {
    mapView.setComparacao(null);
    renderComparativo(document, null);
    return;
  }
  const job = vendoJob();
  const dados = job
    ? state.coberturas.get(state.selectedTaskId)
    : { inicial: state.periodos.inicial?.result, final: state.periodos.final?.result };
  const comparacao = compararCoberturas(dados?.inicial, dados?.final);
  mapView.setComparacao(comparacao);
  const anos = job ? state.job?.prancha ?? {} : { ano_inicial: PERIODO_UI.inicial.ano.value.trim(), ano_final: PERIODO_UI.final.ano.value.trim() };
  renderComparativo(document, [anos.ano_inicial, anos.ano_final], comparacao.classes);
  if (!job && comparacao.message) renderPeriodo(PERIODO_UI.final.root, { estado: "alerta", texto: comparacao.message });
}

/** Faixa do rascunho: de qual arquivo é a nova versão, o modelo escolhido agora e o aviso, se houver. */
function renderRascunho(layout) {
  const rascunho = state.rascunho;
  ui.rascunho.hidden = !rascunho;
  ui.rascunhoOrigem.textContent = rascunho ? `Nova versão de ${rascunho.nome}` : "";
  ui.rascunhoModelo.textContent = rascunho ? layout.nome : "";
  const aviso = rascunho ? [rascunho.avisoArquivo, rascunho.avisoPeriodos, rascunho.avisoLogo].filter(Boolean).join(" ") : "";
  ui.rascunhoAviso.textContent = aviso;
  ui.rascunhoAviso.hidden = !aviso;
}

/** Arquivo selecionado tem prioridade; senão, o job selecionado; senão, o convite. */
function showPreview() {
  showEnvio();
  const file = state.file;
  if (file) {
    const readable = validateUpload(file).ok;
    showPrancha({ ...pranchaValues(), logo: state.logo?.url ?? null }, readable);
    const ready = state.preview?.file === file ? state.preview.result : null;
    if (!readable || !ready) {
      mapView.clear();
      return renderPreview(ui.app, { message: readable ? `Lendo ${file.name}…` : PREVIEW_IDLE });
    }
    if (!ready.ok) {
      mapView.clear();
      return renderPreview(ui.app, {
        message: `${file.name}: ${ready.message} O processamento provavelmente falhará; você ainda pode enviar para confirmar.`,
        kind: "error",
      });
    }
    return renderPreview(ui.app, { message: drawOrNotice(ready, `${file.name}: polígono pronto para processar.`) });
  }

  if (state.rascunho) {
    // Rascunho ainda sem arquivo (carregando ou original indisponível): as opções dele, sem polígono.
    showPrancha({ ...pranchaValues(), logo: state.logo?.url ?? null }, false);
    mapView.clear();
    return renderPreview(ui.app, { message: "Rascunho de nova versão: escolha o GeoJSON para ver o polígono." });
  }
  const taskId = state.selectedTaskId;
  showPrancha(jobPrancha(state.job?.prancha), taskId != null);
  if (taskId == null) {
    mapView.clear();
    return renderPreview(ui.app, { message: PREVIEW_IDLE });
  }
  const metrics = state.metrics.get(taskId) ?? null;
  const shape = state.shapes.get(taskId);
  if (shape) {
    const aviso = state.coberturas.get(taskId)?.message;
    const message = drawOrNotice(shape, `Job selecionado: ${shape.name}.${aviso ? ` ${aviso}` : ""}`);
    return renderPreview(ui.app, { message, metrics });
  }
  mapView.clear();
  const input = state.inputs.get(taskId);
  if (!input || input.loading) {
    const name = state.job?.input_filename;
    return renderPreview(ui.app, { message: name ? `Carregando a geometria de ${name}…` : "Carregando a geometria do job…", metrics });
  }
  return renderPreview(ui.app, { message: input.message, kind: "error", metrics });
}

/** Geometria original de um job do histórico; o cache por task_id impede misturar respostas. */
async function loadInput(taskId, name = "arquivo") {
  const known = state.inputs.get(taskId);
  if (state.shapes.has(taskId) || (known && !known.retry)) return;
  const session = state.session;
  state.inputs.set(taskId, { loading: true });
  try {
    const result = parseGeoJsonPreview(await api.getInput(taskId));
    if (session !== state.session) return;
    if (result.ok) {
      state.shapes.set(taskId, { name, geometry: result.geometry, bounds: result.bounds });
      state.inputs.delete(taskId);
    } else {
      state.inputs.set(taskId, { message: `${name}: ${result.message}` });
    }
  } catch (err) {
    if (session !== state.session) return;
    state.inputs.set(
      taskId,
      err.status === 404
        ? { message: "O GeoJSON original deste job não está disponível no servidor." }
        : { message: `Não foi possível carregar a geometria deste job (${err.message}). Selecione o job de novo para tentar.`, retry: true },
    );
  }
  if (isCurrent(state.selectedTaskId, taskId)) showPreview();
}

/** Coberturas dos dois anos de um job do histórico, para a prévia. */
async function loadCoberturas(taskId) {
  const conhecida = state.coberturas.get(taskId);
  if (conhecida && !conhecida.retry) return;
  const session = state.session;
  state.coberturas.set(taskId, { loading: true });
  let dados;
  try {
    const textos = await Promise.all(PERIODOS.map(async (qual) => (await api.getPeriodo(taskId, qual)).text()));
    const [inicial, final] = textos.map(parseCobertura);
    dados = { inicial, final };
  } catch (err) {
    dados = { message: "A cobertura dos dois anos não está disponível para a prévia.", retry: err.status !== 404 };
  }
  if (session !== state.session) return;
  state.coberturas.set(taskId, dados);
  if (isCurrent(state.selectedTaskId, taskId)) showPreview();
}

async function readPreview(file) {
  const gen = ++state.previewGen;
  let result;
  try {
    result = parseGeoJsonPreview(await file.text());
  } catch {
    result = { ok: false, code: "leitura", message: "Não foi possível ler o arquivo." };
  }
  if (gen !== state.previewGen || state.file !== file) return; // outro arquivo foi escolhido
  state.preview = { file, result };
  showPreview();
}

async function loadMetrics(taskId) {
  if (state.metrics.has(taskId)) return;
  const session = state.session;
  let metrics;
  try {
    metrics = parseMetrics(await api.getResult(taskId));
  } catch {
    return; // sem métricas: o painel segue sem elas e os downloads continuam no job
  }
  if (session !== state.session) return;
  state.metrics.set(taskId, metrics);
  if (isCurrent(state.selectedTaskId, taskId)) showPreview();
}

// Itens do painel são refeitos a cada catálogo: um ouvinte só, no painel.
ui.camadas.addEventListener("change", (event) => {
  const input = event.target;
  if (input.dataset.testid === "polygon-toggle") mapView.setPolygonVisible(input.checked);
  // Camada recusada (desabilitada ou desconhecida): o controle volta para a atual.
  else if (input.name === "map-base" && !mapView.setBase(input.value)) showMapTools(mapView.state);
});
$("polygon-fit").addEventListener("click", () => mapView.fit());
$("map-center").addEventListener("click", () => mapView.center());
ui.poligono.addEventListener("click", () => mapView.setPolygonVisible(!mapView.state.view.polygon));
for (const botao of document.querySelectorAll("[data-zoom]")) {
  botao.addEventListener("click", () => mapView.zoomBy(Number(botao.dataset.zoom)));
}

// ---- Prancha ------------------------------------------------------------

function pranchaValues() {
  const campos = Object.fromEntries(Object.entries(PRANCHA_INPUTS).map(([campo, input]) => [campo, input.value]));
  campos.legenda = LAYOUT_RADIOS.find((radio) => radio.checked)?.value ?? "";
  campos.estilo = estiloEscolhido();
  // Controle adulterado (fora de 0–100) vira NaN: validatePrancha recusa com a mensagem fixa.
  const alfa = alfaFromPercent(ui.pranchaAlfa.value);
  campos.alfa_preenchimento = alfa.ok ? alfa.value : Number.NaN;
  for (const qual of PERIODOS) campos[`ano_${qual}`] = PERIODO_UI[qual].ano.value;
  return campos;
}

/** Formulário e logo: { ok, values } ou { ok: false, message }. O servidor confere tudo de novo. */
function pranchaCheck() {
  const campos = validatePrancha(pranchaValues(), catalogo.estilos);
  if (!campos.ok) return campos;
  const logo = validateLogo(state.logo?.file);
  return logo.ok ? campos : logo;
}

/** Comparativo: o arquivo ou o ano que falta, em uma frase; vazio nos outros modelos e quando está tudo certo. */
function periodosPendentes() {
  if (pranchaValues().legenda !== COMPARATIVO) return "";
  const falta = motivoPeriodos(arquivosDosPeriodos(), [state.file, state.logo?.file]);
  const check = pranchaCheck();
  return falta || (!check.ok && check.field?.startsWith("ano_") ? check.message : "");
}

const arquivosDosPeriodos = () => Object.fromEntries(PERIODOS.map((qual) => [qual, state.periodos[qual]?.file ?? null]));

function updateSubmit() {
  const motivo = motivoProcessar({
    sending: state.sending, arquivoOk: validateUpload(state.file).ok, pranchaOk: pranchaCheck().ok, periodos: periodosPendentes(),
  });
  ui.submit.disabled = Boolean(motivo);
  // Durante o envio o próprio botão diz "Enviando…".
  ui.envioMotivo.textContent = state.sending ? "" : motivo || "Pronto para processar";
  ui.envioMotivo.toggleAttribute("data-pronto", !motivo);
}

/** Mensagem da prancha e o campo que a causou (aria-invalid + aria-describedby). Logo não tem `field`. */
function mostrarErroPrancha(check) {
  // Ano que falta ou está errado: a mensagem fica junto do botão Processar e o campo é marcado no painel Projeto.
  const ano = !check.ok && check.field?.startsWith("ano_");
  for (const qual of PERIODOS) {
    const { ano: input } = PERIODO_UI[qual];
    marcarInvalido(input, ano && check.field === `ano_${qual}` && input.value.trim() !== "", "envio-motivo");
  }
  renderMessage(ui.pranchaMessage, check.ok || ano ? "" : check.message);
  const campoErro = check.ok ? null : check.field ?? "logo";
  const campos = { ...PRANCHA_INPUTS, alfa_preenchimento: ui.pranchaAlfa, logo: ui.pranchaLogo };
  for (const [nome, input] of Object.entries(campos)) marcarInvalido(input, nome === campoErro, "prancha-message");
}

function pranchaChanged() {
  const check = pranchaCheck();
  ui.pranchaAlfaValor.textContent = `${ui.pranchaAlfa.value}%`;
  mostrarErroPrancha(check);
  ui.pranchaLogoRemove.hidden = !state.logo;
  updateSubmit();
  showPreview();
}

function setLogo(file) {
  if (state.logo?.url) URL.revokeObjectURL(state.logo.url);
  state.logo = file ? { file, url: validateLogo(file).ok ? URL.createObjectURL(file) : null } : null;
  if (!file) ui.pranchaLogo.value = "";
  pranchaChanged();
}

/** Arquivo de um ano do Comparativo; a leitura superada por outra escolha é descartada. */
async function setPeriodo(qual, file) {
  const atual = file ? { file, result: null } : null;
  state.periodos[qual] = atual;
  if (!file) PERIODO_UI[qual].arquivo.value = "";
  pranchaChanged();
  if (!atual || !validateUpload(file).ok) return;
  try {
    atual.result = parseCobertura(await file.text());
  } catch {
    atual.result = { ok: false, message: "Não foi possível ler o arquivo." };
  }
  if (state.periodos[qual] === atual) pranchaChanged();
}

function resetPeriodos() {
  for (const qual of PERIODOS) {
    PERIODO_UI[qual].ano.value = "";
    setPeriodo(qual, null);
  }
}

for (const qual of PERIODOS) {
  const { ano, arquivo } = PERIODO_UI[qual];
  ano.addEventListener("input", pranchaChanged);
  arquivo.addEventListener("change", () => setPeriodo(qual, arquivo.files[0] ?? null));
}

function resetPrancha() {
  for (const [campo, input] of Object.entries(PRANCHA_INPUTS)) input.value = PRANCHA_PADRAO[campo];
  for (const radio of LAYOUT_RADIOS) radio.checked = radio.value === PRANCHA_PADRAO.legenda;
  for (const radio of ui.pranchaEstilos.querySelectorAll('input[name="prancha-estilo"]')) {
    radio.checked = radio.value === PRANCHA_PADRAO.estilo;
  }
  ui.pranchaAlfa.value = String(Math.round(PRANCHA_PADRAO.alfa_preenchimento * 100));
  setLogo(null);
}

for (const input of Object.values(PRANCHA_INPUTS)) input.addEventListener("input", pranchaChanged);
for (const radio of LAYOUT_RADIOS) radio.addEventListener("change", pranchaChanged);
ui.pranchaAlfa.addEventListener("input", pranchaChanged);
// Escolher um estilo preenche as cores dele; depois, as cores podem ser editadas sem mudar a espessura.
ui.pranchaEstilos.addEventListener("change", (event) => {
  const cores = coresDoEstilo(event.target.value, catalogo.estilos);
  if (cores) {
    PRANCHA_INPUTS.cor_contorno.value = cores.cor_contorno.toLowerCase();
    PRANCHA_INPUTS.cor_preenchimento.value = cores.cor_preenchimento.toLowerCase();
  }
  pranchaChanged();
});
ui.pranchaLogo.addEventListener("change", () => setLogo(ui.pranchaLogo.files[0] ?? null));
ui.pranchaLogoRemove.addEventListener("click", () => setLogo(null));
ui.pranchaReset.addEventListener("click", resetPrancha);

/** Opções salvas de um job (prancha pública, nula = padrão) nos controles; a logo vem à parte. */
function aplicarPrancha(prancha) {
  const p = { ...PRANCHA_PADRAO };
  for (const campo of Object.keys(p)) if (prancha?.[campo] != null) p[campo] = prancha[campo];
  PRANCHA_INPUTS.projeto.value = p.projeto;
  PRANCHA_INPUTS.responsavel.value = p.responsavel;
  PRANCHA_INPUTS.cor_contorno.value = p.cor_contorno.toLowerCase();
  PRANCHA_INPUTS.cor_preenchimento.value = p.cor_preenchimento.toLowerCase();
  for (const qual of PERIODOS) PERIODO_UI[qual].ano.value = prancha?.[`ano_${qual}`] ?? "";
  for (const radio of LAYOUT_RADIOS) radio.checked = radio.value === p.legenda;
  for (const radio of ui.pranchaEstilos.querySelectorAll('input[name="prancha-estilo"]')) radio.checked = radio.value === p.estilo;
  // O controle anda de 1 em 1 %: um alfa salvo pela API com mais casas é arredondado no rascunho.
  ui.pranchaAlfa.value = String(Math.round(p.alfa_preenchimento * 100));
}

const ORIGINAL_INDISPONIVEL =
  "O GeoJSON original deste processamento não está mais disponível. As opções da prancha foram mantidas: escolha o arquivo de novo para processar.";

/**
 * Nova versão do job concluído aberto: um rascunho com o mesmo GeoJSON (pela rota autorizada do
 * próprio job, bytes intactos) e as opções salvas. Processar cria outro job; o de origem não muda.
 */
async function criarNovaVersao() {
  const job = state.job;
  if (job?.status !== "completed") return;
  const session = state.session;
  const gen = ++state.rascunhoGen;
  const prancha = jobPrancha(job.prancha);
  const nome = job.input_filename || "entrada.geojson";
  state.rascunho = { gen, origem: job.task_id, nome, avisoArquivo: "", avisoPeriodos: "", avisoLogo: "" };
  ui.input.value = "";
  state.file = null; // setFile abaixo, já com o rascunho, refaz a tela uma vez só
  aplicarPrancha(prancha);
  for (const qual of PERIODOS) setPeriodo(qual, null);
  setLogo(null);
  setFile(null);
  shell.mostrarCentro();

  const comparativo = prancha?.legenda === COMPARATIVO;
  const [entrada, logo, ...periodos] = await Promise.allSettled([
    api.getInputArquivo(job.task_id),
    prancha?.logo ? api.getLogo(job.task_id) : Promise.resolve(null),
    ...(comparativo ? PERIODOS.map((qual) => api.getPeriodo(job.task_id, qual)) : []),
  ]);
  if (session !== state.session || state.rascunho?.gen !== gen) return; // saiu ou outro rascunho começou
  if (logo.status === "fulfilled" && logo.value) setLogo(new File([logo.value], "logo.png", { type: "image/png" }));
  else if (logo.status === "rejected") state.rascunho.avisoLogo = "A logo do processamento anterior não está disponível; a nova versão sai sem logo.";
  periodos.forEach((resposta, i) => {
    const qual = PERIODOS[i];
    if (state.periodos[qual]) return; // escolheu outro arquivo enquanto carregava: ele vale
    if (resposta.status === "fulfilled") {
      setPeriodo(qual, new File([resposta.value], `ano-${prancha[`ano_${qual}`]}.geojson`, { type: "application/geo+json" }));
    } else {
      state.rascunho.avisoPeriodos = "A cobertura dos dois anos não está mais disponível: escolha os arquivos de novo.";
    }
  });
  if (state.file) {
    // Escolheu outro arquivo enquanto carregava: ele vale.
  } else if (entrada.status === "fulfilled") {
    setFile(new File([entrada.value], nome, { type: "application/geo+json" }));
  } else {
    state.rascunho.avisoArquivo = entrada.reason?.status === 404
      ? ORIGINAL_INDISPONIVEL
      : `Não foi possível carregar o GeoJSON original (${entrada.reason?.message ?? "erro"}). Escolha o arquivo de novo para processar.`;
  }
  showPreview();
}

function descartarRascunho() {
  state.rascunho = null;
  state.rascunhoGen += 1;
  resetPeriodos();
  resetPrancha();
  ui.input.value = "";
  setFile(null);
}

ui.novaVersao.addEventListener("click", criarNovaVersao);
$("rascunho-descartar").addEventListener("click", descartarRascunho);
$("prancha-logo").addEventListener("error", (event) => {
  event.target.hidden = true; // logo indisponível: o cabeçalho segue sem ela
});

// ---- Upload -------------------------------------------------------------

function setFile(file) {
  state.file = file ?? null;
  if (state.file && state.rascunho) state.rascunho.avisoArquivo = ""; // o arquivo que faltava foi escolhido
  renderUploadFile(ui.file, state.file);
  const check = validateUpload(state.file);
  if (state.file && !check.ok) renderMessage(ui.message, check.message, "error");
  else renderMessage(ui.message, "");
  marcarInvalido(ui.input, Boolean(state.file && !check.ok), "arquivo-status");
  updateSubmit();

  if (state.preview?.file !== state.file) {
    state.preview = null;
    if (state.file && check.ok) readPreview(state.file);
    else state.previewGen += 1;
  }
  showPreview();
}

/** Resultado do envio sem esconder o aviso de um arquivo inválido escolhido durante ele. */
function uploadNotice(text, kind) {
  const check = validateUpload(state.file);
  if (state.file && !check.ok) renderMessage(ui.message, `${text} ${state.file.name}: ${check.message}.`, "error");
  else renderMessage(ui.message, text, kind);
}

async function submit() {
  if (state.sending) return;
  const check = validateUpload(state.file);
  if (!check.ok) {
    renderMessage(ui.message, check.message, "error");
    return;
  }
  const prancha = pranchaCheck();
  if (!prancha.ok) {
    mostrarErroPrancha(prancha);
    return;
  }
  const fields = pranchaFields(prancha.values, catalogo.estilos);
  const logo = state.logo?.file ?? null;
  const file = state.file;
  const comparativo = prancha.values.legenda === COMPARATIVO;
  if (comparativo && periodosPendentes()) return updateSubmit();
  const periodos = comparativo ? arquivosDosPeriodos() : null;
  const cobertura = { inicial: state.periodos.inicial?.result, final: state.periodos.final?.result };
  // O seletor continua ativo durante o envio: guarda a prévia deste arquivo agora
  // e, no fim, só mexe na seleção se ela ainda for este arquivo.
  const previewOf = () => (state.preview?.file === file ? state.preview.result : null);
  const before = previewOf();
  const session = state.session;
  state.sending = true;
  ui.submit.disabled = true;
  ui.submitTexto.textContent = "Enviando…";
  renderMessage(ui.message, "");
  try {
    const queued = await api.enqueue(file, { fields, logo, periodos });
    if (session !== state.session) return; // saiu durante o envio: nada disso é do usuário atual
    state.rascunho = null; // a nova versão virou um job; o de origem segue no histórico
    state.rascunhoGen += 1;
    const sent = before ?? previewOf();
    if (sent?.ok) state.shapes.set(queued.task_id, { name: file.name, geometry: sent.geometry, bounds: sent.bounds });
    if (comparativo && cobertura.inicial && cobertura.final) state.coberturas.set(queued.task_id, cobertura);
    state.sending = false;
    if (state.file === file) {
      ui.input.value = "";
      setFile(null);
    } else {
      setFile(state.file);
    }
    uploadNotice(`${file.name} enviado. Acompanhe o andamento em Resultado.`, "ok");
    // Sem personalização o job fica com prancha nula, como no servidor.
    const enviada = fields.length || logo
      ? { ...prancha.values, logo: logo ? `/jobs/${encodeURIComponent(queued.task_id)}/logo` : null }
      : null;
    selectJob({ ...queued, input_filename: file.name, prancha: enviada });
    reloadJobs();
  } catch (err) {
    if (session !== state.session) return;
    state.sending = false;
    setFile(state.file);
    // detail de validação vem como "codigo: mensagem."; o código não ajuda quem lê.
    const motivo = mensagemErro(err.message).replace(/\.$/, "");
    uploadNotice(`Não foi possível enviar: ${motivo}.`, "error");
  } finally {
    ui.submitTexto.textContent = "Processar";
  }
}

ui.input.addEventListener("change", () => setFile(ui.input.files[0]));
ui.submit.addEventListener("click", submit);
ui.fileRemove.addEventListener("click", () => {
  ui.input.value = "";
  setFile(null);
  ui.input.focus(); // o botão some: o foco volta para o seletor
});

// Soltar o arquivo vale no painel Projeto e em cima da folha.
for (const alvo of [ui.drop, ui.folha]) {
  for (const type of ["dragenter", "dragover"]) {
    alvo.addEventListener(type, (event) => {
      event.preventDefault();
      alvo.classList.add("is-dragging");
    });
  }
  for (const type of ["dragleave", "drop"]) {
    alvo.addEventListener(type, (event) => {
      event.preventDefault();
      alvo.classList.remove("is-dragging");
    });
  }
  alvo.addEventListener("drop", (event) => event.dataTransfer.files.length && setFile(event.dataTransfer.files[0]));
}

// ---- Copiar ids ---------------------------------------------------------

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const text = $(button.dataset.copy).textContent;
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copiado";
    } catch {
      button.textContent = "Falhou ao copiar";
    }
    setTimeout(() => (button.textContent = "Copiar"), 1500);
  });
});

// ---- Sessão --------------------------------------------------------------

function start(user) {
  state.user = user;
  renderSession(ui.session, user);
  renderMessage(ui.loginMessage, "");
  ui.login.hidden = true;
  for (const el of ui.soApp) el.hidden = false;
  renderDetail(ui.detail, null);
  showPreview();
  listPoller.start();
  loadCatalogo();
}

/** Volta ao login sem deixar nada do usuário anterior na memória nem no DOM. */
function signOut(message = "", kind = "error") {
  state.user = null;
  state.session += 1;
  listPoller.stop();
  state.jobPoller?.stop();
  state.jobPoller = null;
  state.selectedTaskId = null;
  state.job = null;
  state.warning = null;
  state.jobsKey = null;
  state.sending = false;
  state.shapes.clear();
  state.inputs.clear();
  state.metrics.clear();
  state.coberturas.clear();
  state.preview = null;
  state.rascunho = null;
  state.rascunhoGen += 1;

  resetPeriodos();
  resetPrancha(); // personalização não passa para o próximo usuário
  shell.reset();
  ui.input.value = "";
  setFile(null); // descarta leitura pendente e limpa pré-visualização e mapa
  mapView.reset(); // camadas voltam ao padrão para a próxima sessão
  showCatalogo(CATALOGO_VAZIO); // o próximo login pede o catálogo de novo
  ui.submitTexto.textContent = "Processar";
  renderMessage(ui.message, "");
  renderDetail(ui.detail, null);
  ui.jobsBody.replaceChildren(jobsLoadingRow.cloneNode(true));
  renderSummary(ui.summary, summarize([]));
  ui.jobsEmpty.hidden = true;
  ui.jobsError.hidden = true;
  ui.jobsErrorText.textContent = "";

  fecharPerfil();
  ui.perfilInput.value = "";
  renderMessage(ui.perfilMensagem, "");
  renderSession(ui.session, null);
  for (const el of ui.soApp) el.hidden = true;
  ui.login.hidden = false;
  renderMessage(ui.loginMessage, message, message ? kind : undefined);
}

/** E-mail e senha recusados: os dois ficam inválidos e ligados à mensagem (o servidor não diz qual errou). */
function marcarLogin(invalido) {
  for (const campo of [ui.loginEmail, ui.loginPassword]) marcarInvalido(campo, invalido, "login-message");
}

ui.loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (ui.loginSubmit.disabled) return;
  ui.loginSubmit.disabled = true;
  renderMessage(ui.loginMessage, "");
  marcarLogin(false);
  try {
    const user = await api.login(ui.loginEmail.value, ui.loginPassword.value);
    ui.loginPassword.value = "";
    start(user);
  } catch (err) {
    ui.loginPassword.value = "";
    renderMessage(ui.loginMessage, err.status === 401 ? err.message : `Não foi possível entrar: ${err.message}.`, "error");
    marcarLogin(err.status === 401); // falha de rede não é culpa dos campos
  } finally {
    ui.loginSubmit.disabled = false;
  }
});

ui.logout.addEventListener("click", async () => {
  ui.logout.disabled = true;
  let message = "Você saiu.";
  let kind = "ok";
  try {
    await api.logout();
  } catch (err) {
    if (err.status !== 401) {
      message = `Você saiu desta tela, mas o servidor não confirmou o encerramento da sessão (${err.message}).`;
      kind = "error";
    }
  } finally {
    ui.logout.disabled = false;
  }
  signOut(message, kind);
});

// ---- Perfil: foto e acessibilidade --------------------------------------
// Preferências de acessibilidade só neste navegador; a foto fica na conta (servidor).

let armazenamento = null;
try {
  armazenamento = window.localStorage;
} catch {
  armazenamento = null; // dados do site bloqueados: as preferências valem até recarregar
}
let preferencias = lerPreferencias(armazenamento);
const TEXTO_RADIOS = [...document.querySelectorAll('input[name="perfil-texto"]')];
const TEMA_RADIOS = [...document.querySelectorAll('input[name="perfil-tema"]')];

function mostrarPreferencias() {
  aplicarPreferencias(document.documentElement, preferencias);
  for (const radio of TEXTO_RADIOS) radio.checked = radio.value === preferencias.texto;
  for (const radio of TEMA_RADIOS) radio.checked = radio.value === preferencias.tema;
  ui.perfilContraste.checked = preferencias.contraste;
  ui.perfilFoco.checked = preferencias.foco;
  ui.perfilAtalhos.checked = preferencias.atalhos;
  // aria-keyshortcuts só anuncia o que funciona: some com os atalhos desligados.
  for (const el of document.querySelectorAll("[data-atalho]")) {
    const atalho = ATALHOS.find((a) => a.acao === el.dataset.atalho);
    if (preferencias.atalhos && atalho) el.setAttribute("aria-keyshortcuts", atalho.aria);
    else el.removeAttribute("aria-keyshortcuts");
  }
  ui.temaAlternar.setAttribute("aria-pressed", String(temaEscuroAgora()));
}

const SISTEMA_ESCURO = matchMedia("(prefers-color-scheme: dark)");
/** O que está na tela: Automático segue o sistema. */
const temaEscuroAgora = () => preferencias.tema === "escuro" || (preferencias.tema === "auto" && SISTEMA_ESCURO.matches);
SISTEMA_ESCURO.addEventListener("change", () => ui.temaAlternar.setAttribute("aria-pressed", String(temaEscuroAgora())));

function mudarPreferencia(mudanca) {
  preferencias = { ...preferencias, ...mudanca };
  salvarPreferencias(armazenamento, preferencias);
  mostrarPreferencias();
}

function abrirPerfil() {
  ui.perfilMenu.hidden = false;
  ui.perfilBotao.setAttribute("aria-expanded", "true");
  ui.perfilTrocar.focus();
}

function fecharPerfil({ devolverFoco = false } = {}) {
  if (ui.perfilMenu.hidden) return;
  ui.perfilMenu.hidden = true;
  ui.perfilBotao.setAttribute("aria-expanded", "false");
  if (devolverFoco) ui.perfilBotao.focus();
}

function perfilOcupado(ocupado) {
  ui.perfilTrocar.disabled = ocupado;
  ui.perfilRemover.disabled = ocupado;
}

ui.perfilBotao.addEventListener("click", () => (ui.perfilMenu.hidden ? abrirPerfil() : fecharPerfil()));
ui.perfil.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !ui.perfilMenu.hidden) {
    event.stopPropagation();
    fecharPerfil({ devolverFoco: true });
  }
});
// Fecha ao clicar fora ou quando o foco sai do menu (o seletor de arquivo do sistema não conta).
document.addEventListener("pointerdown", (event) => {
  if (!ui.perfil.contains(event.target)) fecharPerfil();
});
ui.perfil.addEventListener("focusout", (event) => {
  if (event.relatedTarget && !ui.perfil.contains(event.relatedTarget)) fecharPerfil();
});

for (const radio of TEXTO_RADIOS) {
  radio.addEventListener("change", () => radio.checked && mudarPreferencia({ texto: radio.value }));
}
for (const radio of TEMA_RADIOS) {
  radio.addEventListener("change", () => radio.checked && mudarPreferencia({ tema: radio.value }));
}
ui.perfilContraste.addEventListener("change", () => mudarPreferencia({ contraste: ui.perfilContraste.checked }));
ui.perfilFoco.addEventListener("change", () => mudarPreferencia({ foco: ui.perfilFoco.checked }));
ui.perfilAtalhos.addEventListener("change", () => mudarPreferencia({ atalhos: ui.perfilAtalhos.checked }));
// Um clique troca entre claro e escuro fixos (sai do Automático, se estava nele).
ui.temaAlternar.addEventListener("click", () => mudarPreferencia({ tema: temaEscuroAgora() ? "claro" : "escuro" }));

// ---- Atalhos de teclado ---------------------------------------------------

renderAtalhos($("atalhos-lista"), ATALHOS);

/** Painel aberto pelo teclado: o foco vai para o título dele, para o próximo Tab seguir dali. */
function abrirPainelPeloTeclado(id) {
  shell.ir(id);
  const titulo = document.querySelector(`[data-painel="${id}"] h2`);
  if (!titulo) return;
  titulo.tabIndex = -1;
  titulo.focus();
}

const ACOES = {
  processar: () => !ui.submit.disabled && ui.submit.click(),
  projeto: () => abrirPainelPeloTeclado("projeto"),
  modelos: () => abrirPainelPeloTeclado("modelos"),
  historico: () => abrirPainelPeloTeclado("historico"),
  ajuda: () => abrirPainelPeloTeclado("ajuda"),
  enquadrar: () => !ui.polygonFit.disabled && ui.polygonFit.click(),
  previa: () => document.querySelector("[data-foco]").click(),
};

document.addEventListener("keydown", (event) => {
  // Sem sessão, com os atalhos desligados ou com o menu do perfil aberto, as teclas são só teclas.
  if (event.defaultPrevented || !state.user || !preferencias.atalhos || !ui.perfilMenu.hidden) return;
  const acao = acaoDoAtalho(event);
  if (!acao) return;
  event.preventDefault();
  ACOES[acao]();
});

ui.perfilTrocar.addEventListener("click", () => ui.perfilInput.click());
ui.perfilInput.addEventListener("change", async () => {
  const foto = ui.perfilInput.files?.[0];
  ui.perfilInput.value = "";
  if (!foto) return;
  const erro = validarFoto(foto);
  if (erro) {
    renderMessage(ui.perfilMensagem, erro, "error");
    return;
  }
  const session = state.session;
  perfilOcupado(true);
  renderMessage(ui.perfilMensagem, "Enviando a foto…");
  try {
    const { avatar } = await api.enviarAvatar(foto);
    if (session !== state.session) return;
    state.user = { ...state.user, avatar };
    renderAvatar(ui.session, avatar);
    renderMessage(ui.perfilMensagem, "Foto atualizada.", "ok");
  } catch (err) {
    if (session !== state.session || err.status === 401) return; // 401: onUnauthorized já levou ao login
    renderMessage(ui.perfilMensagem, `Não foi possível trocar a foto: ${mensagemErro(err.message)}`, "error");
  } finally {
    perfilOcupado(false);
  }
});

ui.perfilRemover.addEventListener("click", async () => {
  const session = state.session;
  perfilOcupado(true);
  try {
    await api.removerAvatar();
    if (session !== state.session) return;
    state.user = { ...state.user, avatar: null };
    renderAvatar(ui.session, null);
    renderMessage(ui.perfilMensagem, "Foto removida.", "ok");
    perfilOcupado(false);
    ui.perfilTrocar.focus(); // o botão "Remover" sumiu; o foco não pode ficar no vazio
  } catch (err) {
    if (session !== state.session || err.status === 401) return;
    renderMessage(ui.perfilMensagem, `Não foi possível remover a foto: ${mensagemErro(err.message)}`, "error");
  } finally {
    perfilOcupado(false);
  }
});

mostrarPreferencias();

// ---- Ciclo de vida ------------------------------------------------------

ui.refresh.addEventListener("click", reloadJobs);
ui.jobsRetry.addEventListener("click", reloadJobs);

document.addEventListener("visibilitychange", () => {
  const pollers = [healthPoller, state.user && listPoller, state.jobPoller].filter(Boolean);
  if (document.hidden) pollers.forEach((p) => p.stop());
  else pollers.forEach((p) => p.start());
});

renderDetail(ui.detail, null);
showPreview();
healthPoller.start();
api.me().then(start, (err) => signOut(err.status === 401 ? "" : `Não foi possível verificar a sessão: ${err.message}.`));
