import { test } from "node:test";
import assert from "node:assert/strict";
import {
  PREFERENCIAS_PADRAO,
  aplicarPreferencias,
  lerPreferencias,
  rotuloPapel,
  salvarPreferencias,
  validarFoto,
} from "../../worker/web/js/perfil.js";

function memoria(inicial = {}) {
  const dados = { ...inicial };
  return {
    dados,
    getItem: (k) => (k in dados ? dados[k] : null),
    setItem: (k, v) => { dados[k] = String(v); },
  };
}

const quebrado = { getItem() { throw new Error("bloqueado"); }, setItem() { throw new Error("bloqueado"); } };

test("sem nada salvo, as preferências são as padrão (tema claro, como antes)", () => {
  assert.deepEqual(lerPreferencias(memoria()), PREFERENCIAS_PADRAO);
  assert.deepEqual(PREFERENCIAS_PADRAO, { texto: "100", contraste: false, foco: false, tema: "claro", atalhos: true });
});

test("salvar e ler devolvem as mesmas preferências", () => {
  const storage = memoria();
  salvarPreferencias(storage, { texto: "130", contraste: true, foco: true, tema: "escuro", atalhos: false });
  assert.deepEqual(lerPreferencias(storage), { texto: "130", contraste: true, foco: true, tema: "escuro", atalhos: false });
  salvarPreferencias(storage, { ...PREFERENCIAS_PADRAO, tema: "auto" });
  assert.equal(lerPreferencias(storage).tema, "auto");
});

test("preferências salvas antes do tema existir continuam valendo, com tema claro", () => {
  const antigas = JSON.stringify({ texto: "115", contraste: true, foco: false });
  assert.deepEqual(lerPreferencias(memoria({ "geolume.acessibilidade": antigas })),
    { texto: "115", contraste: true, foco: false, tema: "claro", atalhos: true });
});

test("atalhos de teclado: ligados por padrão; só false salvo os desliga", () => {
  for (const [valor, esperado] of [[false, false], [true, true], ["false", true], [0, true], [null, true]]) {
    const salvo = JSON.stringify({ ...PREFERENCIAS_PADRAO, atalhos: valor });
    assert.equal(lerPreferencias(memoria({ "geolume.acessibilidade": salvo })).atalhos, esperado, String(valor));
  }
});

test("valores salvos inválidos ou corrompidos voltam ao padrão", () => {
  assert.deepEqual(lerPreferencias(memoria({ "geolume.acessibilidade": "{nao json" })), PREFERENCIAS_PADRAO);
  const estranho = JSON.stringify({ texto: "999", contraste: "sim", foco: 1, tema: "noturno" });
  assert.deepEqual(lerPreferencias(memoria({ "geolume.acessibilidade": estranho })), PREFERENCIAS_PADRAO);
  for (const tema of ["Escuro", " escuro", "dark", "__proto__", 1, null]) {
    const salvo = JSON.stringify({ ...PREFERENCIAS_PADRAO, tema });
    assert.equal(lerPreferencias(memoria({ "geolume.acessibilidade": salvo })).tema, "claro", String(tema));
  }
});

test("armazenamento bloqueado não quebra: lê o padrão e salvar não lança", () => {
  assert.deepEqual(lerPreferencias(quebrado), PREFERENCIAS_PADRAO);
  assert.doesNotThrow(() => salvarPreferencias(quebrado, { texto: "115", contraste: false, foco: false }));
  assert.deepEqual(lerPreferencias(null), PREFERENCIAS_PADRAO);
});

test("aplicarPreferencias marca a raiz com data-attributes e limpa os desligados", () => {
  const root = { dataset: {} };
  aplicarPreferencias(root, { texto: "130", contraste: true, foco: true, tema: "escuro", atalhos: false });
  assert.deepEqual({ ...root.dataset }, { texto: "130", contraste: "alto", foco: "visivel", tema: "escuro" });
  aplicarPreferencias(root, { ...PREFERENCIAS_PADRAO, tema: "auto" });
  assert.deepEqual({ ...root.dataset }, { tema: "auto" }); // o CSS decide pelo prefers-color-scheme
  aplicarPreferencias(root, PREFERENCIAS_PADRAO);
  assert.deepEqual({ ...root.dataset }, {}); // claro: sem atributo, a tela de sempre
});

test("validarFoto aceita PNG e JPEG de até 2 MB", () => {
  assert.equal(validarFoto({ type: "image/png", size: 1000 }), null);
  assert.equal(validarFoto({ type: "image/jpeg", size: 2 * 1024 * 1024 }), null);
});

test("validarFoto recusa outro tipo, arquivo vazio e acima de 2 MB", () => {
  assert.equal(validarFoto({ type: "image/gif", size: 10 }), "A foto deve ser PNG ou JPEG.");
  assert.equal(validarFoto({ type: "image/png", size: 0 }), "O arquivo da foto está vazio.");
  assert.equal(validarFoto({ type: "image/png", size: 2 * 1024 * 1024 + 1 }), "A foto deve ter no máximo 2 MB.");
});

test("rótulo do papel", () => {
  assert.equal(rotuloPapel("admin"), "Administrador");
  assert.equal(rotuloPapel("member"), "Membro");
  assert.equal(rotuloPapel("outro"), "");
});
