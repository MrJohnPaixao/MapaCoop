import { normalizar } from "./texto.js";

// Distancia de edicao limitada: devolve true se dist(a, b) <= 1.
function ate1Edicao(a, b) {
  if (a === b) return true;
  const d = a.length - b.length;
  if (d > 1 || d < -1) return false;
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  if (a.length === b.length) return a.slice(i + 1) === b.slice(i + 1); // substituicao
  const [l, s] = a.length > b.length ? [a, b] : [b, a];
  return l.slice(i + 1) === s.slice(i); // insercao/remocao
}

export function criarIndice(municipios) {
  const itens = Object.entries(municipios).map(([id, m]) => {
    const norm = normalizar(m.nome);
    return {
      id, nome: m.nome, uf: m.uf, norm,
      palavras: norm.split(" "),
      pop: m.ind?.populacao?.valor ?? 0,
    };
  });
  return { itens };
}

function pontuar(it, q) {
  if (it.norm === q) return 100;
  if (it.norm.startsWith(q)) return 90;
  if ((" " + it.norm).includes(" " + q)) return 80; // prefixo de palavra
  if (it.norm.includes(q)) return 50;
  // Distancia de edicao <= 1 (so consultas >= 4 letras): aplicada ao nome
  // inteiro e, para consultas de uma palavra, a cada palavra do nome.
  if (q.length >= 4) {
    if (ate1Edicao(it.norm, q)) return 20;
    if (!q.includes(" ") && it.palavras.some((p) => ate1Edicao(p, q))) return 15;
  }
  return 0;
}

export function buscar(indice, consulta, limite = 8) {
  const q = normalizar(consulta);
  if (!q) return [];
  const out = [];
  for (const it of indice.itens) {
    const pontuacao = pontuar(it, q);
    if (pontuacao > 0) out.push({ id: it.id, nome: it.nome, uf: it.uf, pontuacao, pop: it.pop });
  }
  out.sort((a, b) => b.pontuacao - a.pontuacao || b.pop - a.pop || a.nome.localeCompare(b.nome, "pt-BR"));
  return out.slice(0, limite).map(({ pop, ...r }) => r);
}
