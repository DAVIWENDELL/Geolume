// Personalização da prancha (mapa.pdf): regras espelhadas de geolume_worker/prancha.py.
// Sem DOM nem rede. A API revalida tudo; isto só evita um envio que ela recusaria.

export const TEXTO_MAX = 100;
export const LOGO_MAX_BYTES = 2 * 1024 * 1024;
const TITULO_PADRAO = "GeoLume — Mapa de Localização";
const SUFIXO_TITULO = " — Mapa de Localização";
const LOGO_TIPOS = ["image/png", "image/jpeg"];
// Os três modelos originais espelham as caixas efetivamente exportadas por layout.py.
const ORIGINAL = {
  pagina: [297, 210], mapa: [10, 25, 200, 122], moderna: false, solto: true,
  quadros: {
    norte: [215, 24.46, 75, 39.08],
    dados: [215, 66.5, 75, 72.03],
    escala: [215, 147.46, 75, 22.24],
    tabela: [8.5, 151.5, 104.89, 53],
    coordenadas: [118.5, 176.83, 87.57, 27.67],
    autoria: [218, 194, 37.79, 8],
  },
};
const original = (legenda) => ({ ...ORIGINAL, quadros: { ...ORIGINAL.quadros, legenda } });
export const LAYOUTS = Object.freeze(
  [
    { valor: "nenhuma", nome: "Padrão", descricao: "Mapa, dados do imóvel, norte, escala e tabela de vértices.", ...original(null) },
    { valor: "lateral", nome: "Legenda lateral", descricao: "Legenda na coluna direita, abaixo da escala.", ...original([215, 171.7, 75, 15]) },
    { valor: "inferior", nome: "Legenda inferior", descricao: "Legenda abaixo do mapa, ao lado da tabela.", ...original([118.5, 153.5, 87.57, 15]) },
    {
      valor: "quadros", nome: "Quadros à direita", descricao: "Mapa à esquerda; encarte com norte, legenda e metadados na lateral.",
      pagina: [297, 210], mapa: [10, 27, 194, 173], moderna: false, guia: 2,
      quadros: { imovel: null, tecnico: [207, 139, 80, 61], legenda: [207, 86, 80, 50], orientacao: null, tabela: null },
      encarte: [207, 27, 80, 56],
      titulos: { tecnico: "Escala e metadados", encarte: "Encarte e norte" },
    },
    {
      valor: "largo", nome: "Mapa largo", descricao: "Mapa de ponta a ponta e quadros embaixo.",
      pagina: [297, 210], mapa: [8, 25, 281, 118], moderna: false,
      quadros: { imovel: [8, 146, 58, 56], tecnico: [69, 146, 58, 33], legenda: [69, 182, 58, 20], orientacao: [130, 146, 48, 56], tabela: [181, 146, 108, 56] },
    },
    {
      valor: "aberto", nome: "Compacto", descricao: "Mapa ocupa quase toda a folha, com módulos sobrepostos nos cantos.",
      pagina: [297, 210], mapa: [10, 27, 277, 173], moderna: false, guia: 4,
      quadros: { imovel: null, tecnico: [16, 142, 84, 52], legenda: [203, 159, 78, 35], orientacao: null, tabela: null },
      encarte: [203, 33, 78, 50],
      titulos: { tecnico: "Metadados técnicos", legenda: "Legenda e escala", encarte: "Encarte e norte" },
    },
    {
      valor: "retrato", nome: "Mapa alto", descricao: "Mapa superior e rodapé dividido em três colunas.",
      pagina: [210, 297], mapa: [10, 27, 190, 202], moderna: false, guia: 1,
      quadros: { imovel: null, tecnico: [74.5, 232, 61, 55], legenda: [10, 232, 61, 55], orientacao: [16, 201, 22, 22], tabela: null },
      encarte: [139, 232, 61, 55],
      // O norte fica sobre o mapa, num quadro de 22 mm sem título no PDF: na prévia só cabe a letra.
      titulos: { tecnico: "Escala e metadados", orientacao: "N" },
    },
    {
      valor: "moderno", nome: "Moderno", descricao: "Faixa verde no título e quadros coloridos à esquerda.",
      pagina: [297, 210], mapa: [84, 28, 205, 174], moderna: true,
      quadros: { imovel: [8, 28, 72, 40], tecnico: [8, 71, 72, 28], legenda: [8, 102, 72, 18], orientacao: [8, 123, 72, 30], tabela: [8, 156, 72, 46] },
    },
    {
      valor: "comparativo", nome: "Comparativo de dois anos", descricao: "Dois mapas na mesma escala, um por ano, e legenda única. Pede dois arquivos a mais.",
      pagina: [297, 210], mapa: [10, 34, 95.5, 148], mapaFinal: [108.5, 34, 95.5, 148], moderna: false, guia: 3,
      quadros: { imovel: null, tecnico: [207, 145, 80, 55], legenda: [207, 80, 80, 62], orientacao: null, tabela: null },
      encarte: [207, 27, 80, 50],
      anos: [[10, 27, 95.5, 7], [108.5, 27, 95.5, 7]], // faixa com o ano, em cima de cada mapa
      rodapes: [[10, 182, 95.5, 18], [108.5, 182, 95.5, 18]], // escala e norte de cada mapa
      titulos: { tecnico: "Metadados técnicos", legenda: "Legenda dos dois anos", encarte: "Encarte de localização" },
    },
  ].map(Object.freeze),
);

/** Títulos dos quadros como saem no mapa.pdf das molduras. */
export const QUADRO_TITULOS = Object.freeze({
  imovel: "Dados do imóvel", tecnico: "Dados técnicos", dados: "Dados do imóvel", norte: "Norte", escala: "Escala",
  legenda: "Legenda", orientacao: "Norte e escala", tabela: "Tabela de vértices",
  coordenadas: "Coordenadas e fonte", autoria: "GL", encarte: "Encarte regional",
});
// Faixa da folha abaixo do cabeçalho (título, responsável e logo ficam acima de y = 24 mm em todos os layouts).
const CORPO_TOPO = 24;
const MARGEM_INFERIOR = 5;

/**
 * Esquema da folha para a prévia central, com as mesmas medidas das miniaturas (LAYOUTS):
 * o corpo vai de y = 24 mm até a margem de baixo, e cada caixa vira { left, top, width, height } em %.
 * proporcao: largura/altura do corpo; fracaoMapa: altura do mapa sobre a do corpo.
 */
export function paginaEsquema({ valor, pagina: [largura, altura], mapa, quadros: configurados, encarte, titulos = {}, moderna = false, solto = false, mapaFinal = null, anos, rodapes }) {
  const alturaCorpo = altura - MARGEM_INFERIOR - CORPO_TOPO;
  const pct = (v) => Math.round(v * 1e4) / 100;
  const caixa = ([x, y, w, h]) => ({
    left: pct(x / largura), top: pct((y - CORPO_TOPO) / alturaCorpo), width: pct(w / largura), height: pct(h / alturaCorpo),
  });
  const quadros = Object.entries(configurados).filter(([, c]) => c)
    .map(([nome, c]) => ({
      nome,
      titulo: titulos[nome] ?? QUADRO_TITULOS[nome],
      caixa: caixa(c),
    }));
  if (encarte) quadros.push({ nome: "encarte", titulo: titulos.encarte ?? QUADRO_TITULOS.encarte, caixa: caixa(encarte) });
  for (const [prefixo, caixas, nomes] of [["ano", anos, ["Ano inicial", "Ano final"]], ["rodape", rodapes, ["Escala e norte", "Escala e norte"]]]) {
    caixas?.forEach((c, i) => quadros.push({ nome: `${prefixo}-${["inicial", "final"][i]}`, titulo: nomes[i], caixa: caixa(c) }));
  }
  return {
    proporcao: largura / alturaCorpo,
    fracaoMapa: mapa[3] / alturaCorpo,
    mapa: caixa(mapa),
    mapaFinal: mapaFinal && caixa(mapaFinal),
    quadros,
    moderna,
    solto,
  };
}

/**
 * Margens do mapa (frações 0–1) até o maior retângulo sem quadros opacos em cima: { cima, direita, baixo, esquerda }.
 * null quando nenhum quadro fica sobre o mapa. No Compacto os módulos ficam em três cantos; no Mapa alto, o norte em um.
 */
export function margensLivres({ mapa: [mx, my, mw, mh], quadros, encarte }) {
  const sobre = [...Object.values(quadros), encarte]
    .filter((c) => c && c[0] < mx + mw && mx < c[0] + c[2] && c[1] < my + mh && my < c[1] + c[3]);
  if (!sobre.length) return null;
  const xs = [mx, mx + mw, ...sobre.flatMap(([x, , w]) => [x, x + w])];
  const ys = [my, my + mh, ...sobre.flatMap(([, y, , h]) => [y, y + h])];
  let melhor = null;
  for (const x0 of xs) for (const x1 of xs) for (const y0 of ys) for (const y1 of ys) {
    if (x1 <= x0 || y1 <= y0) continue;
    if (sobre.some(([x, y, w, h]) => x < x1 && x0 < x + w && y < y1 && y0 < y + h)) continue;
    const area = (x1 - x0) * (y1 - y0);
    if (!melhor || area > melhor.area) melhor = { area, x0, x1, y0, y1 };
  }
  const { x0, x1, y0, y1 } = melhor;
  return { cima: (y0 - my) / mh, direita: (mx + mw - x1) / mw, baixo: (my + mh - y1) / mh, esquerda: (x0 - mx) / mw };
}

/** Layout pelo valor; desconhecido ou ausente (jobs antigos) é o Padrão. */
export const layoutDe = (valor) => LAYOUTS.find((layout) => layout.valor === valor) ?? LAYOUTS[0];
/** "A4 retrato" ou "A4 paisagem" e a medida da folha. */
export function formatoTexto({ pagina: [largura, altura] }) {
  return { nome: largura < altura ? "A4 retrato" : "A4 paisagem", medida: `${largura} × ${altura} mm` };
}
/** Onde a legenda sai no PDF, em texto. */
export function legendaTexto({ valor, quadros }) {
  if (!quadros.legenda) return "Sem legenda";
  return { lateral: "Na coluna direita", inferior: "Abaixo do mapa" }[valor] ?? "Em quadro próprio";
}
const LEGENDAS = LAYOUTS.map((layout) => layout.valor);
/** Modelo com um arquivo de cobertura e um ano para cada período. */
export const COMPARATIVO = "comparativo";
const [ANO_MIN, ANO_MAX] = [1900, 2100];
const COR = /^#[0-9A-Fa-f]{6}$/;
// Controles (categoria Cc) e controles bidirecionais, recusados também no servidor.
const CONTROLE = /[\u0000-\u001f\u007f-\u009f‪-‮⁦-⁩]/;

export const PRANCHA_PADRAO = Object.freeze({
  projeto: "",
  responsavel: "",
  cor_contorno: "#C80000",
  cor_preenchimento: "#FFC800",
  legenda: "nenhuma",
  estilo: "padrao",
  alfa_preenchimento: 0.35,
});

// Alfa do preenchimento: mesmas regras de validar_alfa (camadas.py), conferidas pela tabela
// worker/tests/fixtures/alfa_casos.json. Só dígitos ASCII com ponto; só espaço ASCII é aparado.
const ALFA_TEXTO = /^(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$/;
const ESPACOS = /^[ \t\n\r\f\v]+|[ \t\n\r\f\v]+$/g;
const ALFA_INVALIDO = "Opacidade do preenchimento deve estar entre 0 e 1.";
const ESTILO_INVALIDO = "Estilo do polígono inválido.";
// Sem catálogo, o polígono ainda é desenhado: estilo padrão com a espessura dele (3 px).
const ESPESSURA_PADRAO_PX = 3;

const ROTULOS = { projeto: "Nome do projeto", responsavel: "Responsável técnico" };

export function pranchaTitle(projeto) {
  let nome = String(projeto ?? "").trim().replace(/\s+/g, " ");
  if (!nome) nome = TITULO_PADRAO;
  if (nome.toLocaleLowerCase("pt-BR").endsWith(SUFIXO_TITULO.toLocaleLowerCase("pt-BR"))) {
    nome = nome.slice(0, -SUFIXO_TITULO.length).trim();
  }
  if (nome.toLocaleLowerCase("pt-BR") === "mapa de localização") return "MAPA DE LOCALIZAÇÃO";
  return `${nome || "GeoLume"}${SUFIXO_TITULO}`.toLocaleUpperCase("pt-BR");
}

export function responsavelLine(responsavel) {
  const nome = String(responsavel ?? "").trim();
  return nome ? `Responsável técnico: ${nome}` : "";
}

const erro = (field, message) => ({ ok: false, field, message });

/** Alfa em [0, 1]; ausente ou vazio é o padrão. Inválido é recusado, nunca corrigido. */
export function validateAlfa(valor) {
  if (valor === null || valor === undefined) return { ok: true, value: PRANCHA_PADRAO.alfa_preenchimento };
  let numero;
  if (typeof valor === "string") {
    const texto = valor.replace(ESPACOS, "");
    if (texto === "") return { ok: true, value: PRANCHA_PADRAO.alfa_preenchimento };
    if (!ALFA_TEXTO.test(texto)) return { ok: false, message: ALFA_INVALIDO };
    numero = Number(texto);
  } else if (typeof valor === "number") {
    numero = valor;
  } else {
    return { ok: false, message: ALFA_INVALIDO };
  }
  if (!Number.isFinite(numero) || numero < 0 || numero > 1) return { ok: false, message: ALFA_INVALIDO };
  return { ok: true, value: numero };
}

/** Controle deslizante (inteiro 0–100) como alfa 0–1. */
export function alfaFromPercent(percent) {
  const texto = typeof percent === "number" ? String(percent) : typeof percent === "string" ? percent : "";
  if (!/^[0-9]{1,3}$/.test(texto) || Number(texto) > 100) return { ok: false, message: ALFA_INVALIDO };
  return { ok: true, value: Number(texto) / 100 };
}

/** Alfa em 0–255, igual ao do mapa.pdf; o Leaflet usa alfa8 / 255. */
export function alfa8(alfa) {
  return Math.floor(alfa * 255 + 0.5);
}

function estiloDoCatalogo(id, estilos) {
  return (Array.isArray(estilos) && estilos.find((estilo) => estilo.id === id)) || null;
}

/** Cores de um estilo do catálogo, para preencher os seletores; desconhecido ⇒ null. */
export function coresDoEstilo(id, estilos) {
  const estilo = typeof id === "string" ? estiloDoCatalogo(id, estilos) : null;
  return estilo ? { cor_contorno: estilo.contorno, cor_preenchimento: estilo.preenchimento } : null;
}

/** fields: valores do formulário; estilos: os do catálogo (sem catálogo, só o padrão).
 *  { ok, values } normalizado ou { ok: false, field, message }. */
export function validatePrancha(fields, estilos = []) {
  const values = {};
  for (const campo of ["projeto", "responsavel"]) {
    const texto = String(fields[campo] ?? "").trim();
    if (CONTROLE.test(texto)) {
      return erro(campo, `${ROTULOS[campo]} não pode ter quebras de linha nem caracteres de controle.`);
    }
    // Conta caracteres como o Python (pontos de código), não unidades UTF-16.
    if ([...texto].length > TEXTO_MAX) return erro(campo, `${ROTULOS[campo]} deve ter no máximo ${TEXTO_MAX} caracteres.`);
    values[campo] = texto;
  }
  for (const campo of ["cor_contorno", "cor_preenchimento"]) {
    const cor = String(fields[campo] ?? "") || PRANCHA_PADRAO[campo];
    if (!COR.test(cor)) return erro(campo, "Cor deve estar no formato #RRGGBB.");
    values[campo] = cor.toUpperCase();
  }
  const legenda = fields.legenda || PRANCHA_PADRAO.legenda;
  if (!LEGENDAS.includes(legenda)) return erro("legenda", "Layout da prancha inválido.");
  values.legenda = legenda;
  const estilo = fields.estilo || PRANCHA_PADRAO.estilo;
  if (estilo !== PRANCHA_PADRAO.estilo && !estiloDoCatalogo(estilo, estilos)) return erro("estilo", ESTILO_INVALIDO);
  values.estilo = estilo;
  const alfa = validateAlfa(fields.alfa_preenchimento);
  if (!alfa.ok) return erro("alfa_preenchimento", alfa.message);
  values.alfa_preenchimento = alfa.value;
  if (legenda === COMPARATIVO) {
    for (const campo of ["ano_inicial", "ano_final"]) {
      const ano = String(fields[campo] ?? "").trim();
      if (!/^[0-9]{4}$/.test(ano) || Number(ano) < ANO_MIN || Number(ano) > ANO_MAX) {
        return erro(campo, `Informe o ano inicial e o ano final com quatro dígitos, entre ${ANO_MIN} e ${ANO_MAX}.`);
      }
      values[campo] = Number(ano);
    }
    if (values.ano_inicial >= values.ano_final) return erro("ano_final", "O ano inicial deve ser anterior ao ano final.");
  }
  return { ok: true, values };
}

// Texto que a API aceita: sempre com ponto e sem expoente (String(1e-7) daria "1e-7").
function alfaTexto(alfa) {
  const texto = String(alfa);
  return /e/i.test(texto) ? alfa.toFixed(20).replace(/0+$/, "") : texto;
}

/** Checagem rápida no navegador; o servidor confere o conteúdo real da imagem. */
export function validateLogo(file) {
  if (!file) return { ok: true };
  if (!LOGO_TIPOS.includes(file.type)) return { ok: false, message: "Logo deve ser uma imagem PNG ou JPEG." };
  if (!(file.size > 0)) return { ok: false, message: "A logo está vazia." };
  if (file.size > LOGO_MAX_BYTES) return { ok: false, message: "Logo maior que 2 MB." };
  return { ok: true };
}

/** Campos do multipart: só o que difere do padrão, para o envio sem personalização ficar igual ao de antes. */
export function pranchaFields(fields, estilos = []) {
  const r = validatePrancha(fields, estilos);
  if (!r.ok) return [];
  return Object.entries(r.values)
    .filter(([campo, valor]) => valor !== PRANCHA_PADRAO[campo])
    .map(([campo, valor]) => [campo, campo === "alfa_preenchimento" ? alfaTexto(valor) : valor]);
}

/** Estilo Leaflet do polígono: o mesmo do mapa.pdf daquele job (cores, espessura e alfa8).
 *  Job antigo ou valor adulterado cai no padrão; o contorno é sempre opaco. */
export function polygonStyle(prancha, estilos = []) {
  const { contorno, preenchimento } = polygonColors(prancha);
  const estilo = estiloDoCatalogo(prancha?.estilo, estilos) ?? estiloDoCatalogo(PRANCHA_PADRAO.estilo, estilos);
  const alfa = validateAlfa(prancha?.alfa_preenchimento);
  return {
    color: contorno,
    fillColor: preenchimento,
    // Comparativo: só o contorno, como no PDF, para a cobertura aparecer dentro do imóvel.
    fillOpacity: prancha?.legenda === COMPARATIVO ? 0 : alfa8(alfa.ok ? alfa.value : PRANCHA_PADRAO.alfa_preenchimento) / 255,
    weight: estilo?.espessura_px ?? ESPESSURA_PADRAO_PX,
    opacity: 1,
  };
}

/** Cores do polígono no navegador: as mesmas do mapa.pdf daquele job (ou as padrão). */
export function polygonColors(prancha) {
  const cor = (valor, padrao) => (typeof valor === "string" && COR.test(valor) ? valor.toUpperCase() : padrao);
  return {
    contorno: cor(prancha?.cor_contorno, PRANCHA_PADRAO.cor_contorno),
    preenchimento: cor(prancha?.cor_preenchimento, PRANCHA_PADRAO.cor_preenchimento),
  };
}

/** Espessura do contorno do estilo escolhido; sem catálogo, só a da tela (estilo padrão). */
export function espessuraTexto(id, estilos = []) {
  const estilo = estiloDoCatalogo(id, estilos) ?? estiloDoCatalogo(PRANCHA_PADRAO.estilo, estilos);
  const mm = estilo?.espessura_mm;
  if (Number.isFinite(mm) && mm > 0) return `${String(mm).replace(".", ",")} mm no PDF`;
  return `${estilo?.espessura_px ?? ESPESSURA_PADRAO_PX} px na tela`;
}

/** Resumo das escolhas antes de processar: [{ rotulo, valor }], só texto.
 *  values: os do formulário; estilos: os do catálogo (sem catálogo, só o Padrão); logo: se há logo escolhida. */
export function resumoEnvio(values, { estilos = [], logo = false } = {}) {
  const itens = [{ rotulo: "Título", valor: pranchaTitle(values.projeto) }];
  const responsavel = String(values.responsavel ?? "").trim();
  if (responsavel) itens.push({ rotulo: "Responsável", valor: responsavel });
  const estilo = estiloDoCatalogo(values.estilo, estilos);
  const mesmo = (a, b) => String(a ?? "").toUpperCase() === String(b ?? "").toUpperCase();
  const cores = estilo && (!mesmo(values.cor_contorno, estilo.contorno) || !mesmo(values.cor_preenchimento, estilo.preenchimento));
  itens.push({ rotulo: "Estilo", valor: estilo ? `${estilo.nome}${cores ? ", com cores personalizadas" : ""}` : "Padrão" });
  const alfa = validateAlfa(values.alfa_preenchimento);
  const opacidade = values.legenda === COMPARATIVO ? "Só o contorno neste modelo" : `${Math.round(alfa.value * 100)}%`;
  itens.push({ rotulo: "Opacidade", valor: alfa.ok ? opacidade : "Inválida" });
  itens.push({ rotulo: "Layout", valor: layoutDe(values.legenda).nome });
  if (values.legenda === COMPARATIVO) {
    const anos = [values.ano_inicial, values.ano_final].map((ano) => String(ano ?? "").trim());
    itens.push({ rotulo: "Períodos", valor: anos.every(Boolean) ? anos.join(" e ") : "Informe os dois anos" });
  }
  if (logo) itens.push({ rotulo: "Logo", valor: "Incluída" });
  return itens;
}
