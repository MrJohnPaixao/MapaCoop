// Service Worker — MapaCoop v2 (PWA offline)
//
// Caches (todos com prefixo "mapacoop-"):
//   mapacoop-v2-<versao_dados>-<HASH_SHELL>  app shell + os 6 arquivos de data/v2
//                                            (um conjunto completo e consistente)
//   mapacoop-v2-estado                       ponteiro { cache } para o conjunto atual
//   mapacoop-v2-tiles                        basemap CARTO positron: tiles cache-first
//                                            (no máx. LIMITE_TILES, apara os mais
//                                            antigos); style.json/tiles.json
//                                            stale-while-revalidate
// Qualquer outro "mapacoop-*" (inclusive os da v1: mapacoop-lusystem-v7,
// mapacoop-tiles-v1) é apagado na ativação.
//
// Protocolo de atualização:
//   * App shell: cache-first. HASH_SHELL é o hash do conteúdo dos arquivos de
//     APP_SHELL (gerado por `npm run sw:hash`; tests/js/sw.test.js falha se estiver
//     desatualizado). Mudou o shell → muda o sw.js → o navegador instala este SW,
//     que monta um conjunto novo; a página recebe "controllerchange" e oferece
//     "Atualizar".
//   * Dados: a página lê data/v2/* do conjunto atual (stale) e o SW revalida só o
//     meta.json na rede. Se versao_dados mudou, envia {tipo:"dados-novos", versao}.
//     A página, ao tocar "Atualizar", envia {tipo:"atualizar-dados"}; o SW monta um
//     conjunto NOVO inteiro — shell e dados — da rede (cache:"reload"), confere que os 6 arquivos têm a
//     mesma versao_dados, troca o ponteiro e responde {tipo:"dados-prontos"} (ou
//     {tipo:"dados-erro"}). Só então a página recarrega. Nunca há mistura.

// Gerado por `npm run sw:hash` (não editar à mão).
const HASH_SHELL = "41d30a5c07fa";
const PREFIXO = "mapacoop-";
const CACHE_ESTADO = "mapacoop-v2-estado";
const CACHE_TILES = "mapacoop-v2-tiles";
const CHAVE_PONTEIRO = "./__cache-atual";
const LIMITE_TILES = 3000; // ~ dezenas de MB de tiles vetoriais

const ARQUIVOS_DADOS = ["meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas"]
  .map((n) => `./data/v2/${n}.json`);

const APP_SHELL = [
  "./",
  "./index.html",
  "./manifest.json",
  "./css/tokens.css",
  "./css/app.css",
  "./js/app.js",
  "./js/busca.js",
  "./js/campo-busca.js",
  "./js/dados.js",
  "./js/dom.js",
  "./js/formatos.js",
  "./js/mapa.js",
  "./js/painel.js",
  "./js/proximidade.js",
  "./js/texto.js",
  "./js/veredito.js",
  "./lib/maplibre-gl.js",
  "./lib/maplibre-gl.css",
  "./fonts/orbitron-700.woff2",
  "./fonts/exo2-600.woff2",
  "./fonts/inter-var.woff2",
  "./icons/MapaCoop-icon.svg",
  "./icons/favicon-32.png",
  "./icons/favicon-16.png",
  "./icons/apple-touch-icon.png",
  "./icons/icon-72.png",
  "./icons/icon-96.png",
  "./icons/icon-128.png",
  "./icons/icon-144.png",
  "./icons/icon-152.png",
  "./icons/icon-192.png",
  "./icons/icon-384.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-192.png",
  "./icons/icon-maskable-512.png",
];

function nomeCache(versao) {
  return `mapacoop-v2-${versao}-${HASH_SHELL}`;
}

// Lista do pré-cache (função pura; exportada para os testes em Node).
function listaPrecache(versao) {
  void versao; // a lista é a mesma para qualquer versão; o nome do cache é que muda
  return [...APP_SHELL, ...ARQUIVOS_DADOS];
}

// Apaga as entradas mais antigas (Cache API lista em ordem de inserção) acima do limite.
async function apararCache(cache, limite = LIMITE_TILES) {
  const chaves = await cache.keys();
  for (const k of chaves.slice(0, Math.max(chaves.length - limite, 0))) await cache.delete(k);
}

// style.json e tiles.json mudam quando a CARTO publica; tiles (.mvt/.pbf) não.
function ehMetadadoBasemap(url) {
  return url.pathname.endsWith(".json");
}

globalThis.listaPrecache = listaPrecache;
globalThis.LIMITE_TILES_MAPACOOP = LIMITE_TILES;
globalThis.apararCacheMapaCoop = apararCache;
globalThis.ehMetadadoBasemapMapaCoop = ehMetadadoBasemap;
globalThis.nomeCacheMapaCoop = nomeCache;
globalThis.APP_SHELL_MAPACOOP = APP_SHELL;

// ------------------------------------------------------------------------
// Daqui para baixo só roda dentro de um Service Worker de verdade.

if (typeof self !== "undefined" && typeof self.addEventListener === "function" && "registration" in self) {
  const urlAbs = (rel) => new URL(rel, self.registration.scope).href;
  const META = urlAbs("./data/v2/meta.json");
  const DADOS = new Set(ARQUIVOS_DADOS.map(urlAbs));
  const SHELL = new Set(APP_SHELL.map(urlAbs));
  const INDEX = urlAbs("./index.html");
  const RAIZ = urlAbs("./");

  let atualMemo = null; // nome do cache atual (lido do ponteiro)

  async function lerPonteiro() {
    if (atualMemo) return atualMemo;
    const r = await caches.match(urlAbs(CHAVE_PONTEIRO), { cacheName: CACHE_ESTADO });
    if (!r) return null;
    try {
      const { cache } = await r.json();
      if (cache && (await caches.has(cache))) atualMemo = cache;
    } catch { /* ponteiro corrompido: trata como ausente */ }
    return atualMemo;
  }

  async function gravarPonteiro(cache) {
    const c = await caches.open(CACHE_ESTADO);
    await c.put(urlAbs(CHAVE_PONTEIRO), new Response(JSON.stringify({ cache }), {
      headers: { "Content-Type": "application/json" },
    }));
    atualMemo = cache;
  }

  async function versaoNaRede() {
    const r = await fetch(META, { cache: "no-store" });
    if (!r.ok) throw new Error(`meta.json: HTTP ${r.status}`);
    const v = (await r.json()).versao_dados;
    if (!v) throw new Error("meta.json sem versao_dados");
    return String(v);
  }

  async function versaoDoCache(nome) {
    const r = await caches.match(META, { cacheName: nome });
    if (!r) return null;
    try { return String((await r.json()).versao_dados); } catch { return null; }
  }

  // Confere que os 6 arquivos de dados do cache têm a mesma versao_dados.
  async function conferirDados(cache, versao) {
    for (const url of DADOS) {
      const r = await cache.match(url);
      if (!r) throw new Error(`faltou ${url}`);
      const v = (await r.json()).versao_dados;
      if (String(v) !== versao) throw new Error(`${url}: versao ${v} != ${versao}`);
    }
  }

  // Monta um conjunto completo para `versao`: shell e dados, tudo da rede
  // (cache:"reload"). Nunca escreve no conjunto em uso: se o nome coincide com o
  // atual (mesma versão de dados e mesmo HASH_SHELL), o conteúdo é o mesmo e nada
  // é refeito. Qualquer falha descarta o que foi montado.
  async function montarConjunto(versao) {
    const nome = nomeCache(versao);
    const atual = await lerPonteiro();
    if (nome === atual) return nome;
    const temp = `${nome}-montando-${Date.now()}`;
    try {
      const cache = await caches.open(temp);
      await Promise.all(listaPrecache(versao).map(async (rel) => {
        const url = urlAbs(rel);
        const r = await fetch(new Request(url, { cache: "reload" }));
        if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
        return cache.put(url, r);
      }));
      await conferirDados(cache, versao);
      // Copia o conjunto conferido para o nome definitivo (que não está em uso).
      await caches.delete(nome);
      const final = await caches.open(nome);
      for (const req of await cache.keys()) await final.put(req, await cache.match(req));
      return nome;
    } catch (err) {
      await caches.delete(nome); // incompleto ou inconsistente: descarta
      throw err;
    } finally {
      await caches.delete(temp);
    }
  }

  async function limparAntigos() {
    const manter = new Set([await lerPonteiro(), CACHE_ESTADO, CACHE_TILES]);
    const nomes = await caches.keys();
    await Promise.all(nomes
      .filter((n) => n.startsWith(PREFIXO) && !manter.has(n))
      .map((n) => caches.delete(n)));
  }

  async function avisar(msg) {
    const clientes = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const c of clientes) c.postMessage(msg);
  }

  let checando = null;
  function checarVersao() {
    if (checando) return checando;
    checando = (async () => {
      try {
        const atual = await lerPonteiro();
        const local = atual && (await versaoDoCache(atual));
        const remota = await versaoNaRede();
        if (local && remota !== local) await avisar({ tipo: "dados-novos", versao: remota });
      } catch { /* offline ou servidor fora: segue com o que tem */ }
      finally { checando = null; }
    })();
    return checando;
  }

  self.addEventListener("install", (e) => {
    e.waitUntil((async () => {
      const versao = await versaoNaRede();
      const nome = await montarConjunto(versao);
      await gravarPonteiro(nome);
      await self.skipWaiting(); // a página já carregou tudo na abertura; troca é segura
    })());
  });

  self.addEventListener("activate", (e) => {
    e.waitUntil((async () => {
      atualMemo = null;
      await limparAntigos();
      await self.clients.claim();
    })());
  });

  self.addEventListener("message", (e) => {
    if (!e.data || e.data.tipo !== "atualizar-dados") return;
    const responder = (msg) => (e.source ? e.source.postMessage(msg) : avisar(msg));
    e.waitUntil(atualizarDados().then(
      (versao) => responder({ tipo: "dados-prontos", versao }),
      (err) => responder({ tipo: "dados-erro", erro: String(err && err.message || err) })));
  });

  // Uma atualização por vez: várias abas pedindo compartilham a mesma promessa.
  let atualizando = null;
  function atualizarDados() {
    if (atualizando) return atualizando;
    atualizando = (async () => {
      try {
        const atual = await lerPonteiro();
        const remota = await versaoNaRede();
        if (!atual || remota !== (await versaoDoCache(atual))) {
          const nome = await montarConjunto(remota);
          await gravarPonteiro(nome);
          await limparAntigos();
        }
        return remota;
      } finally {
        atualizando = null;
      }
    })();
    return atualizando;
  }

  async function doConjunto(url) {
    const atual = await lerPonteiro();
    return atual ? caches.match(url, { cacheName: atual }) : undefined;
  }

  // Uma aparação por vez: rajadas de tiles não listam o cache em paralelo.
  let aparando = null;
  function apararTiles(cache) {
    if (!aparando) aparando = apararCache(cache).finally(() => { aparando = null; });
    return aparando;
  }

  self.addEventListener("fetch", (e) => {
    const req = e.request;
    if (req.method !== "GET") return;
    const url = new URL(req.url);

    // Basemap CARTO. style.json/tiles.json: stale-while-revalidate (o cache
    // responde já e a rede renova em segundo plano). Tiles: cache-first, com o
    // cache aparado a LIMITE_TILES entradas depois de cada gravação.
    if (url.hostname.endsWith("basemaps.cartocdn.com")) {
      e.respondWith((async () => {
        const cache = await caches.open(CACHE_TILES);
        const salvo = await cache.match(req);
        if (ehMetadadoBasemap(url)) {
          const renovar = fetch(req).then(async (r) => {
            if (r.ok) await cache.put(req, r.clone());
            return r;
          });
          if (salvo) {
            e.waitUntil(renovar.catch(() => {}));
            return salvo;
          }
          return renovar;
        }
        if (salvo) return salvo;
        const r = await fetch(req);
        if (r.ok) {
          e.waitUntil(cache.put(req, r.clone())
            .then(() => apararTiles(cache))
            .catch(() => {}));
        }
        return r;
      })());
      return;
    }

    if (url.origin !== self.location.origin) return;
    const semBusca = url.origin + url.pathname;

    // Navegação: index.html do conjunto atual; rede se ainda não houver conjunto.
    if (req.mode === "navigate") {
      if (semBusca !== INDEX && semBusca !== RAIZ) return; // outras páginas: rede
      e.respondWith((async () => (await doConjunto(INDEX)) || fetch(req))());
      return;
    }

    // Dados: servidos do conjunto atual; meta.json dispara a revalidação da versão.
    if (DADOS.has(semBusca)) {
      if (semBusca === META) e.waitUntil(checarVersao());
      e.respondWith((async () => (await doConjunto(semBusca)) || fetch(req))());
      return;
    }

    // App shell: cache-first.
    if (SHELL.has(semBusca)) {
      e.respondWith((async () => (await doConjunto(semBusca)) || fetch(req))());
    }
  });
}
