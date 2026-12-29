// Comparativo de dois anos: leitura da cobertura classificada, cores das classes e o que falta para enviar.
// Regras espelhadas de geolume_worker/cobertura.py e periodo.py; sem DOM nem rede. O worker confere tudo de novo.
import { crsAceito } from "./geo.js";
import { formatBytes, validateUpload } from "./model.js";

export const CLASSES_MAX = 10;
const CLASSE_TEXTO_MAX = 60;
const MAX_FEICOES = 2000;
const MAX_VERTICES = 50_000;
// Limite do envio inteiro na API, com folga para os cabeçalhos do formulário.
const ENVIO_MAX_BYTES = 12 * 1024 * 1024 - 64 * 1024;
const CONTROLE = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u;

// Cores próximas das usadas pelo MapBiomas para as classes de mesmo nome; não é a paleta oficial.
const CORES_CONHECIDAS = new Map([
  ["formacao florestal", "#1F8D49"],
  ["formacao savanica", "#7DC975"],
  ["floresta alagavel", "#007785"],
  ["campo alagado", "#519799"],
  ["formacao campestre", "#D6BC74"],
  ["pastagem", "#EDDE8E"],
  ["agricultura", "#E974ED"],
  ["silvicultura", "#7A5900"],
  ["area urbanizada", "#D4271E"],
  ["agua", "#2532E4"],
]);
const CORES_RESERVA = [
  "#8C6BB1", "#F28E2B", "#4E79A7", "#9C755F", "#FF9DA7", "#BAB0AC", "#B6992D", "#D37295", "#79706E", "#A0CBE8",
];

/** Maiúsculas, acentos e espaços repetidos não criam outra classe. */
const chaveDaClasse = (nome) => nome.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim().split(/\s+/).join(" ");

function classesUnicas(nomes) {
  const unicas = new Map();
  for (const nome of nomes) if (!unicas.has(chaveDaClasse(nome))) unicas.set(chaveDaClasse(nome), nome);
  return unicas;
}

/** [[nome, cor]] das classes dos dois anos, na ordem em que aparecem; vale a primeira grafia. */
export function legendaUnificada(inicial, final) {
  let reserva = 0;
  return [...classesUnicas([...inicial, ...final])].map(([chave, nome]) =>
    [nome, CORES_CONHECIDAS.get(chave) ?? CORES_RESERVA[reserva++ % CORES_RESERVA.length]]);
}

class CoberturaError extends Error {}
const fail = (message) => {
  throw new CoberturaError(message);
};

function classeDe(propriedades) {
  const [, valor] = Object.entries(propriedades ?? {}).find(([k]) => k.trim().toLowerCase() === "classe") ?? [];
  if (valor == null || (typeof valor === "string" && !valor.trim())) fail('informe a classe na propriedade "classe".');
  if (typeof valor !== "string") fail("a classe deve ser texto.");
  const classe = valor.trim();
  if ([...classe].length > CLASSE_TEXTO_MAX || CONTROLE.test(classe)) {
    fail(`a classe deve ter até ${CLASSE_TEXTO_MAX} caracteres, sem quebras de linha nem caracteres de controle.`);
  }
  return classe;
}

const INVALIDO = "o polígono é inválido (ex.: anel aberto ou autointerseção).";

/** Confere a forma das coordenadas e conta os vértices; a autointerseção só o worker verifica. */
function verticesDe(geometry) {
  if (!["Polygon", "MultiPolygon"].includes(geometry?.type)) fail("a geometria precisa ser um polígono.");
  const partes = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates;
  if (!Array.isArray(partes) || !partes.length) fail(INVALIDO);
  let total = 0;
  for (const parte of partes) {
    if (!Array.isArray(parte) || !parte.length) fail(INVALIDO);
    for (const anel of parte) {
      if (!Array.isArray(anel) || anel.length < 4) fail(INVALIDO);
      for (const p of anel) {
        if (!Array.isArray(p) || !Number.isFinite(p[0]) || !Number.isFinite(p[1]) || Math.abs(p[0]) > 180 || Math.abs(p[1]) > 90) {
          fail("as coordenadas precisam ser números (longitude, latitude).");
        }
      }
      const [a, b] = [anel[0], anel.at(-1)];
      if (a[0] !== b[0] || a[1] !== b[1]) fail(INVALIDO);
      total += anel.length - 1;
    }
  }
  return total;
}

/** Texto do GeoJSON de um ano: { ok: true, feicoes: [{ classe, geometry }] } ou { ok: false, message }. */
export function parseCobertura(texto) {
  let onde = "";
  try {
    let dados;
    try {
      dados = JSON.parse(texto);
    } catch {
      fail("O arquivo não é um GeoJSON válido.");
    }
    if (dados?.type !== "FeatureCollection") fail("O arquivo precisa ser um GeoJSON do tipo FeatureCollection.");
    if (!Array.isArray(dados.features) || !dados.features.length) fail("O GeoJSON não contém feições.");
    if (dados.features.length > MAX_FEICOES) fail(`O arquivo tem mais de ${MAX_FEICOES} feições.`);
    if (!crsAceito(dados)) fail("O sistema de coordenadas não é suportado; use EPSG:4326 ou EPSG:4674.");
    let vertices = 0;
    const feicoes = dados.features.map((item, i) => {
      onde = `Feição ${i + 1}: `;
      const classe = classeDe(item?.properties);
      vertices += verticesDe(item?.geometry);
      return { classe, geometry: { type: item.geometry.type, coordinates: item.geometry.coordinates } };
    });
    onde = "";
    if (vertices > MAX_VERTICES) fail(`O arquivo excede ${MAX_VERTICES} vértices.`);
    return { ok: true, feicoes };
  } catch (err) {
    if (err instanceof CoberturaError) return { ok: false, message: `${onde}${err.message}` };
    throw err;
  }
}

/**
 * O que os dois mapas da prévia desenham, a partir dos resultados de parseCobertura (null: ainda não há).
 * { classes: [[nome, cor]], inicial, final: [{ classe, cor, geometry }], message }.
 */
export function compararCoberturas(inicial, final) {
  const [a, b] = [inicial, final].map((r) => (r?.ok ? r.feicoes : []));
  const classes = legendaUnificada(a.map((f) => f.classe), b.map((f) => f.classe));
  if (classes.length > CLASSES_MAX) {
    const message = `Os dois anos somam ${classes.length} classes; o comparativo aceita até ${CLASSES_MAX}.`;
    return { classes: [], inicial: [], final: [], message };
  }
  const cores = new Map(classes.map(([nome, cor]) => [chaveDaClasse(nome), cor]));
  const pintar = (feicoes) => feicoes.map((f) => ({ ...f, cor: cores.get(chaveDaClasse(f.classe)) }));
  return { classes, inicial: pintar(a), final: pintar(b), message: "" };
}

/** Por que os períodos ainda não podem ser enviados; vazio quando podem. outros: os demais arquivos do envio. */
export function motivoPeriodos({ inicial, final }, outros = []) {
  for (const [arquivo, ano] of [[inicial, "ano inicial"], [final, "ano final"]]) {
    if (!arquivo) return `No painel Projeto, escolha o GeoJSON do ${ano}.`;
    const check = validateUpload(arquivo);
    if (!check.ok) return `Arquivo do ${ano}: ${check.message}.`;
  }
  const total = [inicial, final, ...outros].reduce((soma, f) => soma + (f?.size ?? 0), 0);
  return total > ENVIO_MAX_BYTES ? `Os arquivos somam ${formatBytes(total)}; o envio inteiro aceita até 12 MB.` : "";
}

/** Situação do arquivo de um ano: { estado, texto }; resultado: null enquanto lê. */
export function periodoStatus(arquivo, resultado) {
  if (!arquivo) return { estado: "vazio", texto: "Nenhum arquivo escolhido." };
  const check = validateUpload(arquivo);
  if (!check.ok) return { estado: "invalido", texto: `${arquivo.name}: ${check.message}.` };
  if (!resultado) return { estado: "lendo", texto: `${arquivo.name}: conferindo…` };
  if (!resultado.ok) return { estado: "alerta", texto: `${arquivo.name}: ${resultado.message}` };
  const areas = resultado.feicoes.length;
  const classes = classesUnicas(resultado.feicoes.map((f) => f.classe)).size;
  return {
    estado: "valido",
    texto: `${arquivo.name}: ${areas} ${areas === 1 ? "área" : "áreas"}, ${classes} ${classes === 1 ? "classe" : "classes"}.`,
  };
}
