import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  LAYOUTS,
  LOGO_MAX_BYTES,
  PRANCHA_PADRAO,
  alfa8,
  alfaFromPercent,
  coresDoEstilo,
  pranchaFields,
  pranchaTitle,
  polygonColors,
  polygonStyle,
  responsavelLine,
  validateAlfa,
  validateLogo,
  validatePrancha,
  resumoEnvio,
  espessuraTexto,
  formatoTexto,
  layoutDe,
  legendaTexto,
} from "../../worker/web/js/prancha.js";

const campos = (extra = {}) => ({ ...PRANCHA_PADRAO, ...extra });
const arquivo = (nome, tipo, tamanho = 10) => new File([new Uint8Array(tamanho)], nome, { type: tipo });

test("padrão: sem texto, cores atuais do PDF e sem legenda", () => {
  assert.deepEqual(PRANCHA_PADRAO, {
    projeto: "", responsavel: "", cor_contorno: "#C80000", cor_preenchimento: "#FFC800", legenda: "nenhuma",
    estilo: "padrao", alfa_preenchimento: 0.35,
  });
  assert.equal(LOGO_MAX_BYTES, 2 * 1024 * 1024);
});

test("título: centralizado em caixa alta, sem repetir 'Mapa de Localização'", () => {
  assert.equal(pranchaTitle(""), "GEOLUME — MAPA DE LOCALIZAÇÃO");
  assert.equal(pranchaTitle("   "), "GEOLUME — MAPA DE LOCALIZAÇÃO");
  assert.equal(pranchaTitle(null), "GEOLUME — MAPA DE LOCALIZAÇÃO");
  assert.equal(pranchaTitle("mapa de localização"), "MAPA DE LOCALIZAÇÃO");
  assert.equal(pranchaTitle("Sítio Boa Vista"), "SÍTIO BOA VISTA — MAPA DE LOCALIZAÇÃO");
  assert.equal(pranchaTitle("Fazenda — Mapa de Localização"), "FAZENDA — MAPA DE LOCALIZAÇÃO");
});

test("responsável: linha só quando preenchido", () => {
  assert.equal(responsavelLine("Eng. Ana"), "Responsável técnico: Eng. Ana");
  assert.equal(responsavelLine(" "), "");
  assert.equal(responsavelLine(null), "");
});

test("validatePrancha normaliza: apara textos e cores em maiúsculas", () => {
  const r = validatePrancha(campos({ projeto: "  Sol ", responsavel: "", cor_contorno: "#12abef", legenda: "lateral" }));
  assert.equal(r.ok, true);
  assert.deepEqual(r.values, {
    projeto: "Sol", responsavel: "", cor_contorno: "#12ABEF", cor_preenchimento: "#FFC800", legenda: "lateral",
    estilo: "padrao", alfa_preenchimento: 0.35,
  });
});

test("validatePrancha aceita 100 caracteres e recusa 101", () => {
  assert.equal(validatePrancha(campos({ projeto: "a".repeat(100) })).ok, true);
  assert.deepEqual(validatePrancha(campos({ responsavel: "a".repeat(101) })), {
    ok: false, field: "responsavel", message: "Responsável técnico deve ter no máximo 100 caracteres.",
  });
});

for (const ruim of ["a\nb", "a\tb", "a\u0000b", "a‮b", "a⁦b"]) {
  test(`validatePrancha recusa caractere de controle ${JSON.stringify(ruim)}`, () => {
    const r = validatePrancha(campos({ projeto: ruim }));
    assert.equal(r.ok, false);
    assert.equal(r.field, "projeto");
    assert.match(r.message, /^Nome do projeto não pode ter/);
  });
}

test("validatePrancha deixa texto com cara de HTML ou expressão como está (vira texto literal)", () => {
  const texto = `<img src=x onerror=alert(1)> [% 1+1 %] env('PATH')`;
  assert.equal(validatePrancha(campos({ projeto: texto })).values.projeto, texto);
});

for (const cor of ["#12345", "red", "#GGGGGG", "#1234567", "12345F"]) {
  test(`validatePrancha recusa cor ${cor}`, () => {
    assert.deepEqual(validatePrancha(campos({ cor_preenchimento: cor })), {
      ok: false, field: "cor_preenchimento", message: "Cor deve estar no formato #RRGGBB.",
    });
  });
}

test("LAYOUTS: os três originais e as molduras, na ordem e com os valores de prancha.py", () => {
  assert.deepEqual(LAYOUTS.map((l) => l.valor), ["nenhuma", "lateral", "inferior", "quadros", "largo", "aberto", "retrato", "moderno", "comparativo"]);
  assert.deepEqual(LAYOUTS.map((l) => l.nome), [
    "Padrão", "Legenda lateral", "Legenda inferior", "Quadros à direita", "Mapa largo", "Compacto", "Mapa alto", "Moderno",
    "Comparativo de dois anos"]);
  assert.equal(LAYOUTS[0].descricao, "Mapa, dados do imóvel, norte, escala e tabela de vértices.");
  assert.equal(LAYOUTS[1].descricao, "Legenda na coluna direita, abaixo da escala.");
  assert.equal(LAYOUTS[2].descricao, "Legenda abaixo do mapa, ao lado da tabela.");
  assert.ok(Object.isFrozen(LAYOUTS) && LAYOUTS.every(Object.isFrozen));
});

test("validatePrancha aceita os três layouts; vazio vira o padrão", () => {
  for (const legenda of ["nenhuma", "lateral", "inferior", "quadros", "largo", "aberto", "retrato", "moderno"]) {
    assert.equal(validatePrancha(campos({ legenda })).values.legenda, legenda);
  }
  assert.equal(validatePrancha(campos({ legenda: "" })).values.legenda, "nenhuma");
});

test("validatePrancha recusa layout desconhecido com mensagem fixa", () => {
  for (const legenda of ["topo", " lateral", "LATERAL", "superior"]) {
    assert.deepEqual(validatePrancha(campos({ legenda })), {
      ok: false, field: "legenda", message: "Layout da prancha inválido.",
    });
  }
});

test("validateLogo: sem logo é válido; PNG e JPEG até 2 MB passam", () => {
  assert.deepEqual(validateLogo(null), { ok: true });
  assert.deepEqual(validateLogo(arquivo("a.png", "image/png")), { ok: true });
  assert.deepEqual(validateLogo(arquivo("a.jpg", "image/jpeg", LOGO_MAX_BYTES)), { ok: true });
});

test("validateLogo recusa maior que 2 MB, vazio e tipos fora de PNG/JPEG", () => {
  assert.deepEqual(validateLogo(arquivo("a.png", "image/png", LOGO_MAX_BYTES + 1)), { ok: false, message: "Logo maior que 2 MB." });
  assert.deepEqual(validateLogo(arquivo("a.png", "image/png", 0)), { ok: false, message: "A logo está vazia." });
  for (const [nome, tipo] of [["a.svg", "image/svg+xml"], ["a.gif", "image/gif"], ["a.png", ""], ["a.webp", "image/webp"]]) {
    assert.deepEqual(validateLogo(arquivo(nome, tipo)), { ok: false, message: "Logo deve ser uma imagem PNG ou JPEG." }, nome);
  }
});

test("pranchaFields manda só o que difere do padrão (sem personalização, nada)", () => {
  assert.deepEqual(pranchaFields(PRANCHA_PADRAO), []);
  assert.deepEqual(pranchaFields(campos({ cor_contorno: "#c80000" })), []); // input color devolve minúsculas
  assert.deepEqual(pranchaFields(campos({ projeto: "Sol", cor_preenchimento: "#00ff00", legenda: "lateral" })), [
    ["projeto", "Sol"],
    ["cor_preenchimento", "#00FF00"],
    ["legenda", "lateral"],
  ]);
  assert.deepEqual(pranchaFields(campos({ legenda: "inferior" })), [["legenda", "inferior"]]);
  assert.deepEqual(pranchaFields(campos({ legenda: "nenhuma" })), []);
});

test("polygonColors: prancha do job ou padrão; cor inválida cai no padrão", () => {
  assert.deepEqual(polygonColors(null), { contorno: "#C80000", preenchimento: "#FFC800" });
  assert.deepEqual(polygonColors({ cor_contorno: "#112233", cor_preenchimento: "#445566" }), {
    contorno: "#112233", preenchimento: "#445566",
  });
  assert.deepEqual(polygonColors({ cor_contorno: "red", cor_preenchimento: "url(x)" }), {
    contorno: "#C80000", preenchimento: "#FFC800",
  });
});

// ---- Estilo e alfa do preenchimento: mesma tabela do Python --------------------------

const fixture = (nome) =>
  JSON.parse(readFileSync(new URL(`../../worker/tests/fixtures/${nome}`, import.meta.url), "utf-8"));
const CASOS = fixture("alfa_casos.json"); // também lida por worker/tests/test_camadas.py
const CATALOGO = fixture("catalogo_publico.json"); // igual a catalogo_publico(), conferido no Python
const ESTILOS = CATALOGO.estilos;
const ESPECIAIS = { nan: NaN, inf: Infinity, "-inf": -Infinity };
const valorDoCaso = (caso) =>
  caso && typeof caso === "object" && !Array.isArray(caso) && Object.keys(caso).join() === "especial"
    ? ESPECIAIS[caso.especial]
    : caso;

test("tabela do alfa: mensagem e padrão iguais aos do Python", () => {
  assert.equal(CASOS.mensagem, "Opacidade do preenchimento deve estar entre 0 e 1.");
  assert.equal(CASOS.padrao, 0.35);
  assert.equal(PRANCHA_PADRAO.alfa_preenchimento, CASOS.padrao);
});

for (const [valor, esperado] of CASOS.aceitos) {
  test(`validateAlfa aceita ${JSON.stringify(valor)}`, () => {
    assert.deepEqual(validateAlfa(valor), { ok: true, value: esperado });
  });
}

for (const valor of [...CASOS.ausentes, undefined]) {
  test(`validateAlfa: ausente ${JSON.stringify(valor)} vira o padrão`, () => {
    assert.deepEqual(validateAlfa(valor), { ok: true, value: 0.35 });
  });
}

for (const caso of CASOS.recusados) {
  test(`validateAlfa recusa ${JSON.stringify(caso)} com a mensagem fixa`, () => {
    assert.deepEqual(validateAlfa(valorDoCaso(caso)), { ok: false, message: CASOS.mensagem });
  });
}

test("alfa8: toda a faixa do controle (0–100 %) igual à do PDF, metade para cima", () => {
  for (const [percentual, esperado] of CASOS.alfa8) {
    assert.equal(alfa8(percentual / 100), esperado, `${percentual}%`);
  }
  assert.equal(alfa8(0.35), 89);
  assert.equal(alfa8(0.3), 77); // 76,5: o round() antigo do Python daria 76
});

test("alfaFromPercent: inteiro 0–100 vira 0–1; o resto é recusado, nunca corrigido", () => {
  assert.deepEqual(alfaFromPercent("0"), { ok: true, value: 0 });
  assert.deepEqual(alfaFromPercent("35"), { ok: true, value: 0.35 });
  assert.deepEqual(alfaFromPercent(100), { ok: true, value: 1 });
  for (const ruim of ["-1", "101", "150", "50.5", "abc", "", " ", null, undefined, NaN, true, "1e2"]) {
    assert.deepEqual(alfaFromPercent(ruim), { ok: false, message: CASOS.mensagem }, JSON.stringify(ruim));
  }
});

test("estilos: os três do catálogo, com as cores e espessuras da spec", () => {
  assert.deepEqual(
    ESTILOS.map((e) => [e.id, e.contorno, e.preenchimento, e.espessura_px]),
    [["padrao", "#C80000", "#FFC800", 3], ["tecnico", "#1F2937", "#9CA3AF", 2], ["pb", "#000000", "#FFFFFF", 2]],
  );
});

test("coresDoEstilo: escolher um estilo preenche as cores dele", () => {
  assert.deepEqual(coresDoEstilo("tecnico", ESTILOS), { cor_contorno: "#1F2937", cor_preenchimento: "#9CA3AF" });
  assert.deepEqual(coresDoEstilo("pb", ESTILOS), { cor_contorno: "#000000", cor_preenchimento: "#FFFFFF" });
  assert.deepEqual(coresDoEstilo("padrao", ESTILOS), { cor_contorno: "#C80000", cor_preenchimento: "#FFC800" });
  for (const ruim of ["urbano", "__proto__", "constructor", "", null]) assert.equal(coresDoEstilo(ruim, ESTILOS), null);
  assert.equal(coresDoEstilo("tecnico", []), null);
});

for (const estilo of ["padrao", "tecnico", "pb"]) {
  test(`polygonStyle do estilo ${estilo}: cores, espessura, alfa8/255 e contorno opaco`, () => {
    const e = ESTILOS.find((x) => x.id === estilo);
    const prancha = { estilo, ...coresDoEstilo(estilo, ESTILOS), alfa_preenchimento: 0.35 };
    assert.deepEqual(polygonStyle(prancha, ESTILOS), {
      color: e.contorno, fillColor: e.preenchimento, fillOpacity: 89 / 255, weight: e.espessura_px, opacity: 1,
    });
  });
}

test("polygonStyle: editar a cor não muda a espessura do estilo", () => {
  const estilo = polygonStyle({ estilo: "tecnico", cor_contorno: "#112233", cor_preenchimento: "#9CA3AF" }, ESTILOS);
  assert.equal(estilo.color, "#112233");
  assert.equal(estilo.weight, 2);
});

test("polygonStyle: alfa 0 esconde só o preenchimento; o contorno continua opaco", () => {
  for (const [alfa, fill] of [[0, 0], [0.35, 89 / 255], [1, 1]]) {
    const estilo = polygonStyle({ alfa_preenchimento: alfa }, ESTILOS);
    assert.equal(estilo.fillOpacity, fill);
    assert.equal(estilo.opacity, 1);
    assert.ok(estilo.weight > 0);
  }
});

test("polygonStyle: job antigo (sem prancha ou sem as chaves novas) usa padrao e 0.35", () => {
  const padrao = { color: "#C80000", fillColor: "#FFC800", fillOpacity: 89 / 255, weight: 3, opacity: 1 };
  assert.deepEqual(polygonStyle(null, ESTILOS), padrao);
  assert.deepEqual(polygonStyle(undefined, ESTILOS), padrao);
  const antiga = { cor_contorno: "#C80000", cor_preenchimento: "#FFC800", legenda: "lateral", logo: null };
  assert.deepEqual(polygonStyle(antiga, ESTILOS), padrao);
});

test("polygonStyle: valores adulterados caem no padrão, sem quebrar o mapa", () => {
  const estilo = polygonStyle({ estilo: "urbano", alfa_preenchimento: "2", cor_contorno: "red" }, ESTILOS);
  assert.deepEqual(estilo, { color: "#C80000", fillColor: "#FFC800", fillOpacity: 89 / 255, weight: 3, opacity: 1 });
});

test("polygonStyle sem catálogo: estilo padrão com espessura 3 px", () => {
  assert.equal(polygonStyle({ estilo: "tecnico" }, []).weight, 3);
  assert.equal(polygonStyle(null).weight, 3);
});

test("validatePrancha aceita estilo do catálogo e recusa o resto com mensagem fixa", () => {
  for (const estilo of ["padrao", "tecnico", "pb"]) {
    assert.equal(validatePrancha(campos({ estilo }), ESTILOS).values.estilo, estilo);
  }
  assert.equal(validatePrancha(campos({ estilo: "" }), ESTILOS).values.estilo, "padrao");
  for (const estilo of ["urbano", "Tecnico", " pb", "__proto__", "<script>"]) {
    assert.deepEqual(validatePrancha(campos({ estilo }), ESTILOS), {
      ok: false, field: "estilo", message: "Estilo do polígono inválido.",
    });
  }
});

test("validatePrancha sem catálogo só aceita o estilo padrão", () => {
  assert.equal(validatePrancha(campos({ estilo: "padrao" })).ok, true);
  assert.equal(validatePrancha(campos({ estilo: "tecnico" })).ok, false);
});

test("validatePrancha recusa alfa inválido com a mensagem do Python", () => {
  for (const alfa of ["0,5", "2", "-0.1", "NaN", true]) {
    assert.deepEqual(validatePrancha(campos({ alfa_preenchimento: alfa }), ESTILOS), {
      ok: false, field: "alfa_preenchimento", message: CASOS.mensagem,
    });
  }
  assert.equal(validatePrancha(campos({ alfa_preenchimento: "0.6" }), ESTILOS).values.alfa_preenchimento, 0.6);
});

test("pranchaFields: estilo e alfa só quando diferem do padrão; alfa com ponto, sem expoente", () => {
  assert.deepEqual(pranchaFields(PRANCHA_PADRAO, ESTILOS), []);
  assert.deepEqual(pranchaFields(campos({ estilo: "padrao", alfa_preenchimento: 0.35 }), ESTILOS), []);
  const tecnico = campos({ estilo: "tecnico", ...coresDoEstilo("tecnico", ESTILOS), alfa_preenchimento: 0.6 });
  assert.deepEqual(pranchaFields(tecnico, ESTILOS), [
    ["cor_contorno", "#1F2937"],
    ["cor_preenchimento", "#9CA3AF"],
    ["estilo", "tecnico"],
    ["alfa_preenchimento", "0.6"],
  ]);
  assert.deepEqual(pranchaFields(campos({ alfa_preenchimento: 0 }), ESTILOS), [["alfa_preenchimento", "0"]]);
  const [[, minusculo]] = pranchaFields(campos({ alfa_preenchimento: 1e-7 }), ESTILOS);
  assert.doesNotMatch(minusculo, /e/i);
  assert.equal(Number(minusculo), 1e-7);
  assert.deepEqual(validateAlfa(minusculo), { ok: true, value: 1e-7 }); // o servidor aceita o que vai
});

test("pranchaFields com estilo ou alfa inválido não manda nada", () => {
  assert.deepEqual(pranchaFields(campos({ estilo: "urbano" }), ESTILOS), []);
  assert.deepEqual(pranchaFields(campos({ alfa_preenchimento: "2" }), ESTILOS), []);
});

// ---- Resumo das escolhas antes de processar --------------------------------------------

const ESTILOS_RESUMO = JSON.parse(readFileSync(new URL("../../worker/tests/fixtures/catalogo_publico.json", import.meta.url), "utf-8")).estilos;
const mapaResumo = (itens) => Object.fromEntries(itens.map(({ rotulo, valor }) => [rotulo, valor]));

test("resumoEnvio sem personalização: título padrão, estilo Padrão, 35% e layout Padrão", () => {
  assert.deepEqual(resumoEnvio(PRANCHA_PADRAO, { estilos: ESTILOS_RESUMO }), [
    { rotulo: "Título", valor: "GEOLUME — MAPA DE LOCALIZAÇÃO" },
    { rotulo: "Estilo", valor: "Padrão" },
    { rotulo: "Opacidade", valor: "35%" },
    { rotulo: "Layout", valor: "Padrão" },
  ]);
});

test("resumoEnvio com projeto, responsável, logo, Técnico, 60% e legenda lateral", () => {
  const values = { ...PRANCHA_PADRAO, projeto: "Fazenda Boa Vista", responsavel: "Ana Souza", estilo: "tecnico",
    cor_contorno: "#1F2937", cor_preenchimento: "#9CA3AF", alfa_preenchimento: 0.6, legenda: "lateral" };
  assert.deepEqual(mapaResumo(resumoEnvio(values, { estilos: ESTILOS_RESUMO, logo: true })), {
    "Título": "FAZENDA BOA VISTA — MAPA DE LOCALIZAÇÃO",
    "Responsável": "Ana Souza",
    "Estilo": "Técnico",
    "Opacidade": "60%",
    "Layout": "Legenda lateral",
    "Logo": "Incluída",
  });
});

test("resumoEnvio avisa quando as cores diferem das do estilo", () => {
  const values = { ...PRANCHA_PADRAO, estilo: "tecnico", cor_contorno: "#0055AA", cor_preenchimento: "#9CA3AF" };
  assert.equal(mapaResumo(resumoEnvio(values, { estilos: ESTILOS_RESUMO })).Estilo, "Técnico, com cores personalizadas");
});

test("resumoEnvio sem catálogo: estilo Padrão; valor fora da regra não vira número inventado", () => {
  const resumo = mapaResumo(resumoEnvio({ ...PRANCHA_PADRAO, estilo: "tecnico", alfa_preenchimento: "abc" }, {}));
  assert.equal(resumo.Estilo, "Padrão");
  assert.equal(resumo.Opacidade, "Inválida");
});

test("espessuraTexto usa o milímetro do catálogo e, sem catálogo, só o pixel da tela", () => {
  const { estilos } = JSON.parse(readFileSync(new URL("../../worker/tests/fixtures/catalogo_publico.json", import.meta.url), "utf-8"));
  assert.equal(espessuraTexto("padrao", estilos), "0,6 mm no PDF");
  assert.equal(espessuraTexto("tecnico", estilos), "0,35 mm no PDF");
  assert.equal(espessuraTexto("inexistente", estilos), "0,6 mm no PDF");
  assert.equal(espessuraTexto("padrao", []), "3 px na tela");
});

test("Quadros à direita segue o Modelo 2 do guia: mapa na altura toda e três módulos na lateral", () => {
  const layout = layoutDe("quadros");
  assert.deepEqual(layout.mapa, [10, 27, 194, 173]);
  assert.deepEqual(paginaEsquema(layout).quadros.map((q) => q.titulo), ["Escala e metadados", "Legenda", "Encarte e norte"]);
  assert.equal(layout.quadros.tabela, null);
});

test("prévia dos três modelos originais reproduz todos os quadros do PDF", () => {
  const [padrao, lateral, inferior] = LAYOUTS.slice(0, 3);
  assert.deepEqual(padrao.mapa, [10, 25, 200, 122]);
  assert.deepEqual(padrao.quadros, {
    dados: [215, 66.5, 75, 72.03], norte: [215, 24.46, 75, 39.08], escala: [215, 147.46, 75, 22.24],
    tabela: [8.5, 151.5, 104.89, 53], coordenadas: [118.5, 176.83, 87.57, 27.67], autoria: [218, 194, 37.79, 8],
    legenda: null,
  });
  assert.deepEqual(lateral.quadros.legenda, [215, 171.7, 75, 15]);
  assert.deepEqual(inferior.quadros.legenda, [118.5, 153.5, 87.57, 15]);
  for (const layout of [lateral, inferior]) {
    assert.deepEqual(layout.mapa, padrao.mapa);
    for (const nome of ["dados", "norte", "escala", "tabela", "coordenadas", "autoria"]) {
      assert.deepEqual(layout.quadros[nome], padrao.quadros[nome], `${layout.nome}/${nome}`);
    }
  }
});

test("miniaturas das molduras usam as medidas do PDF (molduras.py)", () => {
  const pdf = JSON.parse(readFileSync(new URL("../../worker/tests/fixtures/molduras.json", import.meta.url), "utf-8"));
  const novas = Object.fromEntries(LAYOUTS.slice(3).map((
    { valor, pagina, mapa, moderna, quadros, encarte = null, guia = null, mapaFinal = null, anos = null, rodapes = null }) =>
    [valor, { pagina, mapa, moderna, ...quadros, encarte, guia, mapa_final: mapaFinal, anos, rodapes }]));
  assert.deepEqual(novas, pdf);
});

test("layoutDe, formatoTexto e legendaTexto", () => {
  assert.equal(layoutDe("retrato").nome, "Mapa alto");
  assert.equal(layoutDe(undefined).valor, "nenhuma");
  assert.equal(layoutDe("x").valor, "nenhuma");
  assert.deepEqual(formatoTexto(layoutDe("retrato")), { nome: "A4 retrato", medida: "210 × 297 mm" });
  assert.deepEqual(formatoTexto(layoutDe("largo")), { nome: "A4 paisagem", medida: "297 × 210 mm" });
  assert.deepEqual(["nenhuma", "lateral", "inferior", "moderno"].map((v) => legendaTexto(layoutDe(v))),
    ["Sem legenda", "Na coluna direita", "Abaixo do mapa", "Em quadro próprio"]);
});

// ---- Prévia esquemática da folha: as mesmas medidas das miniaturas, em % do corpo ----

import { paginaEsquema, QUADRO_TITULOS, margensLivres } from "../../worker/web/js/prancha.js";

test("paginaEsquema: Mapa alto tem legenda, escala e metadados e encarte no rodapé, e o norte sobre o mapa", () => {
  const e = paginaEsquema(layoutDe("retrato"));
  const q = Object.fromEntries(e.quadros.map(({ nome, titulo, caixa }) => [nome, { titulo, ...caixa }]));
  assert.deepEqual(Object.keys(q), ["tecnico", "legenda", "orientacao", "encarte"]);
  assert.deepEqual([q.legenda.titulo, q.tecnico.titulo, q.encarte.titulo, q.orientacao.titulo],
    ["Legenda", "Escala e metadados", "Encarte regional", "N"]);
  assert.ok(q.legenda.left < q.tecnico.left && q.tecnico.left < q.encarte.left);
  assert.equal(new Set([q.legenda, q.tecnico, q.encarte].map((c) => `${c.top}/${c.width}/${c.height}`)).size, 1);
  assert.ok(q.orientacao.top + q.orientacao.height < e.mapa.top + e.mapa.height);
});

test("margensLivres: maior área do mapa sem quadros em cima; null quando nada fica sobre o mapa", () => {
  // Compacto: à esquerda do encarte e acima dos metadados.
  assert.deepEqual(margensLivres(layoutDe("aberto")), { cima: 0, direita: 84 / 277, baixo: 58 / 173, esquerda: 0 });
  assert.deepEqual(margensLivres(layoutDe("retrato")), { cima: 0, direita: 0, baixo: 28 / 202, esquerda: 0 }); // acima do norte
  for (const { valor, ...layout } of LAYOUTS) if (!["aberto", "retrato"].includes(valor)) assert.equal(margensLivres(layout), null, valor);
});

test("o marcador de autoria cabe no quadro curto da prévia", () => {
  assert.equal(QUADRO_TITULOS.autoria, "GL");
});

test("paginaEsquema: Mapa alto em pé, caixas em % do corpo (y de 24 mm até a margem de 5 mm)", () => {
  const e = paginaEsquema(layoutDe("retrato"));
  // Corpo de 210 × 268 mm; mapa [10, 27, 190, 202].
  assert.equal(e.proporcao, 210 / 268);
  assert.equal(e.fracaoMapa, 202 / 268);
  assert.deepEqual(e.mapa, { left: 4.76, top: 1.12, width: 90.48, height: 75.37 });
  assert.equal(e.moderna, false);
});

test("paginaEsquema: Compacto sem quadro de tabela; Moderno com faixa; originais soltos", () => {
  assert.equal(paginaEsquema(layoutDe("aberto")).quadros.some((q) => q.nome === "tabela"), false);
  assert.equal(paginaEsquema(layoutDe("moderno")).moderna, true);
  assert.equal(paginaEsquema(layoutDe("nenhuma")).solto, true);
  assert.equal(paginaEsquema(layoutDe("nenhuma")).quadros.some((q) => q.nome === "legenda"), false);
  assert.equal(paginaEsquema(layoutDe("lateral")).quadros.some((q) => q.nome === "legenda"), true);
});

test("paginaEsquema: tudo cabe no corpo; só os módulos do Compacto e o norte do Mapa alto ficam sobre o mapa", () => {
  // 0,02: caixas encostadas, com posição e tamanho arredondados em duas casas.
  const sobrepoe = (a, b) => a.left < b.left + b.width - 0.02 && b.left < a.left + a.width - 0.02 &&
    a.top < b.top + b.height - 0.02 && b.top < a.top + a.height - 0.02;
  for (const layout of LAYOUTS) {
    const e = paginaEsquema(layout);
    for (const { nome, titulo, caixa } of [{ nome: "mapa", titulo: "-", caixa: e.mapa }, ...e.quadros]) {
      assert.ok(caixa.left >= 0 && caixa.top >= 0, `${layout.valor}/${nome}`);
      assert.ok(caixa.left + caixa.width <= 100.01 && caixa.top + caixa.height <= 100.01, `${layout.valor}/${nome}`);
      assert.ok(titulo, `${layout.valor}/${nome}`);
      if (nome !== "mapa") assert.equal(sobrepoe(caixa, e.mapa), layout.valor === "aberto" || titulo === "N", `${layout.valor}/${nome}`);
    }
  }
  assert.ok(Object.isFrozen(QUADRO_TITULOS));
});

// ---- Comparativo de dois anos (Modelo 3 do guia) ----

const COMPARATIVO = { ...PRANCHA_PADRAO, legenda: "comparativo", ano_inicial: "1985", ano_final: " 2024 " };

test("Comparativo: os dois anos são validados como no servidor e vão no envio", () => {
  const r = validatePrancha(COMPARATIVO);
  assert.deepEqual([r.values.ano_inicial, r.values.ano_final], [1985, 2024]);
  assert.deepEqual(pranchaFields(COMPARATIVO), [["legenda", "comparativo"], ["ano_inicial", 1985], ["ano_final", 2024]]);
  for (const [campo, valor] of [["ano_inicial", ""], ["ano_inicial", "85"], ["ano_final", "2101"], ["ano_final", "1985.0"]]) {
    const erro = validatePrancha({ ...COMPARATIVO, [campo]: valor });
    assert.deepEqual([erro.ok, erro.field], [false, campo]);
    assert.match(erro.message, /quatro dígitos, entre 1900 e 2100/);
  }
  assert.deepEqual(validatePrancha({ ...COMPARATIVO, ano_final: "1985" }),
    { ok: false, field: "ano_final", message: "O ano inicial deve ser anterior ao ano final." });
});

test("os outros modelos ignoram os anos", () => {
  const r = validatePrancha({ ...COMPARATIVO, legenda: "quadros", ano_inicial: "x" });
  assert.equal(r.ok, true);
  assert.ok(!("ano_inicial" in r.values) && !("ano_final" in r.values));
});

test("Comparativo: o imóvel sai só com o contorno, para a cobertura aparecer", () => {
  assert.equal(polygonStyle(COMPARATIVO).fillOpacity, 0);
  assert.ok(polygonStyle({ ...COMPARATIVO, legenda: "quadros" }).fillOpacity > 0);
});

test("paginaEsquema do Comparativo: dois mapas iguais lado a lado, com ano e rodapé, e barra lateral", () => {
  const e = paginaEsquema(layoutDe("comparativo"));
  assert.deepEqual([e.mapaFinal.top, e.mapaFinal.width, e.mapaFinal.height], [e.mapa.top, e.mapa.width, e.mapa.height]);
  assert.ok(e.mapaFinal.left > e.mapa.left + e.mapa.width);
  assert.deepEqual(e.quadros.map((q) => [q.nome, q.titulo]), [
    ["tecnico", "Metadados técnicos"], ["legenda", "Legenda dos dois anos"], ["encarte", "Encarte de localização"],
    ["ano-inicial", "Ano inicial"], ["ano-final", "Ano final"],
    ["rodape-inicial", "Escala e norte"], ["rodape-final", "Escala e norte"],
  ]);
  assert.equal(paginaEsquema(layoutDe("quadros")).mapaFinal, null);
});

test("resumoEnvio mostra os períodos só no Comparativo", () => {
  const periodos = (v) => resumoEnvio(v).find((i) => i.rotulo === "Períodos")?.valor;
  assert.equal(periodos(COMPARATIVO), "1985 e 2024");
  assert.equal(periodos({ ...COMPARATIVO, ano_final: "" }), "Informe os dois anos");
  assert.equal(periodos(PRANCHA_PADRAO), undefined);
});

test("resumoEnvio do Comparativo não promete preenchimento", () => {
  const opacidade = (v) => resumoEnvio(v).find((i) => i.rotulo === "Opacidade").valor;
  assert.equal(opacidade(COMPARATIVO), "Só o contorno neste modelo");
  assert.match(opacidade(PRANCHA_PADRAO), /%$/);
});
