// Cliente HTTP da API do worker. `fetch` injetável para testes.

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status; // 0 = falha de rede
  }
}

const CSRF_HEADER = "X-GeoLume-CSRF";

/**
 * `onUnauthorized` é chamado quando a sessão não vale mais (401), exceto no login,
 * onde 401 significa credencial errada.
 */
export function createApi(fetchImpl = globalThis.fetch.bind(globalThis), { onUnauthorized } = {}) {
  /** `text: true` devolve o corpo como texto e `blob: true` como Blob (bytes intactos) em caso de
   *  sucesso; erros seguem o formato JSON da API. */
  async function request(url, init = {}, { text = false, blob = false, isLogin = false } = {}) {
    let response;
    if (init.method === "POST" || init.method === "DELETE") {
      // Todo POST/DELETE leva o header próprio: formulário de outro site não consegue enviá-lo.
      init = { ...init, headers: { ...init.headers, [CSRF_HEADER]: "1" } };
    }
    try {
      response = await fetchImpl(url, init);
    } catch {
      throw new ApiError("API indisponível", 0);
    }
    if ((text || blob) && response.ok) {
      try {
        return await (blob ? response.blob() : response.text());
      } catch {
        throw new ApiError("API indisponível", 0);
      }
    }
    let body = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (!response.ok) {
      if (response.status === 401 && !isLogin) onUnauthorized?.();
      const detail = body?.detail;
      throw new ApiError(typeof detail === "string" ? detail : `HTTP ${response.status}`, response.status);
    }
    return body ?? {};
  }

  return {
    health: () => request("/health"),
    login: (email, password) =>
      request(
        "/auth/login",
        { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) },
        { isLogin: true },
      ),
    logout: () => request("/auth/logout", { method: "POST" }),
    me: () => request("/auth/me"),
    /** Troca a foto de perfil; devolve { avatar: url versionada }. */
    enviarAvatar(foto) {
      const form = new FormData();
      form.append("foto", foto, foto.name);
      return request("/auth/me/avatar", { method: "POST", body: form });
    },
    removerAvatar: () => request("/auth/me/avatar", { method: "DELETE" }),
    /** Catálogo de camadas e estilos; 401 passa pelo onUnauthorized como qualquer outra rota. */
    getCamadas: () => request("/camadas"),
    /** prancha: { fields: [[campo, valor]], logo: File | null }; sem ela, só o GeoJSON vai.
     *  periodos: { inicial, final } (File), só no Comparativo. */
    enqueue(file, { fields = [], logo = null, periodos = null } = {}) {
      const form = new FormData();
      form.append("file", file, file.name);
      for (const [campo, valor] of fields) form.append(campo, valor);
      if (logo) form.append("logo", logo, logo.name);
      if (periodos) {
        for (const qual of ["inicial", "final"]) form.append(`periodo_${qual}`, periodos[qual], periodos[qual].name);
      }
      return request("/jobs/async", { method: "POST", body: form });
    },
    getJob: (taskId) => request(`/jobs/${encodeURIComponent(taskId)}`),
    getResult: (taskId) => request(`/jobs/${encodeURIComponent(taskId)}/files/resultado`),
    getInput: (taskId) => request(`/jobs/${encodeURIComponent(taskId)}/input`, undefined, { text: true }),
    /** GeoJSON original do job, com os mesmos bytes, para uma nova versão. */
    getInputArquivo: (taskId) => request(`/jobs/${encodeURIComponent(taskId)}/input`, undefined, { blob: true }),
    /** Logo do job (PNG já normalizado pelo servidor). */
    getLogo: (taskId) => request(`/jobs/${encodeURIComponent(taskId)}/logo`, undefined, { blob: true }),
    /** GeoJSON de um ano do Comparativo ("inicial" ou "final"), com os mesmos bytes. */
    getPeriodo: (taskId, qual) => request(`/jobs/${encodeURIComponent(taskId)}/periodos/${qual}`, undefined, { blob: true }),
    async listJobs(limit = 20) {
      const body = await request(`/jobs?limit=${limit}`);
      return Array.isArray(body.jobs) ? body.jobs : [];
    },
  };
}
