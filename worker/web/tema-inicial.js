// Tema antes da primeira pintura: script clássico no <head>, sem esperar os módulos.
// Só lê; quem valida, salva e aplica as demais preferências é perfil.js (mesma chave e mesmos valores).
try {
  const tema = JSON.parse(localStorage.getItem("geolume.acessibilidade") ?? "null")?.tema;
  if (tema === "escuro" || tema === "auto") document.documentElement.dataset.tema = tema;
} catch {
  // Dados do site bloqueados ou corrompidos: fica o claro, e perfil.js decide ao carregar.
}
