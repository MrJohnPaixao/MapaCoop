// app.js — orquestração do MapaCoop v2: dados → mapa → busca → painel,
// mais o lado PWA: Service Worker, recuperação de DadosInconsistentes,
// indicador offline, aviso de atualização e banner de instalação.
import { carregarDados, DadosInconsistentes } from "./dados.js";
import { criarMapa } from "./mapa.js";
import { criarBusca } from "./campo-busca.js";
import { criarPainel, abrirResumo } from "./painel.js";
import { coopsParaDestacar } from "./veredito.js";
import { h, dataBr, ehDesktop } from "./dom.js";

const $ = (id) => document.getElementById(id);

const FLAG_RECUPERACAO = "mapacoop-recuperacao";
const CHAVE_INSTALAR = "mapacoop-instalar-dispensado-ate";
const TRINTA_DIAS = 30 * 24 * 60 * 60 * 1000;

function mostrarErro(msg) {
  const el = $("app-erro");
  el.textContent = msg;
  el.hidden = false;
}

// ---------- Avisos (toast, offline, instalação) ----------

const avisos = h("div", { class: "avisos", "aria-live": "polite" });
document.body.append(avisos);

function aviso(classe, ...filhos) {
  const el = h("div", { class: `aviso ${classe}` }, ...filhos);
  avisos.append(el);
  return el;
}

let toast = null;
function mostrarToast(texto, acao) {
  if (toast) toast.remove();
  const botao = h("button", { type: "button", class: "aviso-acao" }, "Atualizar");
  const fechar = h("button", { type: "button", class: "aviso-fechar", "aria-label": "Dispensar aviso" }, "×");
  toast = aviso("aviso-toast", h("span", { class: "aviso-texto" }, texto), botao, fechar);
  fechar.addEventListener("click", () => { toast.remove(); toast = null; });
  botao.addEventListener("click", async () => {
    botao.disabled = true;
    botao.textContent = "Atualizando…";
    try {
      await acao();
    } catch (e) {
      console.error(e);
      botao.disabled = false;
      botao.textContent = "Tentar de novo";
    }
  });
}

// ---------- Service Worker ----------

const temSw = "serviceWorker" in navigator;
function registrarSw() {
  if (!temSw) return;
  const tinhaControle = !!navigator.serviceWorker.controller;

  navigator.serviceWorker.addEventListener("message", (e) => {
    const msg = e.data || {};
    if (msg.tipo === "dados-novos") {
      mostrarToast("Nova versão dos dados disponível", atualizarDados);
    }
  });

  // Um SW novo (sw.js alterado) assumiu: o app em memória é da versão anterior.
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (tinhaControle) mostrarToast("Nova versão do app disponível", async () => location.reload());
  });

  navigator.serviceWorker.register("sw.js")
    .then((reg) => reg.update().catch(() => {}))
    .catch((e) => console.warn("Service Worker não registrado:", e));
}

// Pede ao SW um conjunto novo e completo de dados; só recarrega quando estiver pronto.
function atualizarDados() {
  const sw = navigator.serviceWorker.controller;
  if (!sw) { location.reload(); return Promise.resolve(); }
  return new Promise((resolve, reject) => {
    const tempo = setTimeout(() => { limpar(); reject(new Error("tempo esgotado")); }, 120000);
    function aoMsg(e) {
      const msg = e.data || {};
      if (msg.tipo === "dados-prontos") { limpar(); resolve(); location.reload(); }
      else if (msg.tipo === "dados-erro") { limpar(); reject(new Error(msg.erro)); }
    }
    function limpar() { clearTimeout(tempo); navigator.serviceWorker.removeEventListener("message", aoMsg); }
    navigator.serviceWorker.addEventListener("message", aoMsg);
    sw.postMessage({ tipo: "atualizar-dados" });
  });
}

// DadosInconsistentes: apaga os caches do app (menos o basemap), remove o SW
// e recarrega uma vez; o flag na sessão impede laço de recargas.
async function recuperarInconsistencia() {
  if (sessionStorage.getItem(FLAG_RECUPERACAO)) return false;
  sessionStorage.setItem(FLAG_RECUPERACAO, String(Date.now()));
  try {
    if ("caches" in window) {
      const nomes = await caches.keys();
      await Promise.all(nomes
        .filter((n) => n.startsWith("mapacoop-") && n !== "mapacoop-v2-tiles")
        .map((n) => caches.delete(n)));
    }
    if (temSw) {
      const regs = await navigator.serviceWorker.getRegistrations();
      await Promise.all(regs.map((r) => r.unregister()));
    }
  } catch (e) {
    console.warn("Falha ao limpar caches:", e);
  }
  location.reload();
  return true;
}

// ---------- Indicador offline ----------

function iniciarIndicadorOffline(meta) {
  const el = aviso("aviso-offline", h("i", { class: "aviso-ponto", "aria-hidden": "true" }),
    `offline · dados de ${dataBr(meta?.versao_dados)}`);
  const atualizar = () => { el.hidden = navigator.onLine; };
  window.addEventListener("online", atualizar);
  window.addEventListener("offline", atualizar);
  atualizar();
}

// ---------- Banner de instalação ----------

let pedidoInstalacao = null;
let podeMostrarInstalacao = false;

function instalacaoDispensada() {
  try { return Number(localStorage.getItem(CHAVE_INSTALAR) || 0) > Date.now(); } catch { return false; }
}

let bannerInstalar = null;
function mostrarBannerInstalacao() {
  if (!pedidoInstalacao || !podeMostrarInstalacao || bannerInstalar || instalacaoDispensada()) return;
  const instalar = h("button", { type: "button", class: "aviso-acao" }, "Instalar");
  const fechar = h("button", { type: "button", class: "aviso-fechar", "aria-label": "Agora não" }, "×");
  bannerInstalar = aviso("aviso-instalar",
    h("span", { class: "aviso-texto" }, "Instale o MapaCoop para consultar sem internet"), instalar, fechar);
  const sumir = () => { if (bannerInstalar) bannerInstalar.remove(); bannerInstalar = null; };
  fechar.addEventListener("click", () => {
    try { localStorage.setItem(CHAVE_INSTALAR, String(Date.now() + TRINTA_DIAS)); } catch { /* modo privado */ }
    sumir();
  });
  instalar.addEventListener("click", async () => {
    const pedido = pedidoInstalacao;
    pedidoInstalacao = null;
    sumir();
    if (!pedido) return;
    pedido.prompt();
    const { outcome } = await pedido.userChoice;
    if (outcome !== "accepted") {
      try { localStorage.setItem(CHAVE_INSTALAR, String(Date.now() + TRINTA_DIAS)); } catch { /* modo privado */ }
    }
  });
}

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  pedidoInstalacao = e;
  mostrarBannerInstalacao();
});
window.addEventListener("appinstalled", () => {
  pedidoInstalacao = null;
  if (bannerInstalar) { bannerInstalar.remove(); bannerInstalar = null; }
});

// ---------- App ----------

async function iniciar() {
  document.body.classList.add("carregando");
  const recuperando = !!sessionStorage.getItem(FLAG_RECUPERACAO);
  // Na tentativa de recuperação, revalida com o servidor em vez de usar o cache HTTP.
  const dados = await carregarDados(recuperando ? (u) => fetch(u, { cache: "no-cache" }) : fetch);
  sessionStorage.removeItem(FLAG_RECUPERACAO);

  let mapa, busca, painel;

  function irPara(id) {
    const mun = dados.municipios[String(id)];
    if (!mun) return;
    busca.definirTexto(mun.nome);
    // Avisa o mapa do painel antes de focar: um único enquadramento, sem tranco.
    mapa.definirPainel(true, { reenquadrar: false });
    mapa.focar(id);
    painel.mostrar(id);
    // Spec §10: ao escolher o município, realça as cooperativas presentes nele.
    mapa.destacarCoops(coopsParaDestacar(mun));
  }

  mapa = criarMapa($("mapa"), dados, { aoTocarMunicipio: irPara });
  busca = criarBusca($("busca"), dados.indice, {
    aoEscolher: irPara,
    municipios: dados.municipios,
    cooperativas: dados.cooperativas,
  });
  painel = criarPainel($("painel"), dados, {
    aoIrPara: irPara,
    // Chip ligado: só aquela coop; chip desligado: volta às coops do município.
    aoDestacarCoop: (cnpj) => mapa.destacarCoops(
      coopsParaDestacar(painel && painel.atual ? dados.municipios[painel.atual] : null, cnpj)),
    aoMudarEstado: (aberto) => {
      document.body.classList.toggle("painel-aberto", aberto);
      mapa.definirPainel(aberto);
      if (!aberto) {
        busca.definirTexto("");
        mapa.limparFoco(); // tira o polígono selecionado e o marcador
        mapa.destacarCoops([]);
      }
    },
  });

  // Atalhos de região.
  document.querySelectorAll("[data-regiao]").forEach((b) =>
    b.addEventListener("click", () => mapa.enquadrar(b.dataset.regiao)));

  // Camada "Outras cooperativas".
  const camada = $("camada-outras");
  camada.addEventListener("click", () => {
    const ligar = camada.getAttribute("aria-pressed") !== "true";
    camada.setAttribute("aria-pressed", String(ligar));
    mapa.mostrarOutrasCoops(ligar);
  });

  $("abrir-resumo").addEventListener("click", () =>
    abrirResumo(dados, { aoEnquadrar: (regiao) => { painel.fechar(); mapa.enquadrar(regiao); } }));

  mapa.enquadrar("tudo");
  document.body.classList.remove("carregando");
  if (ehDesktop()) busca.focar(); // no celular abriria o teclado

  iniciarIndicadorOffline(dados.meta);
  podeMostrarInstalacao = true;
  mostrarBannerInstalacao();
}

function ehFalhaDeRede(e) {
  return !navigator.onLine || e instanceof TypeError;
}

registrarSw();

iniciar().catch(async (e) => {
  console.error(e);
  if (e instanceof DadosInconsistentes) {
    if (await recuperarInconsistencia()) return;
    sessionStorage.removeItem(FLAG_RECUPERACAO);
    document.body.classList.remove("carregando");
    mostrarErro("Os dados estão sendo atualizados no servidor. Tente de novo em alguns minutos.");
    return;
  }
  document.body.classList.remove("carregando");
  mostrarErro(ehFalhaDeRede(e)
    ? "Sem conexão e sem dados salvos. Abra o app uma vez com internet."
    : "Não foi possível carregar os dados. Verifique a conexão e recarregue a página.");
});
