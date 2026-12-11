export function veredito(mun, culturasCnpj = "90729369") {
  const agencias = mun.coops?.[culturasCnpj] ?? 0;
  const oficial = !!mun.culturas_oficial;
  if (oficial && agencias > 0) return { atua: true, motivo: "oficial_e_agencia", agencias };
  if (oficial) return { atua: true, motivo: "oficial", agencias };
  if (agencias > 0) return { atua: true, motivo: "agencia", agencias };
  return { atua: false, motivo: "nao_atua", agencias: 0 };
}

export function outrasCoops(mun, cooperativas, culturasCnpj = "90729369") {
  return Object.entries(mun.coops ?? {})
    .filter(([cnpj]) => cnpj !== culturasCnpj)
    .map(([cnpj, n_pacs]) => ({
      cnpj,
      nome_curto: cooperativas[cnpj]?.nome_curto ?? cnpj,
      cor: cooperativas[cnpj]?.cor,
      n_pacs,
    }))
    .sort((a, b) => b.n_pacs - a.n_pacs);
}

// Coops a realçar no mapa: a do chip escolhido ou, sem chip, todas as outras
// cooperativas com agência no município (a Culturas já tem a própria camada).
export function coopsParaDestacar(mun, cnpjEscolhido = null, culturasCnpj = "90729369") {
  if (cnpjEscolhido) return [String(cnpjEscolhido)];
  return Object.keys(mun?.coops ?? {}).filter((c) => c !== culturasCnpj);
}
