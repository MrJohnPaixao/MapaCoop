// mapa.js — mapa claro (direção C · Híbrido) sobre MapLibre GL (global `maplibregl`).
// Fontes próprias (municípios, contexto UF, áreas dissolvidas por cooperativa);
// do mapa base CARTO Positron entram só rios/lagos, se carregar (offline: sem eles).
// Seleção via feature-state; rótulo/marcador do selecionado em DOM (sem glyphs remotos).

const CULTURAS = "90729369";
const LARGURA_DESKTOP = 900;
const PAINEL_DESKTOP = 380;
const FRACAO_SHEET = 0.45;
const MARGEM = 24;
const ZOOM_MUNICIPIO = 10;
const ESTILO_BASE = "https://basemaps.cartocdn.com/gl/positron-nolabels-gl-style/style.json";
const PREFIXO_BASE = "base-";

const TOKENS_PADRAO = {
  "--mapa-fundo": "#BCCBD9",
  "--mapa-terra": "#F1EFE6",
  "--mapa-uf-linha": "#A3AC9C",
  "--mapa-municipio": "#E4E9DA",
  "--mapa-divisa": "#FFFFFF",
  "--sicredi-verde": "#64C832",
  "--sicredi-verde-escuro": "#146E37",
  "--sicredi-verde-claro": "#B9E4A0",
  "--lu-bg": "#0A0F1E",
  "--lu-lima": "#C8FF00",
  "--fonte-corpo": '"Inter", system-ui, sans-serif',
};

function lerTokens() {
  const estilo = getComputedStyle(document.documentElement);
  const t = {};
  for (const [nome, padrao] of Object.entries(TOKENS_PADRAO)) {
    t[nome] = estilo.getPropertyValue(nome).trim() || padrao;
  }
  return t;
}

function unirBbox(lista) {
  let w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;
  for (const b of lista) {
    if (!Array.isArray(b) || b.length !== 4) continue;
    w = Math.min(w, b[0]); s = Math.min(s, b[1]);
    e = Math.max(e, b[2]); n = Math.max(n, b[3]);
  }
  return Number.isFinite(w) ? [[w, s], [e, n]] : null;
}

// Faixa ocupada pela busca + atalhos no topo (aprox.; ver css/app.css).
const TOPO_MOBILE = 132;
const TOPO_DESKTOP = 24;
const AREA_MINIMA = 96; // px de mapa sempre livres em cada eixo

const reduzMovimento = () =>
  typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

// Padding do enquadramento conforme o painel; limitado ao tamanho do container
// (fitBounds com padding maior que o mapa falha ou enquadra errado).
function paddingPainel(container, painelAberto) {
  const largura = container.clientWidth || window.innerWidth;
  const altura = container.clientHeight || window.innerHeight;
  const desktop = window.innerWidth >= LARGURA_DESKTOP;
  const p = { top: MARGEM + (desktop ? TOPO_DESKTOP : TOPO_MOBILE), right: MARGEM, bottom: MARGEM, left: MARGEM };
  if (painelAberto) {
    if (desktop) p.right += PAINEL_DESKTOP;
    else p.bottom += Math.round(altura * FRACAO_SHEET);
  }
  const limitar = (a, b, total) => {
    const livre = total - AREA_MINIMA;
    const soma = p[a] + p[b];
    if (soma <= livre) return;
    const f = Math.max(livre, 0) / soma;
    p[a] = Math.floor(p[a] * f);
    p[b] = Math.floor(p[b] * f);
  };
  limitar("top", "bottom", altura);
  limitar("left", "right", largura);
  return p;
}

// Cópias leves das coleções com propriedades injetadas (geometria compartilhada).
function prepararMunicipios(geo, municipios) {
  return {
    type: "FeatureCollection",
    features: geo.features.map((f) => ({
      ...f,
      properties: {
        ...f.properties,
        culturas: municipios[String(f.id)]?.culturas_oficial === true,
        agencia: (municipios[String(f.id)]?.coops?.[CULTURAS] ?? 0) > 0,
      },
    })),
  };
}

function prepararAreas(geo, cooperativas) {
  return {
    type: "FeatureCollection",
    features: geo.features.map((f) => ({
      ...f,
      properties: { ...f.properties, cor: cooperativas[f.properties.cnpj]?.cor || "#7A8A80" },
    })),
  };
}

// Pontos (centro do município) onde a Culturas tem agência; `n` = nº de agências.
function prepararAgencias(municipios) {
  const features = [];
  for (const [id, m] of Object.entries(municipios)) {
    const n = m.coops?.[CULTURAS] ?? 0;
    if (n > 0 && Array.isArray(m.centro)) {
      features.push({ type: "Feature", id: Number(id), geometry: { type: "Point", coordinates: m.centro }, properties: { n } });
    }
  }
  return { type: "FeatureCollection", features };
}

// Alfinete desenhado em canvas (sem sprite remoto: funciona offline).
const ESCALA_PIN = 2;
function imagemAlfinete(cor, miolo) {
  const w = 22 * ESCALA_PIN, h = 30 * ESCALA_PIN;
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  const g = c.getContext("2d");
  g.scale(ESCALA_PIN, ESCALA_PIN);
  g.shadowColor = "rgba(10,15,30,.35)"; g.shadowBlur = 3; g.shadowOffsetY = 1;
  g.beginPath();
  g.moveTo(11, 28.5);
  g.bezierCurveTo(11, 28.5, 2, 18, 2, 11);
  g.arc(11, 11, 9, Math.PI, 0);
  g.bezierCurveTo(20, 18, 11, 28.5, 11, 28.5);
  g.closePath();
  g.fillStyle = cor; g.fill();
  g.shadowColor = "transparent";
  g.lineWidth = 1.5; g.strokeStyle = "#FFFFFF"; g.stroke();
  g.beginPath(); g.arc(11, 11, 3.6, 0, Math.PI * 2); g.fillStyle = miolo; g.fill();
  return { width: w, height: h, data: new Uint8Array(g.getImageData(0, 0, w, h).data.buffer) };
}

function criarMarcador(nome, tokens) {
  const el = document.createElement("div");
  el.className = "mapa-selecionado";
  el.style.cssText = "display:flex;flex-direction:column;align-items:center;pointer-events:none;";
  const rotulo = document.createElement("div");
  rotulo.textContent = nome;
  rotulo.style.cssText = [
    `background:${tokens["--lu-bg"]}`, "color:#FFFFFF", `font-family:${tokens["--fonte-corpo"]}`,
    "font-size:13px", "font-weight:600", "line-height:1", "padding:6px 10px",
    "border-radius:999px", "white-space:nowrap", "margin-bottom:6px",
    "box-shadow:0 2px 8px rgba(10,15,30,.25)",
  ].join(";");
  const ponto = document.createElement("div");
  ponto.style.cssText = [
    "width:14px", "height:14px", "border-radius:50%", `background:${tokens["--lu-lima"]}`,
    `border:2px solid ${tokens["--lu-bg"]}`, "box-shadow:0 0 0 3px rgba(200,255,0,.35)",
  ].join(";");
  el.append(rotulo, ponto);
  // âncora "bottom" com metade do ponto abaixo: o centro do ponto fica no `centro`.
  return new maplibregl.Marker({ element: el, anchor: "bottom", offset: [0, 9] });
}

export function criarMapa(container, dados, { aoTocarMunicipio } = {}) {
  const tk = lerTokens();
  const municipios = dados.municipios || {};
  const cooperativas = dados.cooperativas || {};
  const todos = unirBbox(Object.values(municipios).map((m) => m.bbox));

  const map = new maplibregl.Map({
    container,
    style: {
      version: 8,
      sources: {},
      layers: [{ id: "fundo", type: "background", paint: { "background-color": tk["--mapa-fundo"] } }],
    },
    bounds: todos || [[-58, -34], [-39, -14]],
    fitBoundsOptions: { padding: MARGEM },
    attributionControl: { compact: true },
    dragRotate: false,
    pitchWithRotate: false,
    canvasContextAttributes: { antialias: true },
  });
  map.touchZoomRotate.disableRotation();

  // Estado lógico (aplicado ao carregar e a cada mudança).
  let carregado = false;
  const pendentes = [];
  const quandoPronto = (fn) => (carregado ? fn() : pendentes.push(fn));
  let selecionado = null;
  let marcador = null;
  let outrasLigadas = false;
  let destacadas = [];

  function filtroOutras() {
    const base = ["all", ["==", ["get", "tipo"], "pacs"], ["!=", ["get", "cnpj"], CULTURAS]];
    if (outrasLigadas) return base;
    return [...base, ["in", ["get", "cnpj"], ["literal", destacadas]]];
  }

  function aplicarFiltrosCoops() {
    const outras = filtroOutras();
    map.setFilter("areas-coops-fill", outras);
    map.setFilter("areas-contorno", [
      "any",
      ["all", ["==", ["get", "tipo"], "oficial"], ["==", ["get", "cnpj"], CULTURAS]],
      outras,
    ]);
  }

  map.on("load", () => {
    map.addSource("contexto", { type: "geojson", data: dados.geo.contexto });
    map.addSource("municipios", {
      type: "geojson",
      data: prepararMunicipios(dados.geo.municipios, municipios),
      // feature.id já é numérico (id7)
    });
    map.addSource("areas", { type: "geojson", data: prepararAreas(dados.geo.areas, cooperativas) });
    map.addSource("agencias", { type: "geojson", data: prepararAgencias(municipios) });
    map.addImage("alfinete", imagemAlfinete(tk["--sicredi-verde-escuro"], "#FFFFFF"), { pixelRatio: ESCALA_PIN });

    // Brasil inteiro (todas as UFs) como "terra"; o fundo faz o papel de mar/exterior.
    map.addLayer({
      id: "brasil-fill",
      type: "fill",
      source: "contexto",
      paint: { "fill-color": tk["--mapa-terra"] },
    });
    map.addLayer({
      id: "contexto",
      type: "line",
      source: "contexto",
      layout: { "line-join": "round" },
      paint: { "line-color": tk["--mapa-uf-linha"], "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.6, 10, 1.6] },
    });
    map.addLayer({
      id: "municipios-fill",
      type: "fill",
      source: "municipios",
      paint: { "fill-color": tk["--mapa-municipio"], "fill-antialias": false },
    });
    map.addLayer({
      id: "areas-coops-fill",
      type: "fill",
      source: "areas",
      filter: filtroOutras(),
      paint: { "fill-color": ["get", "cor"], "fill-opacity": 0.18, "fill-antialias": false },
    });
    map.addLayer({
      id: "culturas-oficial-fill",
      type: "fill",
      source: "municipios",
      filter: ["==", ["get", "culturas"], true],
      paint: { "fill-color": tk["--sicredi-verde-claro"], "fill-antialias": false },
    });
    // Destaque: municípios onde a Culturas tem agência (dentro ou fora da área oficial).
    map.addLayer({
      id: "culturas-agencia-fill",
      type: "fill",
      source: "municipios",
      filter: ["==", ["get", "agencia"], true],
      paint: { "fill-color": tk["--sicredi-verde"], "fill-opacity": 0.85, "fill-antialias": false },
    });
    map.addLayer({
      id: "municipios-linha",
      type: "line",
      source: "municipios",
      layout: { "line-join": "round" },
      paint: {
        "line-color": tk["--mapa-divisa"],
        "line-width": ["interpolate", ["linear"], ["zoom"], 5, 0.5, 8, 0.9, 12, 1.6],
      },
    });
    map.addLayer({
      id: "areas-contorno",
      type: "line",
      source: "areas",
      layout: { "line-join": "round" },
      paint: {
        "line-color": ["case", ["==", ["get", "cnpj"], CULTURAS], tk["--sicredi-verde-escuro"], ["get", "cor"]],
        "line-width": ["case", ["==", ["get", "cnpj"], CULTURAS], 2, 1.5],
      },
    });
    map.addLayer({
      id: "selecionado-fill",
      type: "fill",
      source: "municipios",
      paint: {
        "fill-color": tk["--lu-bg"],
        "fill-opacity": ["case", ["boolean", ["feature-state", "selecionado"], false], 0.7, 0],
      },
    });
    map.addLayer({
      id: "agencias-alfinete",
      type: "symbol",
      source: "agencias",
      layout: {
        "icon-image": "alfinete",
        "icon-anchor": "bottom",
        "icon-size": ["interpolate", ["linear"], ["zoom"], 4, 0.55, 7, 0.8, 10, 1],
        "icon-allow-overlap": true,
        "icon-ignore-placement": true,
      },
    });
    aplicarFiltrosCoops();

    // Tocar no alfinete abre o município (o alfinete fica por cima do polígono).
    map.on("click", "agencias-alfinete", (e) => {
      const f = e.features && e.features[0];
      if (f && f.id != null && aoTocarMunicipio) { e.preventDefault(); aoTocarMunicipio(String(f.id)); }
    });
    map.on("mouseenter", "agencias-alfinete", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "agencias-alfinete", () => { map.getCanvas().style.cursor = ""; });

    map.on("click", "municipios-fill", (e) => {
      if (e.defaultPrevented) return;
      const f = e.features && e.features[0];
      if (f && f.id != null && aoTocarMunicipio) aoTocarMunicipio(String(f.id));
    });
    map.on("mouseenter", "municipios-fill", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "municipios-fill", () => { map.getCanvas().style.cursor = ""; });

    carregado = true;
    pendentes.splice(0).forEach((fn) => fn());
    tentarMapaBase();
  });

  // Mapa base opcional: só entra se um tile de teste carregar; nunca quebra o mapa.
  async function tentarMapaBase() {
    if (typeof navigator !== "undefined" && navigator.onLine === false) return;
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 5000);
      const r = await fetch(ESTILO_BASE, { signal: ctrl.signal });
      clearTimeout(timer);
      if (!r.ok) return;
      const estilo = await r.json();
      // Só a água (mar recortado, lagos, rios), na cor do fundo: o resto do mapa
      // base (uso do solo, vias) deixava tudo acinzentado. Sem símbolos/glyphs.
      for (const [id, fonte] of Object.entries(estilo.sources || {})) {
        if (fonte.type === "vector") map.addSource(PREFIXO_BASE + id, fonte);
      }
      for (const camada of estilo.layers || []) {
        if (!map.getSource(PREFIXO_BASE + camada.source)) continue;
        const camadaFonte = camada["source-layer"];
        if (camadaFonte !== "water" && camadaFonte !== "waterway") continue;
        if (camada.type !== "fill" && camada.type !== "line") continue;
        const paint = camada.type === "fill"
          ? { "fill-color": tk["--mapa-fundo"] }
          : { "line-color": tk["--mapa-fundo"], "line-width": camada.paint?.["line-width"] ?? 1 };
        map.addLayer({ ...camada, id: PREFIXO_BASE + camada.id, source: PREFIXO_BASE + camada.source, paint }, "contexto");
      }
    } catch {
      /* offline, bloqueado ou estilo inesperado: fica o fundo sólido */
    }
  }

  // Falhas de tile do mapa base (perda de rede no meio do uso) não devem poluir o console.
  map.on("error", (e) => {
    if (e && typeof e.sourceId === "string" && e.sourceId.startsWith(PREFIXO_BASE)) return;
    console.error(e && e.error ? e.error : e);
  });

  // Enquadramento atual (seleção ou região), reaplicado quando o painel abre/fecha,
  // a tela cruza 900px, gira ou muda de altura — a menos que o usuário tenha
  // movido o mapa depois.
  let painelAberto = false;
  let ultimoEnquadre = null;
  let ultimoZoomMax = 13;
  let usuarioMoveu = false;
  let eraDesktop = window.innerWidth >= LARGURA_DESKTOP;
  let alturaAnterior = container.clientHeight;
  let timerResize = null;

  function ajustar(bounds, duration, maxZoom = 13) {
    ultimoEnquadre = bounds;
    ultimoZoomMax = maxZoom;
    usuarioMoveu = false;
    map.fitBounds(bounds, {
      padding: paddingPainel(container, painelAberto),
      duration: reduzMovimento() ? 0 : duration,
      maxZoom,
    });
  }

  function reenquadrar() {
    if (ultimoEnquadre && !usuarioMoveu) ajustar(ultimoEnquadre, 400, ultimoZoomMax);
  }

  map.on("movestart", (e) => { if (e && e.originalEvent) usuarioMoveu = true; });
  // Debounce: a barra de endereço do celular e a rotação disparam vários resizes.
  function aoRedimensionar() {
    clearTimeout(timerResize);
    timerResize = setTimeout(() => {
      const desktop = window.innerWidth >= LARGURA_DESKTOP;
      const altura = container.clientHeight;
      if (desktop === eraDesktop && altura === alturaAnterior) return;
      eraDesktop = desktop;
      alturaAnterior = altura;
      reenquadrar();
    }, 200);
  }
  map.on("resize", aoRedimensionar);
  window.addEventListener("orientationchange", () => { map.resize(); aoRedimensionar(); });

  // { reenquadrar: false } quando um focar() vem logo em seguida (evita dois enquadres).
  function definirPainel(aberto, { reenquadrar: refazer = true } = {}) {
    if (!!aberto === painelAberto) return;
    painelAberto = !!aberto;
    if (refazer) reenquadrar();
  }

  function limparFoco() {
    quandoPronto(() => {
      if (selecionado != null) map.setFeatureState({ source: "municipios", id: selecionado }, { selecionado: false });
      selecionado = null;
    });
    if (marcador) { marcador.remove(); marcador = null; }
  }

  function focar(id) {
    const m = municipios[String(id)];
    if (!m) return;
    limparFoco();
    const num = Number(id);
    quandoPronto(() => {
      selecionado = num;
      map.setFeatureState({ source: "municipios", id: num }, { selecionado: true });
    });
    if (Array.isArray(m.centro)) marcador = criarMarcador(m.nome, tk).setLngLat(m.centro).addTo(map);
    // zoom máx. 10: o município aparece com vizinhança (contexto da área).
    if (Array.isArray(m.bbox)) ajustar([[m.bbox[0], m.bbox[1]], [m.bbox[2], m.bbox[3]]], 900, ZOOM_MUNICIPIO);
  }

  function destacarCoops(cnpjs) {
    destacadas = (cnpjs || []).map(String).filter((c) => c !== CULTURAS);
    quandoPronto(aplicarFiltrosCoops);
  }

  function mostrarOutrasCoops(ligar) {
    outrasLigadas = !!ligar;
    quandoPronto(aplicarFiltrosCoops);
  }

  function enquadrar(regiao) {
    const lista = Object.values(municipios)
      .filter((m) => regiao === "tudo" || m.regiao_culturas === regiao)
      .map((m) => m.bbox);
    const b = unirBbox(lista);
    if (b) ajustar(b, 900);
  }

  return { focar, limparFoco, destacarCoops, mostrarOutrasCoops, enquadrar, definirPainel, instancia: map };
}
