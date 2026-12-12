import { test } from "node:test";
import assert from "node:assert/strict";
import { ATALHOS, acaoDoAtalho } from "../../worker/web/js/atalhos.js";

const alvo = (tagName = "BODY", extra = {}) => ({ tagName, isContentEditable: false, type: "", ...extra });
const tecla = (key, extra = {}) => ({ key, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, repeat: false, target: alvo(), ...extra });

test("letras e ? fora de campos de texto viram ações", () => {
  assert.equal(acaoDoAtalho(tecla("p")), "projeto");
  assert.equal(acaoDoAtalho(tecla("m")), "modelos");
  assert.equal(acaoDoAtalho(tecla("h")), "historico");
  assert.equal(acaoDoAtalho(tecla("e")), "enquadrar");
  assert.equal(acaoDoAtalho(tecla("v")), "previa");
  assert.equal(acaoDoAtalho(tecla("?", { shiftKey: true })), "ajuda");
  assert.equal(acaoDoAtalho(tecla("H", { shiftKey: true })), "historico"); // Caps Lock ou Shift
});

test("Ctrl+Enter (ou ⌘+Enter) processa, inclusive de dentro de um campo de texto", () => {
  assert.equal(acaoDoAtalho(tecla("Enter", { ctrlKey: true })), "processar");
  assert.equal(acaoDoAtalho(tecla("Enter", { metaKey: true })), "processar");
  assert.equal(acaoDoAtalho(tecla("Enter", { ctrlKey: true, target: alvo("INPUT", { type: "text" }) })), "processar");
  assert.equal(acaoDoAtalho(tecla("Enter")), null); // Enter sozinho é do botão focado
  assert.equal(acaoDoAtalho(tecla("Enter", { ctrlKey: true, shiftKey: true })), null);
});

test("dentro de campos de texto, listas e áreas editáveis as letras são digitação", () => {
  for (const target of [
    alvo("INPUT", { type: "text" }), alvo("INPUT", { type: "email" }), alvo("INPUT", { type: "password" }),
    alvo("INPUT", { type: "search" }), alvo("INPUT", { type: "number" }), alvo("TEXTAREA"), alvo("SELECT"),
    alvo("DIV", { isContentEditable: true }),
  ]) {
    assert.equal(acaoDoAtalho(tecla("h", { target })), null, `${target.tagName} ${target.type}`);
  }
  // Caixas, rádios, botões, cor e faixa não recebem texto: o atalho vale.
  for (const type of ["checkbox", "radio", "button", "range", "color", "file"]) {
    assert.equal(acaoDoAtalho(tecla("h", { target: alvo("INPUT", { type }) })), "historico", type);
  }
});

test("com Ctrl, Alt ou ⌘, tecla repetida ou outra tecla, nada acontece", () => {
  assert.equal(acaoDoAtalho(tecla("h", { ctrlKey: true })), null); // Ctrl+H é do navegador
  assert.equal(acaoDoAtalho(tecla("h", { altKey: true })), null);
  assert.equal(acaoDoAtalho(tecla("h", { metaKey: true })), null);
  assert.equal(acaoDoAtalho(tecla("h", { repeat: true })), null);
  for (const key of ["x", "1", " ", "Escape", "Tab", "ArrowDown", "F1", "/"]) assert.equal(acaoDoAtalho(tecla(key)), null, key);
  assert.equal(acaoDoAtalho(tecla("h", { target: null })), "historico");
});

test("a lista exibida na Ajuda cobre exatamente as ações reconhecidas", () => {
  assert.deepEqual(ATALHOS.map((a) => a.acao).sort(), ["ajuda", "enquadrar", "historico", "modelos", "previa", "processar", "projeto"]);
  for (const atalho of ATALHOS) {
    assert.ok(atalho.teclas.length && atalho.descricao, atalho.acao);
    assert.ok(atalho.aria, atalho.acao); // valor de aria-keyshortcuts
  }
  assert.ok(Object.isFrozen(ATALHOS));
});
