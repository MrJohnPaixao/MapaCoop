// Espelha pipeline/texto.py: minusculas, sem acento, '-' e apostrofos viram espaco.
export function normalizar(s) {
  return String(s ?? "")
    .normalize("NFD")
    .replace(/\p{Mn}/gu, "")
    .toLowerCase()
    .replace(/[-'\u2019`]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}
