import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  CLASSES_MAX, compararCoberturas, legendaUnificada, motivoPeriodos, parseCobertura, periodoStatus,
} from "../../worker/web/js/cobertura.js";

const CASOS = JSON.parse(readFileSync(new URL("../../worker/tests/fixtures/classes_cobertura.json", import.meta.url), "utf-8"));
const Q = [[-47.9, -15.8], [-47.89, -15.8], [-47.89, -15.79], [-47.9, -15.8]];
const feicao = (classe, geometry = { type: "Polygon", coordinates: [Q] }) => ({ type: "Feature", properties: { classe }, geometry });
const fc = (features, extra = {}) => JSON.stringify({ type: "FeatureCollection", features, ...extra });

test("legendaUnificada: mesmas classes, cores e ordem do mapa.pdf", () => {
  for (const { nome, inicial, final, legenda } of CASOS) assert.deepEqual(legendaUnificada(inicial, final), legenda, nome);
});

test("parseCobertura lê polígonos e multipolígonos com classe, com furos", () => {
  const multi = { type: "MultiPolygon", coordinates: [[Q, Q], [Q]] };
  const r = parseCobertura(fc([feicao(" Pastagem "), { type: "Feature", properties: { CLASSE: "Rio" }, geometry: multi }]));
  assert.equal(r.ok, true);
  assert.deepEqual(r.feicoes.map((f) => f.classe), ["Pastagem", "Rio"]);
  assert.deepEqual(r.feicoes[1].geometry, multi);
});

test("parseCobertura explica o que está errado e em qual feição", () => {
  const casos = [
    ["{", /GeoJSON válido/],
    [JSON.stringify(feicao("A")), /FeatureCollection/],
    [fc([]), /não contém feições/],
    [fc([feicao("A"), feicao("")]), /feição 2.*classe/i],
    [fc([feicao(3)]), /feição 1.*texto/i],
    [fc([feicao("x".repeat(61))]), /60 caracteres/],
    [fc([feicao("a\nb")]), /60 caracteres/],
    [fc([feicao("A", { type: "Point", coordinates: [0, 0] })]), /feição 1.*polígono/i],
    [fc([feicao("A", null)]), /polígono/],
    [fc([feicao("A", { type: "Polygon", coordinates: [[[0, 0]]] })]), /inválido/],
    [fc([feicao("A", { type: "Polygon", coordinates: [[["a", 0], [1, 1], [2, 2], ["a", 0]]] })]), /coordenadas/i],
    [fc([feicao("A", { type: "Polygon", coordinates: "x" })]), /inválido/],
    [fc([feicao("A")], { crs: { type: "name", properties: { name: "EPSG:31983" } } }), /sistema de coordenadas/i],
    [fc(Array.from({ length: 2001 }, () => feicao("A"))), /2000 feições/],
  ];
  for (const [texto, esperado] of casos) {
    const r = parseCobertura(texto);
    assert.equal(r.ok, false, texto.slice(0, 80));
    assert.match(r.message, esperado);
  }
});

test("compararCoberturas pinta as feições com a cor da classe comum aos dois anos", () => {
  const a = parseCobertura(fc([feicao("Pastagem"), feicao("Uso A")]));
  const b = parseCobertura(fc([feicao("USO A")]));
  const r = compararCoberturas(a, b);
  assert.deepEqual(r.classes, [["Pastagem", "#EDDE8E"], ["Uso A", "#8C6BB1"]]);
  assert.deepEqual(r.inicial.map((f) => f.cor), ["#EDDE8E", "#8C6BB1"]);
  assert.deepEqual(r.final.map((f) => f.cor), ["#8C6BB1"]);
  assert.equal(r.message, "");
});

test("compararCoberturas funciona com um ano só e avisa quando há classes demais", () => {
  const a = parseCobertura(fc([feicao("Pastagem")]));
  assert.deepEqual(compararCoberturas(a, null).final, []);
  const muitas = parseCobertura(fc(Array.from({ length: CLASSES_MAX + 1 }, (_, i) => feicao(`C${i}`))));
  const r = compararCoberturas(muitas, a);
  assert.match(r.message, /12 classes; o comparativo aceita até 10/);
  assert.deepEqual([r.classes, r.inicial, r.final], [[], [], []]);
});

const arquivo = (name, size = 10) => ({ name, size });

test("motivoPeriodos: cada ano precisa do arquivo, e tudo junto cabe em 12 MB", () => {
  const ok = { inicial: arquivo("a.geojson"), final: arquivo("b.geojson") };
  assert.equal(motivoPeriodos(ok, []), "");
  assert.match(motivoPeriodos({ ...ok, inicial: null }, []), /ano inicial/);
  assert.match(motivoPeriodos({ ...ok, final: arquivo("b.zip") }, []), /ano final.*\.geojson/);
  const MB = 1024 * 1024;
  assert.match(motivoPeriodos({ inicial: arquivo("a.geojson", 6 * MB), final: arquivo("b.geojson", 5 * MB) }, [arquivo("l", MB)]), /12 MB/);
});

test("periodoStatus resume o arquivo de cada ano", () => {
  assert.deepEqual(periodoStatus(null, null), { estado: "vazio", texto: "Nenhum arquivo escolhido." });
  assert.equal(periodoStatus(arquivo("a.zip"), null).estado, "invalido");
  assert.equal(periodoStatus(arquivo("a.geojson"), null).estado, "lendo");
  const lido = parseCobertura(fc([feicao("A"), feicao("a"), feicao("B")]));
  assert.deepEqual(periodoStatus(arquivo("a.geojson"), lido), { estado: "valido", texto: "a.geojson: 3 áreas, 2 classes." });
  assert.deepEqual(periodoStatus(arquivo("a.geojson"), { ok: false, message: "Ruim." }), { estado: "alerta", texto: "a.geojson: Ruim." });
});
