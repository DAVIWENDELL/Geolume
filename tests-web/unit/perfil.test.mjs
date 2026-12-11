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

test("sem nada salvo, as preferências são as padrão", () => {
  assert.deepEqual(lerPreferencias(memoria()), PREFERENCIAS_PADRAO);
  assert.deepEqual(PREFERENCIAS_PADRAO, { texto: "100", contraste: false, foco: false });
});

test("salvar e ler devolvem as mesmas preferências", () => {
  const storage = memoria();
  salvarPreferencias(storage, { texto: "130", contraste: true, foco: true });
  assert.deepEqual(lerPreferencias(storage), { texto: "130", contraste: true, foco: true });
});

test("valores salvos inválidos ou corrompidos voltam ao padrão", () => {
  assert.deepEqual(lerPreferencias(memoria({ "geolume.acessibilidade": "{nao json" })), PREFERENCIAS_PADRAO);
  const estranho = JSON.stringify({ texto: "999", contraste: "sim", foco: 1 });
  assert.deepEqual(lerPreferencias(memoria({ "geolume.acessibilidade": estranho })), PREFERENCIAS_PADRAO);
});

test("armazenamento bloqueado não quebra: lê o padrão e salvar não lança", () => {
  assert.deepEqual(lerPreferencias(quebrado), PREFERENCIAS_PADRAO);
  assert.doesNotThrow(() => salvarPreferencias(quebrado, { texto: "115", contraste: false, foco: false }));
  assert.deepEqual(lerPreferencias(null), PREFERENCIAS_PADRAO);
});

test("aplicarPreferencias marca a raiz com data-attributes e limpa os desligados", () => {
  const root = { dataset: {} };
  aplicarPreferencias(root, { texto: "130", contraste: true, foco: true });
  assert.deepEqual({ ...root.dataset }, { texto: "130", contraste: "alto", foco: "visivel" });
  aplicarPreferencias(root, PREFERENCIAS_PADRAO);
  assert.deepEqual({ ...root.dataset }, {});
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
