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

// Testes com data/v2 real: só invariantes (a atualização mensal muda agências e
// indicadores). Valores exatos ficam nos casos sintéticos.
test("buscar jacutinga acha RS e MG", () => {
  // "Santa Rita de Jacutinga" (MG) tambem casa por prefixo de palavra, mas vem depois dos dois exatos.
  const r = buscar(idx, "jacutinga");
  const exatos = r.slice(0, 2);
  assert.ok(exatos.every((x) => normalizar(municipios[x.id].nome) === "jacutinga"));
  assert.deepEqual(exatos.map((x) => x.uf).sort(), ["MG", "RS"]);
  assert.notEqual(exatos[0].id, exatos[1].id);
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
test("veredito: oficial e agencia", () => {
  const v = veredito({ culturas_oficial: true, coops: { [CULT]: 1, "1": 4 } });
  assert.deepEqual(v, { atua: true, motivo: "oficial_e_agencia", agencias: 1 });
});
test("veredito: Caratinga (real) e área oficial", () => {
  const v = veredito(municipios["3113404"]);
  assert.equal(v.atua, true);
  assert.ok(v.motivo.startsWith("oficial"), v.motivo);
  assert.equal(v.agencias, municipios["3113404"].coops[CULT] || 0);
});
test("veredito: agencia fora da lista", () => {
  const v = veredito({ culturas_oficial: false, coops: { [CULT]: 2 } });
  assert.deepEqual(v, { atua: true, motivo: "agencia", agencias: 2 });
});
test("veredito: nao atua", () => {
  assert.deepEqual(veredito({ culturas_oficial: false, coops: {} }), { atua: false, motivo: "nao_atua", agencias: 0 });
  assert.deepEqual(veredito({ culturas_oficial: false, coops: { "1": 3 } }), { atua: false, motivo: "nao_atua", agencias: 0 });
});

// Invariante para os dados reais: o veredito segue de culturas_oficial + coops.
function conferirVeredito(id) {
  const m = municipios[id];
  const v = veredito(m);
  const n = m.coops?.[CULT] || 0;
  if (m.culturas_oficial) {
    assert.equal(v.atua, true, id);
    assert.equal(v.motivo, n > 0 ? "oficial_e_agencia" : "oficial", id);
  } else {
    assert.equal(v.atua, n > 0, id);
    assert.equal(v.motivo, n > 0 ? "agencia" : "nao_atua", id);
  }
  assert.equal(v.agencias, n, id);
}

test("veredito: Uberlândia (real, fora da área oficial) coerente com as coops", () => {
  assert.equal(municipios["3170206"].culturas_oficial, false);
  conferirVeredito("3170206");
});

test("veredito: todo município real é coerente; área oficial nunca 'nao_atua'", () => {
  const ids = Object.keys(municipios);
  assert.ok(ids.length > 1000);
  for (const id of ids) {
    conferirVeredito(id);
    if (municipios[id].culturas_oficial) assert.notEqual(veredito(municipios[id]).motivo, "nao_atua", id);
  }
});

test("outrasCoops exclui Culturas e ordena por n_pacs", () => {
  const r = outrasCoops({ coops: { [CULT]: 3, "1": 2, "2": 5 } }, {
    "1": { nome_curto: "A", cor: "#111" }, "2": { nome_curto: "B", cor: "#222" },
  }, CULT);
  assert.deepEqual(r, [
    { cnpj: "2", nome_curto: "B", cor: "#222", n_pacs: 5 },
    { cnpj: "1", nome_curto: "A", cor: "#111", n_pacs: 2 },
  ]);
});

test("outrasCoops (Uberlândia real) espelha as coops do município", () => {
  const m = municipios["3170206"];
  const u = outrasCoops(m, cooperativas, CULT);
  const esperado = Object.keys(m.coops).filter((c) => c !== CULT).sort();
  assert.deepEqual(u.map((c) => c.cnpj).sort(), esperado);
  for (const c of u) {
    assert.equal(c.n_pacs, m.coops[c.cnpj]);
    assert.equal(c.nome_curto, cooperativas[c.cnpj].nome_curto);
  }
  for (let i = 1; i < u.length; i++) assert.ok(u[i - 1].n_pacs >= u[i].n_pacs);
});

test("maisProximoCulturas", () => {
  // Caratinga está na área oficial (lista manual): já é "onde a Culturas atua".
  assert.equal(maisProximoCulturas("3113404", municipios), null);
  const uber = municipios["3170206"];
  const r = maisProximoCulturas("3170206", municipios);
  if (uber.coops[CULT]) { assert.equal(r, null); return; } // Culturas abriu agência lá
  assert.ok(r, "Uberlândia deve ter um município da Culturas mais próximo");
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

test("fonteDoIndicador usa a tabela SIDRA do próprio indicador", async () => {
  const { fonteDoIndicador } = await import("../../js/formatos.js");
  const meta = { fontes: { ibge_censo: {
    nome: "IBGE - Censo", tabela: "4714,9514,9923", url: "https://sidra.ibge.gov.br/tabela/4714",
    periodo: "2022", consultado_em: "2026-12-10" } } };
  const urb = fonteDoIndicador({ valor: 80, unidade: "%", periodo: "2022", fonte_id: "ibge_censo", tabela: "9923" }, meta);
  assert.equal(urb.tabela, "9923");
  assert.equal(urb.url, "https://sidra.ibge.gov.br/tabela/9923");
  assert.equal(urb.nome, "IBGE - Censo");
  assert.equal(urb.consultado_em, "2026-12-10");
  // sem `tabela` (dados antigos, per capita): cai na fonte
  const sem = fonteDoIndicador({ valor: 1, periodo: "2022", fonte_id: "ibge_censo" }, meta);
  assert.equal(sem.tabela, "4714,9514,9923");
  assert.equal(sem.url, "https://sidra.ibge.gov.br/tabela/4714");
  // tabela não numérica é ignorada (nada de montar URL com texto arbitrário)
  assert.equal(fonteDoIndicador({ fonte_id: "ibge_censo", tabela: "x/../y" }, meta).url, "https://sidra.ibge.gov.br/tabela/4714");
  assert.equal(fonteDoIndicador({ fonte_id: "nada" }, meta), null);
  assert.equal(fonteDoIndicador(undefined, meta), null);
});

test("dados reais: indicadores do Censo apontam para a tabela de origem", () => {
  const ind = municipios["3113404"].ind;
  assert.equal(ind.pop_urbana_pct.tabela, "9923");
  for (const k of ["homens", "mulheres", "pop_0_14", "pop_15_64", "pop_65_mais"]) assert.equal(ind[k].tabela, "9514", k);
  for (const k of ["populacao_censo", "area_km2", "densidade"]) assert.equal(ind[k].tabela, "4714", k);
});

test("coopsParaDestacar: coops do município (sem Culturas) ou só a do chip", async () => {
  const { coopsParaDestacar } = await import("../../js/veredito.js");
  const mun = { coops: { [CULT]: 2, "11": 1, "22": 3 } };
  assert.deepEqual(coopsParaDestacar(mun).sort(), ["11", "22"]);
  assert.deepEqual(coopsParaDestacar(mun, "22"), ["22"]);
  assert.deepEqual(coopsParaDestacar({ coops: { [CULT]: 1 } }), []);
  assert.deepEqual(coopsParaDestacar(undefined), []);
});
