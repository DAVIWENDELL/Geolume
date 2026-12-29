// Mapa da pré-visualização: única camada que conhece o Leaflet (global `L`).
// Criado só na primeira geometria, para não baixar tiles à toa. O polígono não depende
// dos tiles: sem mapa-base ou com os tiles falhando, a geometria continua desenhada.
// Camadas e estilos vêm só do catálogo (GET /camadas); sem catálogo, nenhum tile é pedido.
import { CATALOGO_VAZIO, atribuicaoHtml, camadaAtivavel, withBase } from "./layers.js";
import { PRANCHA_PADRAO, polygonStyle, validateAlfa } from "./prancha.js";

// Mapa-base e polígono em panes próprias: a ordem do catálogo decide quem fica por cima,
// e o mapa-base nunca passa do polígono (tilePane do Leaflet = 200, overlayPane = 400).
const PANE_BASE = "geolume-base";
const PANE_POLIGONO = "geolume-poligono";
const PANE_COBERTURA = "geolume-cobertura"; // Comparativo: entre o mapa-base e o polígono
const Z_BASE = 200;
const Z_POLIGONO = 400;
const Z_COBERTURA = 300;
const CLASSE = "geolume-poligono";

const catalogoOuVazio = (catalogo) => (Array.isArray(catalogo?.camadas) ? catalogo : CATALOGO_VAZIO);
const ordemDe = (camada) => (Number.isFinite(camada?.ordem) ? camada.ordem : 0);

/** Mapa-base inicial: o primeiro raster ativável na ordem do catálogo; senão, o primeiro ativável. */
function baseInicial(catalogo) {
  const bases = catalogo.camadas.filter((c) => c.grupo === "base" && camadaAtivavel(c));
  const ordenadas = [...bases].sort((a, b) => ordemDe(a) - ordemDe(b));
  return (ordenadas.find((c) => c.tipo === "raster") ?? ordenadas[0])?.id ?? null;
}

/**
 * onChange({ visible, view, tilesFailed }) roda a cada mudança, para o painel e a legenda.
 * view = { base, polygon, opacity } vale para todas as geometrias até o reset; opacity é o
 * alfa da prancha (0–1). catalogo: o de parseCatalogo; até ele chegar (setCatalogo), nenhum tile.
 * onMove({ center, zoom }) avisa cada mudança de vista, para outro mapa acompanhar.
 * onZoom(nível | null) acompanha o zoom; rodaDoMouse() diz, ao criar o mapa, se a roda dá zoom.
 */
export function createMapView(
  container,
  { leaflet, onChange = () => {}, onZoom = () => {}, onMove = () => {}, rodaDoMouse = () => false, catalogo = CATALOGO_VAZIO } = {},
) {
  const lib = () => leaflet ?? globalThis.L;
  let cat = catalogoOuVazio(catalogo);
  let map = null;
  let tiles = null;
  let layer = null;
  let cobertura = []; // [{ cor, geometry }] do Comparativo
  let camadaCobertura = null;
  let bounds = null;
  let prancha = { ...PRANCHA_PADRAO };
  const viewPadrao = () => ({ base: baseInicial(cat), polygon: true, opacity: PRANCHA_PADRAO.alfa_preenchimento });
  let view = viewPadrao();
  let baseEscolhida = false; // o usuário trocou o mapa-base: catálogo novo não passa por cima
  let tilesFailed = false;
  let reserva = null; // margens do mapa (0–1) até a área sem quadros do modelo em cima (margensLivres)
  let enquadrado = false; // ninguém mexeu no mapa desde o último enquadramento

  // Arrastar, clicar no zoom, rolar ou usar o teclado: a partir daí a posição é do usuário.
  for (const tipo of ["pointerdown", "wheel", "keydown"]) {
    container.addEventListener?.(tipo, () => { enquadrado = false; }, { passive: true });
  }

  const state = () => ({ visible: !container.hidden, view: { ...view }, tilesFailed });
  const changed = () => onChange(state());
  const estilo = () => polygonStyle(prancha, cat.estilos);
  const camadaBase = () => cat.camadas.find((c) => c.id === view.base && c.grupo === "base") ?? null;

  function pane(name, zIndex) {
    const element = map.getPane(name) ?? map.createPane(name);
    element.style.zIndex = String(zIndex);
  }

  function applyBase() {
    tiles?.remove();
    tiles = null;
    tilesFailed = false;
    const camada = camadaBase();
    // Só raster disponível com https; o resto (inclusive "nenhum") não pede nada à rede.
    if (!map || !camadaAtivavel(camada) || camada.tipo !== "raster") return;
    try {
      pane(PANE_BASE, Math.min(Z_BASE + ordemDe(camada), Z_COBERTURA - 1));
      const current = lib().tileLayer(camada.url, {
        pane: PANE_BASE,
        maxZoom: camada.max_zoom ?? undefined,
        attribution: atribuicaoHtml(camada.fonte?.atribuicao),
      });
      current.on("tileerror", () => {
        if (tiles !== current || tilesFailed) return; // erro de uma camada já trocada
        tilesFailed = true;
        changed();
      });
      tiles = current.addTo(map);
    } catch {
      tiles = null;
      tilesFailed = true; // mesmo aviso de tiles indisponíveis; o polígono segue
    }
  }

  /** Descarta mapa e camadas (inclusive um mapa criado pela metade); as escolhas ficam. */
  function discard() {
    try {
      layer?.remove();
      camadaCobertura?.remove();
      tiles?.remove();
      map?.remove();
    } catch {
      // Leaflet em estado inconsistente: basta soltar as referências.
    }
    map = tiles = layer = camadaCobertura = bounds = null;
    tilesFailed = false;
    container.hidden = true;
    onZoom(null);
  }

  /** Margens reservadas em px. */
  const reservado = () => {
    const [w, h] = [container.clientWidth || 0, container.clientHeight || 0];
    return {
      cima: Math.round(h * reserva.cima), baixo: Math.round(h * reserva.baixo),
      esquerda: Math.round(w * reserva.esquerda), direita: Math.round(w * reserva.direita),
    };
  };

  function enquadrar(opcoes = {}) {
    let margem = { padding: [24, 24] };
    if (reserva) {
      const r = reservado();
      margem = { paddingTopLeft: [24 + r.esquerda, 24 + r.cima], paddingBottomRight: [24 + r.direita, 24 + r.baixo] };
    }
    map.fitBounds(bounds, { ...margem, maxZoom: 18, ...opcoes });
    enquadrado = true;
  }

  const pronto = () => Boolean(map && bounds && !container.hidden);

  function applyPolygon() {
    if (!layer) return;
    if (view.polygon) layer.addTo(map);
    else layer.remove();
  }

  function applyCobertura() {
    camadaCobertura?.remove();
    camadaCobertura = null;
    if (!map || !cobertura.length) return;
    pane(PANE_COBERTURA, Z_COBERTURA);
    const features = cobertura.map(({ cor, geometry }) => ({ type: "Feature", properties: { cor }, geometry }));
    camadaCobertura = lib().geoJSON({ type: "FeatureCollection", features }, {
      pane: PANE_COBERTURA,
      interactive: false,
      style: ({ properties: { cor } }) => ({ color: cor, weight: 0.5, fillColor: cor, fillOpacity: 1 }),
    }).addTo(map);
  }

  /** Cores, espessura e alfa juntos, numa chamada só. */
  function applyStyle() {
    layer?.setStyle(estilo());
  }

  return {
    get available() {
      return Boolean(lib());
    },

    get state() {
      return state();
    },

    /** Desenha só a geometria (sem propriedades) e enquadra; false se o Leaflet não carregou ou falhou. */
    show(geometry, nextBounds) {
      const L = lib();
      if (!L) return false;
      try {
        container.hidden = false;
        if (!map) {
          map = L.map(container, { scrollWheelZoom: rodaDoMouse() });
          map.on?.("zoomend", () => onZoom(map.getZoom()));
          map.on?.("moveend", () => map && !container.hidden && onMove({ center: map.getCenter(), zoom: map.getZoom() }));
          const poligono = cat.camadas.find((c) => c.id === "poligono");
          pane(PANE_POLIGONO, Z_POLIGONO + Math.max(0, ordemDe(poligono)));
          applyBase();
        }
        applyCobertura();
        layer?.remove();
        layer = L.geoJSON(geometry, { pane: PANE_POLIGONO, style: { className: CLASSE, ...estilo() }, interactive: false });
        bounds = nextBounds;
        applyPolygon();
        map.invalidateSize();
        // Sem animação: um redimensionamento no meio dela deixaria o polígono fora da vista.
        enquadrar({ animate: false });
        if (map.getZoom) onZoom(map.getZoom()); // mesmo nível de antes não dispara zoomend
      } catch {
        discard(); // a tela segue sem mapa, como se o Leaflet não tivesse carregado
        changed();
        return false;
      }
      changed();
      return true;
    },

    /** Catálogo novo (ou CATALOGO_VAZIO quando GET /camadas falha): mapa-base e estilo refeitos. */
    setCatalogo(next) {
      cat = catalogoOuVazio(next);
      if (!baseEscolhida || !camadaAtivavel(camadaBase())) view = { ...view, base: baseInicial(cat) };
      applyBase();
      applyStyle();
      changed();
    },

    /** Troca o mapa-base; false para camada desconhecida ou não ativável (nada é pedido). */
    setBase(id) {
      const next = withBase(view, id, cat);
      if (next === view) return false;
      view = next;
      baseEscolhida = true;
      applyBase();
      changed();
      return true;
    },

    setPolygonVisible(visible) {
      view = { ...view, polygon: Boolean(visible) };
      applyPolygon();
      changed();
    },

    /** Prancha do job ({ estilo, cor_contorno, cor_preenchimento, alfa_preenchimento }); o que
     *  estiver fora da regra cai no padrão, e o contorno fica sempre opaco. */
    setStyle(next) {
      const alfa = validateAlfa(next?.alfa_preenchimento);
      prancha = { ...next };
      view = { ...view, opacity: alfa.ok ? alfa.value : PRANCHA_PADRAO.alfa_preenchimento };
      applyStyle();
      changed();
    },

    /** Áreas classificadas de um ano ([{ cor, geometry }]), desenhadas no próximo show(). */
    setCobertura(feicoes) {
      cobertura = feicoes ?? [];
      if (!cobertura.length) applyCobertura();
    },

    /** Vai para a vista do outro mapa do Comparativo; nada muda se já estiver nela (a menos de 1 px). */
    acompanhar({ center, zoom }) {
      if (!pronto()) return;
      if (map.getZoom() === zoom) {
        const [a, b] = [map.project(map.getCenter()), map.project(center)];
        if (Math.hypot(a.x - b.x, a.y - b.y) < 1) return;
      }
      map.setView(center, zoom, { animate: false });
      enquadrado = false;
    },

    /** Enquadra a geometria atual (mesmo com o polígono oculto). */
    fit() {
      if (!pronto()) return false;
      try {
        enquadrar();
      } catch {
        return false;
      }
      return true;
    },

    /** Leva a geometria para o meio do mapa sem mudar o zoom. */
    center() {
      if (!pronto()) return false;
      const [[sul, oeste], [norte, leste]] = bounds;
      const meio = [(sul + norte) / 2, (oeste + leste) / 2];
      // Com quadros sobre o mapa, o meio é o da área livre.
      const r = reserva && reservado();
      map.panTo(r ? map.unproject(map.project(meio).add([(r.direita - r.esquerda) / 2, (r.baixo - r.cima) / 2])) : meio);
      enquadrado = false;
      return true;
    },

    /** Um passo de zoom: positivo aproxima, negativo afasta. */
    zoomBy(passo) {
      if (!pronto()) return false;
      if (passo > 0) map.zoomIn();
      else map.zoomOut();
      enquadrado = false;
      return true;
    },

    /** Margens até a área sem quadros em cima (margensLivres) ou null: o enquadramento usa só essa área. */
    setReserva(margens) {
      if (JSON.stringify(margens) === JSON.stringify(reserva)) return;
      reserva = margens;
      this.resize();
    },

    /** O contêiner mudou de tamanho (painel aberto ou fechado): se ninguém mexeu no mapa, enquadra de novo. */
    resize() {
      if (!pronto()) return;
      map.invalidateSize({ animate: false });
      if (enquadrado) enquadrar({ animate: false });
    },

    clear() {
      layer?.remove();
      camadaCobertura?.remove();
      layer = camadaCobertura = null;
      bounds = null;
      container.hidden = true;
      onZoom(null);
      changed();
    },

    /** Logout: escolhas e estilo voltam ao padrão e o mapa é descartado (recriado na próxima geometria). */
    reset() {
      discard();
      cobertura = [];
      prancha = { ...PRANCHA_PADRAO };
      view = viewPadrao();
      baseEscolhida = false;
      changed();
    },
  };
}

/**
 * Os dois mapas do Comparativo com a interface de um só (createMapView). O principal responde pelo estado; o final só
 * aparece entre setComparacao({ inicial, final }) e setComparacao(null), com a mesma geometria e os mesmos comandos.
 */
export function createDualView(principal, final) {
  let comparando = false;
  const nosDois = (metodo) => (...args) => {
    const resposta = principal[metodo](...args);
    final[metodo](...args);
    return resposta;
  };
  const comandos = ["setCatalogo", "setBase", "setPolygonVisible", "setStyle", "fit", "center", "zoomBy", "setReserva",
    "resize", "clear", "reset"];
  return {
    ...Object.fromEntries(comandos.map((metodo) => [metodo, nosDois(metodo)])),
    get available() {
      return principal.available;
    },
    get state() {
      return principal.state;
    },
    setComparacao(coberturas) {
      comparando = Boolean(coberturas);
      principal.setCobertura(coberturas?.inicial ?? []);
      final.setCobertura(coberturas?.final ?? []);
    },
    show(geometry, bounds) {
      const ok = principal.show(geometry, bounds);
      if (ok && comparando) final.show(geometry, bounds);
      else final.clear();
      return ok;
    },
  };
}
