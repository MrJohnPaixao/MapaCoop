import { criarIndice } from "./busca.js";

const BASE = "data/v2/";
const ARQUIVOS = ["meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas"];

export class DadosInconsistentes extends Error {
  constructor(versoes) {
    super("Arquivos de dados com versoes diferentes: " + JSON.stringify(versoes));
    this.name = "DadosInconsistentes";
    this.versoes = versoes;
  }
}

async function buscarJson(fetchFn, nome) {
  const url = `${BASE}${nome}.json`;
  const r = await fetchFn(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  try {
    return await r.json();
  } catch (e) {
    throw new Error(`${url}: JSON invalido (${e.message})`);
  }
}

export async function carregarDados(fetchFn = fetch) {
  const docs = await Promise.all(ARQUIVOS.map((n) => buscarJson(fetchFn, n)));
  const versoes = Object.fromEntries(ARQUIVOS.map((n, i) => [n, docs[i]?.versao_dados]));
  const unicas = new Set(Object.values(versoes));
  if (unicas.size !== 1 || unicas.has(undefined)) throw new DadosInconsistentes(versoes);
  const [meta, mun, coop, gm, gc, ga] = docs;
  const municipios = mun.municipios;
  return {
    meta,
    municipios,
    cooperativas: coop.cooperativas,
    geo: { municipios: gm, contexto: gc, areas: ga },
    indice: criarIndice(municipios),
  };
}
