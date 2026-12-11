// painel.js — painel do município (bottom sheet < 900px, lateral ≥ 900px)
// e as folhas modais de fonte do dado e de resumo.
import { veredito, outrasCoops } from "./veredito.js";
import { maisProximoCulturas } from "./proximidade.js";
import { fmtIndicador, fmtCompacto, fmtNumero, fonteDoIndicador } from "./formatos.js";
import { h, dataBr, ehDesktop } from "./dom.js";

const CULTURAS = "90729369";
const UF_NOME = { MG: "Minas Gerais", RS: "Rio Grande do Sul" };
const REGIOES = [
  ["mg-oeste", "MG Oeste/Sul"],
  ["mg-leste", "MG Leste/Caratinga"],
  ["rs", "RS Noroeste"],
];
const NOME_REGIAO = Object.fromEntries(REGIOES);

const DESTAQUES = [
  ["populacao", "População"],
  ["pib_per_capita", "PIB per capita"],
  ["pop_urbana_pct", "População urbana"],
];
const DEMAIS = [
  ["populacao_censo", "População no Censo"],
  ["area_km2", "Área"],
  ["densidade", "Densidade"],
  ["pop_0_14", "0 a 14 anos"],
  ["pop_15_64", "15 a 64 anos"],
  ["pop_65_mais", "65 anos ou mais"],
  ["homens", "Homens"],
  ["mulheres", "Mulheres"],
  ["nivel_ocupacao_pct", "Nível de ocupação"],
  ["pib_mil", "PIB"],
];

// Só links http(s) viram âncora (nada de javascript:, data: etc.).
const urlSegura = (u) => typeof u === "string" && /^https?:\/\//i.test(u);
const plural = (n, um, varios) => `${fmtNumero(n)} ${n === 1 ? um : varios}`;
const valido = (ind) => ind && typeof ind.valor === "number" && Number.isFinite(ind.valor);

// Texto completo do indicador (com unidade quando o formatador não a inclui).
function textoIndicador(ind) {
  const { texto } = fmtIndicador(ind);
  if (!valido(ind)) return texto;
  if (ind.unidade === "km²" || ind.unidade === "hab/km²") return `${texto} ${ind.unidade}`;
  return texto;
}

// Versão curta para os blocos de destaque.
function textoCurto(chave, ind) {
  if (!valido(ind)) return fmtIndicador(ind).texto;
  if (chave === "populacao") return fmtCompacto(ind.valor);
  if (chave === "pib_per_capita" && Math.abs(ind.valor) >= 1000) return `R$ ${fmtNumero(Math.round(ind.valor / 1000))} mil`;
  return fmtIndicador(ind).texto;
}

// ---------- Folhas modais (fonte, resumo) ----------

function abrirFolha(titulo, ...conteudo) {
  document.querySelectorAll("dialog.folha").forEach((d) => d.close());
  const anterior = document.activeElement;
  const idTitulo = `folha-t-${Date.now()}`;
  const fechar = h("button", { type: "button", class: "folha-fechar", "aria-label": "Fechar" }, "×");
  const dlg = h("dialog", { class: "folha", "aria-labelledby": idTitulo },
    h("div", { class: "folha-cabeca" }, h("h2", { id: idTitulo, class: "folha-titulo" }, titulo), fechar),
    h("div", { class: "folha-corpo" }, ...conteudo));
  fechar.addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); }); // toque fora
  dlg.addEventListener("close", () => {
    dlg.remove();
    if (anterior && anterior.isConnected && typeof anterior.focus === "function") anterior.focus({ preventScroll: true });
  });
  document.body.append(dlg);
  dlg.showModal();
  fechar.focus();
  return dlg;
}

export function abrirFonte(indicador, meta, rotulo) {
  // Tabela/link do próprio indicador (ex.: urbana → 9923), senão os da fonte.
  const fonte = fonteDoIndicador(indicador, meta);
  const linhas = [];
  const linha = (dt, dd) => dd && linhas.push(h("dt", {}, dt), h("dd", {}, dd));
  if (fonte) {
    linha("Fonte", fonte.nome);
    linha("Tabela", fonte.tabela);
    linha("Período", fonte.periodo);
    linha("Consultado em", dataBr(fonte.consultado_em));
  } else {
    linha("Fonte", indicador?.fonte_id || "Não registrada nos dados");
    linha("Período", indicador?.periodo);
  }
  linha("Fórmula", indicador?.calculo);
  return abrirFolha(rotulo || "Fonte do dado",
    indicador && h("p", { class: "fonte-valor" }, textoIndicador(indicador)),
    h("dl", { class: "fonte-lista" }, ...linhas),
    urlSegura(fonte?.url) && h("a", { class: "botao-link", href: fonte.url, target: "_blank", rel: "noopener" },
      "Ver tabela oficial", h("span", { "aria-hidden": "true" }, " ↗")));
}

export function abrirResumo(dados, { aoEnquadrar } = {}) {
  const muns = Object.values(dados.municipios || {});
  const porRegiao = Object.fromEntries(REGIOES.map(([k]) => [k, 0]));
  let oficial = 0;
  for (const m of muns) {
    if (!m.culturas_oficial) continue;
    oficial++;
    if (m.regiao_culturas in porRegiao) porRegiao[m.regiao_culturas]++;
  }
  const porUf = { RS: 0, MG: 0 };
  for (const m of muns) if (m.uf in porUf) porUf[m.uf]++;
  const nCoops = Object.keys(dados.cooperativas || {}).length;
  const agencias = dados.cooperativas?.[CULTURAS]?.n_pacs;
  const fontes = dados.meta?.fontes || {};

  let dlg;
  const regioes = REGIOES.map(([chave, nome]) => {
    const conteudo = [h("span", { class: "resumo-regiao-nome" }, nome),
      h("span", { class: "resumo-regiao-n" }, plural(porRegiao[chave], "município", "municípios"))];
    return h("li", {}, aoEnquadrar
      ? h("button", { type: "button", class: "resumo-regiao", onclick: () => { dlg.close(); aoEnquadrar(chave); } },
          ...conteudo, h("span", { class: "seta", "aria-hidden": "true" }, "›"))
      : h("div", { class: "resumo-regiao" }, ...conteudo));
  });

  dlg = abrirFolha("Resumo",
    h("section", { class: "resumo-bloco resumo-culturas" },
      h("h3", { class: "rotulo" }, "Sicredi das Culturas"),
      h("p", { class: "resumo-grande" }, h("strong", {}, fmtNumero(oficial)), " municípios na área oficial"),
      h("ul", { class: "resumo-regioes" }, ...regioes),
      h("p", { class: "resumo-linha" }, h("strong", {}, Number.isFinite(agencias) ? fmtNumero(agencias) : "—"), " agências (PAs) da Culturas"),
      fontes.bcb_pacs && h("p", { class: "fonte-linha" }, `Agências: ${fontes.bcb_pacs.nome}, ${fontes.bcb_pacs.periodo}`)),
    h("section", { class: "resumo-bloco" },
      h("h3", { class: "rotulo" }, "No app"),
      h("p", { class: "resumo-linha" }, h("strong", {}, fmtNumero(muns.length)), ` municípios de RS e MG (${fmtNumero(porUf.RS)} RS · ${fmtNumero(porUf.MG)} MG)`),
      h("p", { class: "resumo-linha" }, h("strong", {}, fmtNumero(nCoops)), " cooperativas Sicredi com agência em RS ou MG"),
      fontes.ibge_malha && h("p", { class: "fonte-linha" }, `Municípios: ${fontes.ibge_malha.nome}`)),
    h("p", { class: "rodape-dados" }, `Dados de ${dataBr(dados.meta?.versao_dados)}`));
  return dlg;
}

// ---------- Painel do município ----------

export function criarPainel(el, dados, { aoIrPara, aoDestacarCoop, aoMudarEstado } = {}) {
  const { municipios = {}, cooperativas = {}, meta = {} } = dados;
  let estado = "fechado"; // fechado | meio | cheio (no desktop meio = cheio)
  let atual = null;
  let coopDestacada = null;

  const titulo = h("h2", { id: "painel-titulo", class: "painel-titulo", tabindex: "-1" });
  const local = h("p", { class: "painel-local" });
  const alca = h("button", { type: "button", class: "painel-alca", "aria-label": "Expandir painel" }, h("span", { "aria-hidden": "true" }));
  const fechar = h("button", { type: "button", class: "painel-fechar", "aria-label": "Fechar painel" }, "×");
  const topo = h("div", { class: "painel-topo" }, alca, h("div", { class: "painel-cabeca" }, h("div", {}, titulo, local), fechar));
  const corpo = h("div", { class: "painel-corpo" });
  el.classList.add("painel");
  el.setAttribute("role", "dialog");
  el.setAttribute("aria-modal", "false");
  el.setAttribute("aria-labelledby", "painel-titulo");
  el.replaceChildren(topo, corpo);

  function definirEstado(novo) {
    const antes = estado;
    estado = novo;
    el.dataset.estado = novo;
    el.style.transform = "";
    el.inert = novo === "fechado";
    alca.setAttribute("aria-label", novo === "cheio" ? "Recolher painel" : "Expandir painel");
    if ((antes === "fechado") !== (novo === "fechado") && aoMudarEstado) aoMudarEstado(novo !== "fechado");
  }

  // ---- conteúdo ----

  function blocoVeredito(id, mun) {
    const v = veredito(mun);
    if (v.atua) {
      const motivo = v.motivo === "oficial" ? "Área oficial"
        : v.motivo === "oficial_e_agencia" ? `Área oficial · ${plural(v.agencias, "agência", "agências")}`
        : v.agencias > 1 ? `${fmtNumero(v.agencias)} agências no município` : "Agência no município";
      return h("section", { class: "veredito veredito-sim", "aria-label": "Veredito" },
        h("span", { class: "veredito-icone", "aria-hidden": "true" }, "✓"),
        h("div", {}, h("strong", { class: "veredito-texto" }, "Culturas atua aqui"),
          h("span", { class: "veredito-motivo" }, motivo)));
    }
    const vizinho = (mun.vizinhos || []).some((vid) => municipios[vid]?.culturas_oficial);
    const prox = maisProximoCulturas(id, municipios);
    return h("section", { class: "veredito veredito-nao", "aria-label": "Veredito" },
      h("div", { class: "veredito-linha" },
        h("span", { class: "veredito-icone", "aria-hidden": "true" }, "!"),
        h("div", {}, h("strong", { class: "veredito-texto" }, "Culturas não atua aqui"),
          vizinho && h("span", { class: "selo selo-vizinho" }, "Vizinho da área da Culturas"))),
      prox && h("button", { type: "button", class: "proximo", onclick: () => aoIrPara && aoIrPara(prox.id) },
        h("span", { class: "proximo-rotulo" }, "Mais próximo:"),
        h("span", { class: "proximo-nome" }, `${prox.nome}${prox.uf ? `/${prox.uf}` : ""} · `, h("span", { class: "proximo-km" }, `~${fmtNumero(Math.round(prox.km))} km`)),
        h("span", { class: "seta", "aria-hidden": "true" }, "›")));
  }

  function blocoCoops(mun) {
    const lista = outrasCoops(mun, cooperativas);
    const atua = veredito(mun).atua;
    if (!lista.length) {
      return h("section", { class: "secao" },
        h("h3", { class: "rotulo" }, "Outras cooperativas Sicredi"),
        h("p", { class: "nota" }, atua ? "Nenhuma outra cooperativa Sicredi tem agência aqui."
          : "Nenhuma cooperativa Sicredi tem agência aqui."));
    }
    const chips = lista.map((c) => h("button", {
      type: "button", class: "chip-coop", "aria-pressed": String(coopDestacada === c.cnpj), "data-cnpj": c.cnpj,
      onclick: (e) => {
        coopDestacada = coopDestacada === c.cnpj ? null : c.cnpj;
        corpo.querySelectorAll(".chip-coop").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cnpj === coopDestacada)));
        if (aoDestacarCoop) aoDestacarCoop(coopDestacada);
        e.currentTarget.focus();
      },
    },
      h("i", { class: "chip-ponto", style: { background: c.cor || "#7A8A80" }, "aria-hidden": "true" }),
      h("span", { class: "chip-nome" }, c.nome_curto),
      h("span", { class: "chip-n" }, plural(c.n_pacs, "agência", "agências"))));
    return h("section", { class: "secao" },
      h("h3", { class: "rotulo" }, atua ? "Outras cooperativas Sicredi aqui" : "Cooperativas Sicredi aqui"),
      h("div", { class: "chips-coop" }, ...chips),
      h("p", { class: "nota" }, "Toque para ver a área no mapa."));
  }

  function linhaFonte(ind) {
    return fmtIndicador(ind).fonte || "Fonte não registrada";
  }

  function blocoIndicadores(mun) {
    const ind = mun.ind || {};
    const kpis = DESTAQUES.map(([k, rotulo]) => h("button", {
      type: "button", class: "kpi", onclick: () => abrirFonte(ind[k], meta, rotulo),
      "aria-label": `${rotulo}: ${textoIndicador(ind[k])}. Fonte: ${linhaFonte(ind[k])}. Ver detalhes da fonte`,
    },
      h("strong", { class: valido(ind[k]) ? "kpi-valor" : "kpi-valor nd" }, textoCurto(k, ind[k])),
      h("span", { class: "kpi-rotulo" }, rotulo),
      h("span", { class: "kpi-fonte" }, linhaFonte(ind[k]))));

    const idTodos = "painel-todos";
    const todos = h("ul", { id: idTodos, class: "lista-ind", hidden: true },
      ...DEMAIS.filter(([k]) => ind[k]).map(([k, rotulo]) => h("li", {},
        h("button", { type: "button", class: "ind-linha", onclick: () => abrirFonte(ind[k], meta, rotulo) },
          h("span", { class: "ind-rotulo" }, rotulo),
          h("span", { class: "ind-valor" }, textoIndicador(ind[k])),
          h("span", { class: "ind-fonte" }, linhaFonte(ind[k]))))));
    const verTodos = h("button", {
      type: "button", class: "ver-todos", "aria-expanded": "false", "aria-controls": idTodos,
      onclick: () => {
        todos.hidden = !todos.hidden;
        verTodos.setAttribute("aria-expanded", String(!todos.hidden));
        verTodos.firstChild.textContent = todos.hidden ? "Ver todos os indicadores" : "Ocultar indicadores";
        if (!todos.hidden && estado === "meio") definirEstado("cheio");
      },
    }, "Ver todos os indicadores", h("span", { class: "seta", "aria-hidden": "true" }, "›"));

    return h("section", { class: "secao" },
      h("h3", { class: "rotulo" }, "Município"),
      h("div", { class: "kpis" }, ...kpis),
      h("p", { class: "nota" }, "Toque num número para ver a fonte oficial."),
      verTodos, todos);
  }

  function mostrar(id) {
    const mun = municipios[String(id)];
    if (!mun) return;
    atual = String(id);
    if (coopDestacada && aoDestacarCoop) aoDestacarCoop(null);
    coopDestacada = null;
    titulo.textContent = mun.nome;
    const regiao = mun.culturas_oficial ? NOME_REGIAO[mun.regiao_culturas] : null;
    local.textContent = [UF_NOME[mun.uf] || mun.uf, regiao].filter(Boolean).join(" · ");
    corpo.replaceChildren(
      blocoVeredito(atual, mun),
      blocoCoops(mun),
      blocoIndicadores(mun),
      h("footer", { class: "painel-rodape" },
        h("span", {}, `Dados de ${dataBr(meta.versao_dados)}`),
        h("span", { class: "assinatura" }, "MapaCoop · Lu System")));
    corpo.scrollTop = 0;
    if (estado === "fechado") definirEstado("meio");
    titulo.focus({ preventScroll: true });
  }

  function fecharPainel() {
    if (estado === "fechado") return;
    if (coopDestacada && aoDestacarCoop) aoDestacarCoop(null);
    coopDestacada = null;
    const tinhaFoco = el.contains(document.activeElement);
    definirEstado("fechado");
    const busca = document.getElementById("busca-campo");
    // No celular, focar a busca abriria o teclado: só devolve o foco no desktop.
    if (tinhaFoco) {
      if (busca && ehDesktop()) busca.focus({ preventScroll: true });
      else document.activeElement.blur();
    }
  }

  fechar.addEventListener("click", () => fecharPainel());
  alca.addEventListener("click", () => definirEstado(estado === "cheio" ? "meio" : "cheio"));
  // Rolar o conteúdo com o painel na metade expande para a altura cheia.
  corpo.addEventListener("scroll", () => { if (estado === "meio" && corpo.scrollTop > 8 && !ehDesktop()) definirEstado("cheio"); }, { passive: true });

  // ---- arrastar (só < 900px) ----
  let arrasto = null;
  topo.addEventListener("pointerdown", (e) => {
    if (ehDesktop() || estado === "fechado" || e.button > 0) return;
    if (e.target.closest(".painel-fechar")) return;
    arrasto = { y0: e.clientY, t0: performance.now(), base: el.getBoundingClientRect().top, movendo: false, id: e.pointerId };
  });
  topo.addEventListener("pointermove", (e) => {
    if (!arrasto || e.pointerId !== arrasto.id) return;
    const dy = e.clientY - arrasto.y0;
    if (!arrasto.movendo) {
      if (Math.abs(dy) < 6) return;
      arrasto.movendo = true;
      try { topo.setPointerCapture(e.pointerId); } catch { /* ponteiro já liberado */ }
      el.classList.add("arrastando");
    }
    const alturaTela = window.innerHeight;
    const topoMin = alturaTela - el.offsetHeight; // painel em 90%
    const y = Math.min(Math.max(arrasto.base + dy, topoMin), alturaTela);
    el.style.transform = `translateY(${y - topoMin}px)`;
  });
  const soltar = (e) => {
    if (!arrasto || e.pointerId !== arrasto.id) return;
    const a = arrasto;
    arrasto = null;
    if (!a.movendo) return;
    el.classList.remove("arrastando");
    alca.dataset.ignorarClique = "1";
    setTimeout(() => delete alca.dataset.ignorarClique, 0);
    const dy = e.clientY - a.y0;
    const vel = dy / Math.max(performance.now() - a.t0, 1); // px/ms
    const alturaTela = window.innerHeight;
    const visivel = (alturaTela - (a.base + dy)) / alturaTela; // fração visível
    let alvo;
    if (vel > 0.6) alvo = estado === "cheio" && visivel > 0.4 ? "meio" : "fechado";
    else if (vel < -0.6) alvo = "cheio";
    else alvo = visivel > 0.675 ? "cheio" : visivel > 0.22 ? "meio" : "fechado";
    if (alvo === "fechado") fecharPainel();
    else definirEstado(alvo);
  };
  topo.addEventListener("pointerup", soltar);
  topo.addEventListener("pointercancel", soltar);
  topo.addEventListener("click", (e) => {
    if (alca.dataset.ignorarClique) { e.stopPropagation(); e.preventDefault(); }
  }, true);

  // Esc fecha o painel (diálogos modais tratam o próprio Esc).
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || e.defaultPrevented || estado === "fechado") return;
    if (document.querySelector("dialog[open]")) return;
    fecharPainel();
  });

  definirEstado("fechado");

  return {
    mostrar,
    fechar: fecharPainel,
    get atual() { return atual; },
    get estado() { return estado; },
  };
}
