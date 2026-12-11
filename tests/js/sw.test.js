import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, posix } from "node:path";
import { carregarSw, arquivosShell, calcularHash, RE_HASH } from "../../scripts/sw_hash.mjs";

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const ler = (rel) => readFileSync(join(RAIZ, rel), "utf8");

// carregarSw roda o sw.js num contexto isolado (sem `self`): só as funções puras rodam.
const sw = carregarSw();
const lista = sw.listaPrecache("2026-12-10");
const norm = new Set(lista.map((u) => u.replace(/^\.\//, "")));

test("listaPrecache é exposta via globalThis e não tem duplicatas", () => {
  assert.equal(typeof sw.listaPrecache, "function");
  assert.equal(new Set(lista).size, lista.length);
  assert.ok(norm.has("") && norm.has("index.html"), "precisa de './' e index.html");
});

test("inclui os 6 arquivos de data/v2", () => {
  for (const n of ["meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas"]) {
    assert.ok(norm.has(`data/v2/${n}.json`), `faltou data/v2/${n}.json`);
  }
});

test("inclui todas as fontes .woff2 de fonts/", () => {
  const woff2 = readdirSync(join(RAIZ, "fonts")).filter((f) => f.endsWith(".woff2"));
  assert.ok(woff2.length >= 3);
  for (const f of woff2) assert.ok(norm.has(`fonts/${f}`), `faltou fonts/${f}`);
});

test("inclui o MapLibre local, CSS e manifest", () => {
  for (const f of ["lib/maplibre-gl.js", "lib/maplibre-gl.css", "css/tokens.css", "css/app.css", "manifest.json"]) {
    assert.ok(norm.has(f), `faltou ${f}`);
  }
});

test("não inclui Google Fonts nem nada externo", () => {
  for (const u of lista) {
    assert.doesNotMatch(u, /fonts\.(googleapis|gstatic)\.com/);
    assert.doesNotMatch(u, /^https?:/);
  }
});

test("inclui todo módulo js/*.js importado (transitivamente) a partir de js/app.js", () => {
  const vistos = new Set();
  const fila = ["js/app.js"];
  while (fila.length) {
    const arq = fila.pop();
    if (vistos.has(arq)) continue;
    vistos.add(arq);
    const fonte = ler(arq);
    const re = /(?:import|export)\s[^"']*?from\s*["'](\.{1,2}\/[^"']+)["']|import\(\s*["'](\.{1,2}\/[^"']+)["']\s*\)/g;
    for (const m of fonte.matchAll(re)) fila.push(posix.normalize(posix.join(posix.dirname(arq), m[1] || m[2])));
  }
  assert.ok(vistos.size >= 10, `poucos módulos encontrados: ${[...vistos]}`);
  for (const m of vistos) assert.ok(norm.has(m), `faltou ${m} no precache`);
});

test("inclui todo arquivo local referenciado por index.html e pelos ícones do manifest", () => {
  const html = ler("index.html");
  const refs = [...html.matchAll(/(?:href|src)="([^"]+)"/g)].map((m) => m[1].split("?")[0])
    .filter((u) => !/^(https?:|data:|#)/.test(u));
  const manifest = JSON.parse(ler("manifest.json"));
  refs.push(...manifest.icons.map((i) => i.src));
  assert.ok(refs.length > 5);
  for (const r of refs) assert.ok(norm.has(r.replace(/^\.\//, "")), `faltou ${r} no precache`);
});

test("nome do cache usa o prefixo mapacoop-v2-<versao_dados> e o HASH_SHELL", () => {
  const hash = RE_HASH.exec(ler("sw.js"))[1];
  assert.equal(sw.nomeCacheMapaCoop("2026-12-10"), `mapacoop-v2-2026-12-10-${hash}`);
});

test("HASH_SHELL em sw.js confere com o conteúdo do app shell (rode `npm run sw:hash`)", () => {
  const arquivos = arquivosShell(sw);
  assert.ok(arquivos.includes("index.html") && arquivos.includes("js/app.js"));
  assert.ok(arquivos.every((a) => !a.startsWith("data/")), "data/v2 não entra no hash do shell");
  const gravado = RE_HASH.exec(ler("sw.js"))?.[1];
  assert.match(gravado || "", /^[0-9a-f]{12}$/, "HASH_SHELL ausente em sw.js");
  assert.equal(gravado, calcularHash(arquivos),
    "app shell mudou e HASH_SHELL está desatualizado: rode `npm run sw:hash` e faça commit do sw.js");
});

test("cache de tiles: apara as entradas mais antigas acima do limite", async () => {
  assert.equal(sw.LIMITE_TILES_MAPACOOP, 3000);
  const chaves = Array.from({ length: 7 }, (_, i) => `t${i}`);
  const apagadas = [];
  const cache = {
    keys: async () => chaves.filter((k) => !apagadas.includes(k)),
    delete: async (k) => { apagadas.push(k); return true; },
  };
  await sw.apararCacheMapaCoop(cache, 5);
  assert.deepEqual(apagadas, ["t0", "t1"]);
  apagadas.length = 0;
  await sw.apararCacheMapaCoop({ keys: async () => ["a"], delete: async (k) => apagadas.push(k) }, 5);
  assert.deepEqual(apagadas, []);
});

test("basemap: style.json e tiles.json são revalidados; tiles não", () => {
  const ehMeta = sw.ehMetadadoBasemapMapaCoop;
  assert.equal(ehMeta(new URL("https://basemaps.cartocdn.com/gl/positron-nolabels-gl-style/style.json")), true);
  assert.equal(ehMeta(new URL("https://tiles.basemaps.cartocdn.com/vector/carto.streets/v1/tiles.json")), true);
  assert.equal(ehMeta(new URL("https://tiles-a.basemaps.cartocdn.com/vectortiles/carto.streets/v1/5/11/18.mvt")), false);
});
