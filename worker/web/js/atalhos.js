// Atalhos de teclado do editor. As teclas de uma letra só valem fora de campos de texto e podem ser
// desligadas em Acessibilidade, no menu do perfil (WCAG 2.1.4). A lista da Ajuda sai daqui.

export const ATALHOS = Object.freeze([
  { acao: "processar", teclas: ["Ctrl", "Enter"], aria: "Control+Enter", descricao: "Processar (também de dentro de um campo)" },
  { acao: "projeto", teclas: ["P"], aria: "P", descricao: "Painel Projeto" },
  { acao: "modelos", teclas: ["M"], aria: "M", descricao: "Modelos de prancha" },
  { acao: "historico", teclas: ["H"], aria: "H", descricao: "Histórico" },
  { acao: "enquadrar", teclas: ["E"], aria: "E", descricao: "Enquadrar o polígono" },
  { acao: "previa", teclas: ["V"], aria: "V", descricao: "Pré-visualização (só a prancha)" },
  { acao: "ajuda", teclas: ["?"], aria: "Shift+?", descricao: "Ajuda e esta lista" },
].map(Object.freeze));

const LETRAS = { p: "projeto", m: "modelos", h: "historico", e: "enquadrar", v: "previa", "?": "ajuda" };
// Entradas que não recebem texto: uma letra nelas não é digitação.
const SEM_TEXTO = new Set(["checkbox", "radio", "button", "submit", "reset", "range", "color", "file", "image"]);

function recebeTexto(alvo) {
  if (!alvo) return false;
  if (alvo.isContentEditable) return true;
  const tag = String(alvo.tagName ?? "").toUpperCase();
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  return tag === "INPUT" && !SEM_TEXTO.has(String(alvo.type ?? "").toLowerCase());
}

/** Ação do atalho para um evento de teclado, ou null. Não olha a preferência nem o estado da tela. */
export function acaoDoAtalho(evento) {
  const comando = evento.ctrlKey || evento.metaKey;
  if (evento.key === "Enter") return comando && !evento.altKey && !evento.shiftKey ? "processar" : null;
  if (comando || evento.altKey || evento.repeat || recebeTexto(evento.target)) return null;
  const tecla = String(evento.key ?? "");
  return tecla.length === 1 ? LETRAS[tecla.toLowerCase()] ?? null : null;
}
