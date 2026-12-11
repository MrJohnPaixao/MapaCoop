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
  const d = await carregarDados(f);
  assert.equal(buscar(d.indice, "guaxupe")[0].id, "3128709");
  assert.ok(ARQ.length === 6);
});
