const nf = (max, min = 0) =>
  new Intl.NumberFormat("pt-BR", { maximumFractionDigits: max, minimumFractionDigits: min });
const N0 = nf(0), N1 = nf(1), N2 = nf(2, 2);

const ND = "não divulgado";
const valido = (v) => typeof v === "number" && Number.isFinite(v);

export const fmtNumero = (v) => (valido(v) ? N0.format(v) : ND);

export function fmtCompacto(v) {
  if (!valido(v)) return ND;
  const a = Math.abs(v);
  if (a >= 1e9) return `${N1.format(v / 1e9)} bi`;
  if (a >= 1e6) return `${N1.format(v / 1e6)} mi`;
  if (a >= 1e3) return `${N1.format(v / 1e3)} mil`;
  return N0.format(v);
}

export const fmtMoeda = (v) => (valido(v) ? `R$\u00a0${N2.format(v)}` : ND);
export const fmtPct = (v) => (valido(v) ? `${N1.format(v)}%` : ND);

const FONTES = {
  ibge_estimativa: "IBGE · Estimativa",
  ibge_censo: "IBGE · Censo",
  ibge_censo_trabalho: "IBGE · Censo (Trabalho)",
  ibge_pib: "IBGE · PIB dos Municípios",
};

export function fmtIndicador(ind) {
  if (!ind) return { texto: ND, fonte: "" };
  const base = FONTES[ind.fonte_id] ?? ind.fonte_id ?? "";
  let fonte = [base, ind.periodo].filter(Boolean).join(" ");
  if (ind.calculo) fonte += " · cálculo";
  if (!valido(ind.valor)) return { texto: ND, fonte };
  const v = ind.valor;
  let texto;
  switch (ind.unidade) {
    case "%": texto = fmtPct(v); break;
    case "R$/habitante": texto = fmtMoeda(v); break;
    case "mil R$": texto = `R$ ${fmtNumero(v)} mil`; break;
    case "habitantes": texto = fmtNumero(v); break;
    default: texto = N1.format(v); // km², hab/km²
  }
  return { texto, fonte };
}
