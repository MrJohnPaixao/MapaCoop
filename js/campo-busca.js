// campo-busca.js — pílula de busca escura com sugestões (combobox + listbox).
import { buscar } from "./busca.js";
import { veredito, outrasCoops } from "./veredito.js";
import { h } from "./dom.js";

const SEM_RESULTADO = "Nenhum município de RS ou MG com esse nome";

function seloDe(mun, cooperativas) {
  if (!mun) return null;
  if (veredito(mun).atua) return { classe: "selo-culturas", texto: "Culturas" };
  const outras = outrasCoops(mun, cooperativas || {});
  if (outras.length) return { classe: "selo-outra", texto: "Outra coop", cor: outras[0].cor, titulo: outras[0].nome_curto };
  return { classe: "selo-sem", texto: "Sem Sicredi" };
}

const ICONE_LUPA = () => {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "busca-icone");
  svg.innerHTML = '<circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16 16l4.5 4.5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>';
  return svg;
};

export function criarBusca(el, indice, { aoEscolher, municipios = {}, cooperativas = {} } = {}) {
  let resultados = [];
  let ativo = -1;

  const input = h("input", {
    id: "busca-campo", class: "busca-campo", type: "search", autocomplete: "off",
    autocapitalize: "words", spellcheck: "false", enterkeyhint: "search",
    placeholder: "Qual cidade? (RS ou MG)", role: "combobox",
    "aria-label": "Buscar município de RS ou MG", "aria-autocomplete": "list",
    "aria-expanded": "false", "aria-controls": "busca-lista",
  });
  const limpar = h("button", { type: "button", class: "busca-limpar", "aria-label": "Limpar busca", hidden: true }, "×");
  const atalho = h("kbd", { class: "busca-atalho", "aria-hidden": "true" }, "/");
  const lista = h("ul", { id: "busca-lista", class: "busca-lista", role: "listbox", "aria-label": "Municípios encontrados", hidden: true });
  const vazio = h("p", { class: "busca-vazio", role: "status", "aria-live": "polite" });
  const form = h("form", { class: "busca", role: "search", onsubmit: (e) => e.preventDefault() },
    h("div", { class: "busca-pilula" }, ICONE_LUPA(), input, limpar, atalho),
    lista, vazio);
  el.replaceChildren(form);

  function fecharLista() {
    lista.hidden = true;
    vazio.textContent = "";
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    ativo = -1;
  }

  function marcarAtivo(i) {
    ativo = i;
    [...lista.children].forEach((li, j) => li.setAttribute("aria-selected", String(j === i)));
    const li = lista.children[i];
    if (li) {
      input.setAttribute("aria-activedescendant", li.id);
      li.scrollIntoView({ block: "nearest" });
    } else input.removeAttribute("aria-activedescendant");
  }

  function escolher(i) {
    const r = resultados[i];
    if (!r) return;
    input.value = r.nome;
    limpar.hidden = false;
    fecharLista();
    input.blur(); // recolhe o teclado no celular
    if (aoEscolher) aoEscolher(r.id);
  }

  function renderizar() {
    const q = input.value;
    limpar.hidden = !q;
    atalho.hidden = !!q;
    if (!q.trim()) { fecharLista(); return; }
    resultados = buscar(indice, q, 8);
    if (!resultados.length) {
      lista.hidden = true;
      lista.replaceChildren();
      input.setAttribute("aria-expanded", "false");
      vazio.textContent = SEM_RESULTADO;
      return;
    }
    // Contagem só para leitores de tela: a região viva nunca recebe `hidden`;
    // o CSS a esconde visualmente enquanto a lista está aberta (e quando vazia).
    vazio.textContent = `${resultados.length} ${resultados.length === 1 ? "município" : "municípios"}`;
    lista.replaceChildren(...resultados.map((r, i) => {
      const selo = seloDe(municipios[r.id], cooperativas);
      return h("li", {
        id: `busca-op-${r.id}`, class: "busca-opcao", role: "option", "aria-selected": "false",
        onpointerdown: (e) => e.preventDefault(), // mantém o foco no campo até o clique
        onclick: () => escolher(i),
      },
        h("span", { class: "busca-nome" }, r.nome),
        h("span", { class: "busca-uf" }, r.uf),
        selo && h("span", { class: `selo ${selo.classe}`, title: selo.titulo || null },
          selo.cor && h("i", { class: "selo-ponto", style: { background: selo.cor }, "aria-hidden": "true" }),
          selo.texto));
    }));
    lista.hidden = false;
    lista.scrollTop = 0;
    input.setAttribute("aria-expanded", "true");
    marcarAtivo(-1);
  }

  input.addEventListener("input", renderizar);
  let timerBlur = null;
  input.addEventListener("focus", () => {
    clearTimeout(timerBlur);
    if (input.value.trim()) { renderizar(); input.select(); }
  });
  input.addEventListener("blur", () => { timerBlur = setTimeout(fecharLista, 120); });
  input.addEventListener("keydown", (e) => {
    const aberta = !lista.hidden && resultados.length > 0;
    if (e.key === "ArrowDown" && aberta) {
      e.preventDefault();
      marcarAtivo((ativo + 1) % resultados.length);
    } else if (e.key === "ArrowUp" && aberta) {
      e.preventDefault();
      marcarAtivo(ativo <= 0 ? resultados.length - 1 : ativo - 1);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (aberta) escolher(ativo >= 0 ? ativo : 0);
    } else if (e.key === "Escape" && (aberta || vazio.textContent === SEM_RESULTADO)) {
      e.preventDefault();
      e.stopPropagation(); // Esc aqui só fecha a lista, não o painel
      fecharLista();
    }
  });
  limpar.addEventListener("click", () => {
    input.value = "";
    renderizar();
    input.focus();
  });

  // "/" foca a busca (fora de campos de texto e de diálogos abertos).
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    const alvo = e.target;
    if (alvo && (alvo.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(alvo.tagName))) return;
    if (document.querySelector("dialog[open]")) return;
    e.preventDefault();
    input.focus();
  });

  return {
    focar: () => input.focus(),
    definirTexto(t) { input.value = t || ""; limpar.hidden = !t; atalho.hidden = !!t; },
    campo: input,
  };
}
