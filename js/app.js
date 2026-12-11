// app.js — orquestração do MapaCoop v2: dados → mapa → busca → painel.
// (Task 12 acrescenta aqui: Service Worker, recuperação de DadosInconsistentes,
//  indicador offline, aviso de atualização e banner de instalação.)
import { carregarDados } from "./dados.js";
import { criarMapa } from "./mapa.js";
import { criarBusca } from "./campo-busca.js";
import { criarPainel, abrirResumo } from "./painel.js";

const $ = (id) => document.getElementById(id);

function mostrarErro(msg) {
  const el = $("app-erro");
  el.textContent = msg;
  el.hidden = false;
}

async function iniciar() {
  document.body.classList.add("carregando");
  const dados = await carregarDados();

  let mapa, busca, painel;

  function irPara(id) {
    const mun = dados.municipios[String(id)];
    if (!mun) return;
    busca.definirTexto(mun.nome);
    painel.mostrar(id);
    mapa.focar(id);
  }

  mapa = criarMapa($("mapa"), dados, { aoTocarMunicipio: irPara });
  busca = criarBusca($("busca"), dados.indice, {
    aoEscolher: irPara,
    municipios: dados.municipios,
    cooperativas: dados.cooperativas,
  });
  painel = criarPainel($("painel"), dados, {
    aoIrPara: irPara,
    aoDestacarCoop: (cnpj) => mapa.destacarCoops(cnpj ? [cnpj] : []),
    aoMudarEstado: (aberto) => {
      document.body.classList.toggle("painel-aberto", aberto);
      mapa.definirPainel(aberto);
      if (!aberto) busca.definirTexto("");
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
}

iniciar().catch((e) => {
  console.error(e);
  document.body.classList.remove("carregando");
  mostrarErro("Não foi possível carregar os dados. Verifique a conexão e recarregue a página.");
});
