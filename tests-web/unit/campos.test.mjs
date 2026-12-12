import { test } from "node:test";
import assert from "node:assert/strict";
import { ICONE_STATUS, marcarInvalido } from "../../worker/web/js/render.js";

function campo(attrs = {}) {
  const a = { ...attrs };
  return {
    a,
    getAttribute: (k) => (k in a ? a[k] : null),
    setAttribute: (k, v) => { a[k] = String(v); },
    removeAttribute: (k) => { delete a[k]; },
  };
}

test("campo com erro ganha aria-invalid e a mensagem em aria-describedby; corrigido, volta ao que era", () => {
  const c = campo({ "aria-describedby": "dica-projeto" });
  marcarInvalido(c, true, "prancha-message");
  assert.deepEqual(c.a, { "aria-describedby": "dica-projeto prancha-message", "aria-invalid": "true" });
  marcarInvalido(c, true, "prancha-message"); // repetir não duplica
  assert.equal(c.a["aria-describedby"], "dica-projeto prancha-message");
  marcarInvalido(c, false, "prancha-message");
  assert.deepEqual(c.a, { "aria-describedby": "dica-projeto" });
});

test("campo sem descrição anterior fica sem aria-describedby depois de corrigido", () => {
  const c = campo();
  marcarInvalido(c, true, "login-message");
  assert.deepEqual(c.a, { "aria-describedby": "login-message", "aria-invalid": "true" });
  marcarInvalido(c, false, "login-message");
  assert.deepEqual(c.a, {});
});

test("cada estado do job tem um ícone do conjunto local, além do texto", () => {
  assert.deepEqual(ICONE_STATUS, { queued: "clock", started: "loader-circle", completed: "circle-check", failed: "circle-x" });
});
