// Hash do app shell do Service Worker.
//   node scripts/sw_hash.mjs            imprime o hash calculado e o gravado em sw.js
//   node scripts/sw_hash.mjs --gravar   atualiza HASH_SHELL em sw.js
// O hash cobre só os arquivos de APP_SHELL (nunca data/v2): uma mudança em qualquer
// arquivo do shell muda o sw.js, o que faz os aparelhos instalarem o shell novo.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import vm from "node:vm";

export const RAIZ = join(dirname(fileURLToPath(import.meta.url)), "..");
const SW = join(RAIZ, "sw.js");
const TEXTO = /\.(html|css|js|mjs|json|svg|txt)$/i;

export function carregarSw(fonte = readFileSync(SW, "utf8")) {
  const ctx = vm.createContext({ URL, console });
  vm.runInContext(fonte, ctx, { filename: "sw.js" });
  return ctx;
}

// "./" é o próprio index.html; data/v2 fica de fora (dados têm a própria versão).
export function arquivosShell(sw = carregarSw()) {
  return [...new Set(sw.APP_SHELL_MAPACOOP
    .map((u) => u.replace(/^\.\//, ""))
    .filter((u) => u && !u.startsWith("data/")))].sort();
}

export function calcularHash(arquivos = arquivosShell()) {
  const h = createHash("sha256");
  for (const rel of arquivos) {
    let bytes = readFileSync(join(RAIZ, rel));
    // CRLF (checkout no Windows) e LF (CI) precisam dar o mesmo hash.
    if (TEXTO.test(rel)) bytes = Buffer.from(bytes.toString("utf8").replace(/\r\n/g, "\n"), "utf8");
    h.update(rel).update("\0").update(bytes).update("\0");
  }
  return h.digest("hex").slice(0, 12);
}

export const RE_HASH = /const HASH_SHELL = "([0-9a-f]*)";/;

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const fonte = readFileSync(SW, "utf8");
  const gravado = (RE_HASH.exec(fonte) || [])[1];
  const novo = calcularHash(arquivosShell(carregarSw(fonte)));
  if (process.argv.includes("--gravar")) {
    if (gravado === novo) console.log(`HASH_SHELL já atualizado: ${novo}`);
    else {
      writeFileSync(SW, fonte.replace(RE_HASH, `const HASH_SHELL = "${novo}";`));
      console.log(`HASH_SHELL: ${gravado} -> ${novo}`);
    }
  } else {
    console.log(`calculado: ${novo}\nem sw.js:  ${gravado}${gravado === novo ? "  (ok)" : "  (DESATUALIZADO: rode npm run sw:hash)"}`);
    if (gravado !== novo) process.exitCode = 1;
  }
}
