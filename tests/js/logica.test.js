import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { normalizar } from "../../js/texto.js";
import { criarIndice, buscar } from "../../js/busca.js";
import { veredito, outrasCoops } from "../../js/veredito.js";
import { maisProximoCulturas } from "../../js/proximidade.js";
import { fmtNumero, fmtCompacto, fmtMoeda, fmtPct, fmtIndicador } from "../../js/formatos.js";

const ler = (f) => JSON.parse(readFileSync(new URL(`../../data/v2/${f}`, import.meta.url), "utf8"));
const municipios = ler("municipios.json").municipios;
const cooperativas = ler("cooperativas.json").cooperativas;
const CULT = "90729369";
const idx = criarIndice(municipios);

test("normalizar espelha o Python", () => {
  assert.equal(normalizar("  São João  d'Oeste-Sul\u2019X "), "sao joao d oeste sul x");
});

test("buscar jacutinga acha RS e MG", () => {
  // "Santa Rita de Jacutinga" (MG) tambem casa por prefixo de palavra, mas vem depois dos dois exatos.
  const r = buscar(idx, "jacutinga");
  const exatos = r.slice(0, 2);
  assert.deepEqual(exatos.map((x) => x.uf).sort(), ["MG", "RS"]);
  assert.deepEqual(exatos.map((x) => x.id).sort(), ["3134905", "4310900"]);
  assert.ok(r.slice(2).every((x) => x.pontuacao < exatos[1].pontuacao));
});

test("buscar tolera erro de 1 letra", () => {
  const r = buscar(idx, "sao joao del rey");
  assert.ok(r.some((x) => x.id === "3162500"));
});

test("buscar prefixo: guaxu -> Guaxupé primeiro", () => {
  assert.equal(buscar(idx, "guaxu")[0].id, "3128709");
});

test("buscar respeita limite e consulta vazia", () => {
  assert.ok(buscar(idx, "porto", 3).length <= 3);
  assert.deepEqual(buscar(idx, "  "), []);
  assert.deepEqual(buscar(idx, "zzzzqqqq"), []);
});

test("consultas curtas nao usam distancia de edicao", () => {
  assert.deepEqual(buscar(idx, "xyz"), []);
});

test("empate ordena por populacao desc", () => {
  const mun = {
    a: { nome: "Vila Alfa", uf: "RS", ind: { populacao: { valor: 10 } } },
    b: { nome: "Vila Beta", uf: "RS", ind: { populacao: { valor: 500 } } },
    c: { nome: "Vila Gama", uf: "RS", ind: { populacao: { valor: null } } },
  };
  assert.deepEqual(buscar(criarIndice(mun), "vila").map((x) => x.id), ["b", "a", "c"]);
});

test("veredito: oficial com 0 PACs", () => {
  const v = veredito({ culturas_oficial: true, coops: {} });
  assert.deepEqual(v, { atua: true, motivo: "oficial", agencias: 0 });
});
test("veredito: oficial e agencia (Caratinga real)", () => {
  assert.deepEqual(veredito(municipios["3113404"]), { atua: true, motivo: "oficial_e_agencia", agencias: 1 });
});
test("veredito: agencia fora da lista", () => {
  const v = veredito({ culturas_oficial: false, coops: { [CULT]: 2 } });
  assert.deepEqual(v, { atua: true, motivo: "agencia", agencias: 2 });
});
test("veredito: nao atua", () => {
  assert.deepEqual(veredito({ culturas_oficial: false, coops: {} }), { atua: false, motivo: "nao_atua", agencias: 0 });
  assert.equal(veredito(municipios["3170206"]).motivo, "nao_atua");
});

test("outrasCoops exclui Culturas e ordena por n_pacs", () => {
  const r = outrasCoops({ coops: { [CULT]: 3, "1": 2, "2": 5 } }, {
    "1": { nome_curto: "A", cor: "#111" }, "2": { nome_curto: "B", cor: "#222" },
  }, CULT);
  assert.deepEqual(r, [
    { cnpj: "2", nome_curto: "B", cor: "#222", n_pacs: 5 },
    { cnpj: "1", nome_curto: "A", cor: "#111", n_pacs: 2 },
  ]);
  const u = outrasCoops(municipios["3170206"], cooperativas, CULT);
  assert.equal(u.length, 1);
  assert.equal(u[0].cnpj, "88038260");
});

test("maisProximoCulturas", () => {
  assert.equal(maisProximoCulturas("3113404", municipios), null);
  const r = maisProximoCulturas("3170206", municipios);
  assert.ok(r.km > 0);
  const alvo = municipios[r.id];
  assert.ok(alvo.culturas_oficial || alvo.coops[CULT]);
  assert.equal(r.nome, alvo.nome);
  assert.equal(r.uf, alvo.uf);
});

test("formatos", () => {
  assert.equal(fmtCompacto(51234), "51,2 mil");
  assert.equal(fmtCompacto(1300000), "1,3 mi");
  assert.equal(fmtCompacto(950), "950");
  assert.equal(fmtNumero(1234567), "1.234.567");
  assert.equal(fmtMoeda(1234.5), "R$\u00a01.234,50");
  assert.equal(fmtPct(12.34), "12,3%");
  assert.equal(fmtIndicador({ valor: null, unidade: "habitantes", periodo: "2026", fonte_id: "ibge_estimativa" }).texto, "não divulgado");
  const i = fmtIndicador({ valor: 91082, unidade: "habitantes", periodo: "2026", fonte_id: "ibge_estimativa" });
  assert.equal(i.texto, "91.082");
  assert.equal(i.fonte, "IBGE · Estimativa 2026");
  assert.equal(fmtIndicador({ valor: 1, unidade: "%", periodo: "2022", fonte_id: "ibge_censo", calculo: "x" }).fonte, "IBGE · Censo 2022 · cálculo");
});

test("formatos nao mostram 0/NaN para dado ausente", () => {
  for (const f of [fmtNumero, fmtCompacto, fmtMoeda, fmtPct]) {
    for (const v of [null, undefined, NaN, Infinity, "abc"]) assert.equal(f(v), "não divulgado");
  }
  assert.equal(fmtIndicador({ valor: NaN, unidade: "%", periodo: "2022", fonte_id: "ibge_censo" }).texto, "não divulgado");
  assert.equal(fmtIndicador({ valor: "x", unidade: "%", fonte_id: "ibge_censo" }).texto, "não divulgado");
  assert.deepEqual(fmtIndicador(undefined), { texto: "não divulgado", fonte: "" });
  assert.equal(fmtNumero(0), "0");
});

test("maisProximoCulturas: distancia conhecida e centros invalidos", () => {
  const cult = { culturas_oficial: true, coops: {} };
  // 1 grau de latitude ~ 111,19 km; 1 grau de longitude a 60 N ~ 55,6 km (detecta troca lon/lat)
  const a = maisProximoCulturas("o", { o: { nome: "O", uf: "RS", centro: [0, 60], coops: {} }, c: { ...cult, nome: "C", uf: "RS", centro: [0, 61] } });
  assert.ok(Math.abs(a.km - 111.19) < 1);
  const b = maisProximoCulturas("o", { o: { nome: "O", uf: "RS", centro: [0, 60], coops: {} }, c: { ...cult, nome: "C", uf: "RS", centro: [1, 60] } });
  assert.ok(Math.abs(b.km - 55.6) < 1);
  const ms = {
    o: { nome: "O", uf: "RS", centro: [0, 60], coops: {} },
    x: { ...cult, nome: "X", uf: "RS" },
    y: { ...cult, nome: "Y", uf: "RS", centro: [NaN, 1] },
    c: { ...cult, nome: "C", uf: "RS", centro: [1, 60] },
  };
  assert.equal(maisProximoCulturas("o", ms).id, "c");
  assert.equal(maisProximoCulturas("o", { o: { nome: "O", coops: {} }, c: ms.c }), null);
});
