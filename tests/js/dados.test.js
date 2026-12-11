import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { carregarDados, DadosInconsistentes } from "../../js/dados.js";
import { buscar } from "../../js/busca.js";

const ARQ = ["meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas"];

function corpo(nome, versao) {
  const v = { versao_dados: versao };
  if (nome === "municipios") return { ...v, municipios: { 1234567: { nome: "Teste", uf: "MG" } } };
  if (nome === "cooperativas") return { ...v, cooperativas: { "00000000000191": { nome: "Coop" } } };
  if (nome.startsWith("geo-")) return { ...v, type: "FeatureCollection", features: [] };
  return v;
}

function fake(versoes = {}, falhas = {}) {
  return async (url) => {
    const nome = url.replace("data/v2/", "").replace(".json", "");
    if (falhas[nome]) return { ok: false, status: falhas[nome], json: async () => ({}) };
    return { ok: true, status: 200, json: async () => corpo(nome, versoes[nome] ?? "v1") };
  };
}

test("versoes iguais: objeto completo com indice", async () => {
  const d = await carregarDados(fake());
  assert.equal(d.meta.versao_dados, "v1");
  assert.deepEqual(Object.keys(d.municipios), ["1234567"]);
  assert.ok(d.cooperativas["00000000000191"]);
  assert.equal(d.geo.municipios.type, "FeatureCollection");
  assert.equal(d.geo.contexto.type, "FeatureCollection");
  assert.equal(d.geo.areas.type, "FeatureCollection");
  assert.equal(buscar(d.indice, "teste")[0].id, "1234567");
});

test("versao divergente rejeita com DadosInconsistentes", async () => {
  await assert.rejects(carregarDados(fake({ "geo-areas": "v0" })), (e) => {
    assert.ok(e instanceof DadosInconsistentes);
    assert.equal(e.name, "DadosInconsistentes");
    assert.equal(e.versoes["geo-areas"], "v0");
    assert.equal(e.versoes.meta, "v1");
    return true;
  });
});

test("404 rejeita citando o arquivo", async () => {
  await assert.rejects(carregarDados(fake({}, { cooperativas: 404 })), (e) => {
    assert.ok(!(e instanceof DadosInconsistentes));
    assert.match(e.message, /data\/v2\/cooperativas\.json/);
    assert.match(e.message, /404/);
    return true;
  });
});

test("JSON invalido rejeita citando o arquivo", async () => {
  const f = async (url) => ({ ok: true, status: 200, json: async () => { throw new SyntaxError("x"); } });
  await assert.rejects(carregarDados(f), /data\/v2\/meta\.json/);
});

test("dados reais de data/v2 sao consistentes e buscaveis", async () => {
  const f = async (url) => {
    const txt = readFileSync(new URL("../../" + url, import.meta.url), "utf8");
    return { ok: true, status: 200, json: async () => JSON.parse(txt) };
  };
  // Só invariantes: a atualização mensal muda o conteúdo de data/v2.
  const d = await carregarDados(f);
  assert.match(d.meta.versao_dados, /^\d{4}-\d{2}-\d{2}\.[0-9a-f]{6}$/);
  const ids = Object.keys(d.municipios);
  assert.ok(ids.length > 1000);
  assert.ok(ids.every((id) => /^\d{7}$/.test(id) && /^(31|43)/.test(id)));
  assert.equal(new Set(d.geo.municipios.features.map((x) => String(x.id))).size, ids.length);
  const g = buscar(d.indice, "guaxupe")[0];
  assert.equal(d.municipios[g.id].nome, "Guaxupé");
  assert.equal(g.uf, "MG");
  for (const c of Object.values(d.cooperativas)) {
    for (const id of c.municipios) assert.ok(d.municipios[id], `coop cita municipio ausente ${id}`);
  }
  assert.ok(ARQ.length === 6);
});

test("dataBr usa só a data de versao_dados (AAAA-MM-DD.<hash>)", async () => {
  const { dataBr } = await import("../../js/dom.js");
  assert.equal(dataBr("2026-12-10.a1b2c3"), "10/12/2026");
  assert.equal(dataBr("2026-12-10"), "10/12/2026");
});
