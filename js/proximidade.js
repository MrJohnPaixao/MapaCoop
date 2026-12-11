const CULTURAS = "90729369";

const centroValido = (c) => Array.isArray(c) && c.length >= 2 && Number.isFinite(c[0]) && Number.isFinite(c[1]);

function haversineKm([lon1, lat1], [lon2, lat2]) {
  const r = (g) => (g * Math.PI) / 180;
  const a = Math.sin(r(lat2 - lat1) / 2) ** 2 +
    Math.cos(r(lat1)) * Math.cos(r(lat2)) * Math.sin(r(lon2 - lon1) / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(a));
}

// Municipio atendido pela Culturas mais proximo; null se o proprio ja e atendido.
export function maisProximoCulturas(id, municipios, culturasCnpj = CULTURAS) {
  const atende = (m) => m.culturas_oficial || (m.coops?.[culturasCnpj] ?? 0) > 0;
  const origem = municipios[id];
  if (!origem || atende(origem) || !centroValido(origem.centro)) return null;
  let melhor = null;
  for (const [cid, m] of Object.entries(municipios)) {
    if (!atende(m) || !centroValido(m.centro)) continue;
    const km = haversineKm(origem.centro, m.centro);
    if (!Number.isFinite(km)) continue;
    if (!melhor || km < melhor.km) melhor = { id: cid, nome: m.nome, uf: m.uf, km };
  }
  return melhor;
}
