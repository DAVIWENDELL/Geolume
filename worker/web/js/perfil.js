// Menu do perfil: preferências de acessibilidade (guardadas só neste navegador) e checagem
// rápida da foto. A validação que vale é a do servidor (POST /auth/me/avatar).

const CHAVE = "geolume.acessibilidade";
const TAMANHOS = ["100", "115", "130"];
const FOTO_TIPOS = ["image/png", "image/jpeg"];
const FOTO_MAX_BYTES = 2 * 1024 * 1024;

export const PREFERENCIAS_PADRAO = Object.freeze({ texto: "100", contraste: false, foco: false });

/** Lê as preferências salvas; qualquer valor estranho (ou armazenamento bloqueado) vira o padrão. */
export function lerPreferencias(storage) {
  let salvo;
  try {
    salvo = JSON.parse(storage?.getItem(CHAVE) ?? "null");
  } catch {
    salvo = null;
  }
  if (!salvo || typeof salvo !== "object") return { ...PREFERENCIAS_PADRAO };
  return {
    texto: TAMANHOS.includes(salvo.texto) ? salvo.texto : PREFERENCIAS_PADRAO.texto,
    contraste: salvo.contraste === true,
    foco: salvo.foco === true,
  };
}

export function salvarPreferencias(storage, preferencias) {
  try {
    storage?.setItem(CHAVE, JSON.stringify(preferencias));
  } catch {
    // Janela privada ou dados do site bloqueados: a preferência vale só até recarregar.
  }
}

/** `root` é o <html>: o CSS reage a data-texto, data-contraste e data-foco. */
export function aplicarPreferencias(root, { texto, contraste, foco }) {
  if (texto && texto !== PREFERENCIAS_PADRAO.texto) root.dataset.texto = texto;
  else delete root.dataset.texto;
  if (contraste) root.dataset.contraste = "alto";
  else delete root.dataset.contraste;
  if (foco) root.dataset.foco = "visivel";
  else delete root.dataset.foco;
}

/** Mensagem de erro, ou null se a foto pode ser enviada. */
export function validarFoto(file) {
  if (!FOTO_TIPOS.includes(file.type)) return "A foto deve ser PNG ou JPEG.";
  if (file.size === 0) return "O arquivo da foto está vazio.";
  if (file.size > FOTO_MAX_BYTES) return "A foto deve ter no máximo 2 MB.";
  return null;
}

export function rotuloPapel(role) {
  return { admin: "Administrador", member: "Membro" }[role] ?? "";
}
