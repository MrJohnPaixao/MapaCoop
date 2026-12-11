# MapaCoop · Lu System

App (PWA) para responder, em segundos e **sem internet**, à pergunta:
**"A Sicredi das Culturas — ou outra cooperativa Sicredi — atua nesta cidade?"**

Cobre todos os municípios do **Rio Grande do Sul** e de **Minas Gerais**. Digite o nome da
cidade (acentos e maiúsculas não importam) e o painel mostra o veredito, as cooperativas
Sicredi com agência no município e indicadores do IBGE, cada um com a sua fonte oficial.

Depois do primeiro acesso com internet, o app funciona offline (Service Worker): mapa, busca,
painel e dados ficam salvos no aparelho. No celular, use "Instalar" / "Adicionar à tela inicial".

## "Área oficial" × "tem agência"

- **Área oficial**: o município faz parte da área de atuação da Sicredi das Culturas pela
  lista mantida pelo autor (estatuto), em `data/manual/culturas_area_oficial.json`. A
  cooperativa **atua** ali mesmo que não tenha agência na cidade.
- **Tem agência**: o Banco Central registra ao menos um posto de atendimento (PA) da
  cooperativa no município. Uma cidade pode ter agência de uma cooperativa sem estar na área
  oficial dela, e vice-versa — o app sempre diz qual das duas situações vale.

## Como rodar localmente

Precisa só de um servidor HTTP estático (o Service Worker não funciona via `file://`):

- Windows: dê dois cliques em `INICIAR_SERVIDOR.bat`, ou
- em qualquer sistema: `python -m http.server 8080` na raiz do projeto.

Abra <http://localhost:8080>. Para testar no celular, use o IP do computador na mesma rede
Wi-Fi (o modo offline/instalação exige HTTPS fora de `localhost`; em produção o GitHub Pages já
serve HTTPS).

## Estrutura

```
index.html              página única do app
manifest.json           manifesto PWA (nome, cores, ícones)
sw.js                   Service Worker: cache offline e aviso de dados novos
css/tokens.css          cores, fontes, espaçamentos (Sicredi + Lu System)
css/app.css             interface
js/app.js               orquestração: dados → mapa → busca → painel; SW, avisos, offline
js/dados.js             carrega data/v2 e confere que todos têm a mesma versão
js/mapa.js              mapa MapLibre (camadas próprias + base CARTO opcional)
js/campo-busca.js       campo de busca com sugestões
js/busca.js, texto.js   índice e normalização da busca
js/painel.js            painel do município, fonte do dado, resumo
js/veredito.js          regra "atua / não atua"
js/proximidade.js       município da Culturas mais próximo
js/formatos.js, dom.js  formatação pt-BR e utilitários de DOM
lib/                    MapLibre GL (local, sem CDN)
fonts/                  Orbitron, Exo 2 e Inter (woff2 locais, licença OFL)
icons/                  ícones do app
data/v2/                dados publicados (gerados pelo pipeline — não editar à mão)
data/manual/            listas mantidas pelo autor (área oficial, fusões/renomeações)
pipeline/               código Python que baixa, monta e valida os dados
scripts/                atualizar_dados.py (gera data/v2), dados_mudaram.py e registrar_falha.py
                        (usados pela Action),
                        sw_hash.mjs (`npm run sw:hash`: atualiza HASH_SHELL em sw.js)
tests/                  testes do pipeline (pytest) e do app (node --test)
.github/workflows/      testes em PR/push e atualização mensal dos dados
```

## Fontes dos dados

- **IBGE / SIDRA**: estimativa de população (tabela 6579); Censo 2022 — população, idade, sexo,
  situação urbana/rural (tabelas 4714, 9514, 9923) e trabalho e rendimento (tabela 10268);
  PIB dos municípios (tabela 5938).
- **IBGE — Malha municipal 2025**: contornos dos municípios e estados.
- **Banco Central — API Olinda, `PostosAtendimento`**: agências (PAs) das cooperativas Sicredi
  por município.
- **Lista da área oficial da Sicredi das Culturas**: mantida pelo autor em
  `data/manual/culturas_area_oficial.json`.

Cada número no painel mostra, ao toque, a tabela, o período e a data da consulta.

## Formato de `data/v2` (contrato com o app)

Seis arquivos JSON — `meta`, `municipios`, `cooperativas`, `geo-municipios`, `geo-contexto`,
`geo-areas` — todos com o mesmo `versao_dados`. O app recusa um conjunto com versões
misturadas.

- **`versao_dados`**: `"AAAA-MM-DD.<6 hex>"` (ex.: `2026-12-10.689397`) — a data da geração e
  os 6 primeiros dígitos de um hash SHA-256 do conteúdo dos seis arquivos, sem os carimbos
  `versao_dados`, `gerado_em` e `consultado_em`. Dois conjuntos gerados no mesmo dia só têm a
  mesma versão se o conteúdo for idêntico. O app mostra só a data ("dados de 10/12/2026").
- **`meta.json`**: `gerado_em` e `fontes` — `{fonte_id: {nome, tabela, url, periodo,
  consultado_em}}`. Uma fonte pode agrupar várias tabelas (ex.: `ibge_censo` = 4714, 9514,
  9923).
- **`municipios.json`** → `municipios[id7]`: `nome`, `uf`, `centro`, `bbox`, `vizinhos`,
  `coops` (`{cnpj8: nº de PAs}`), `culturas_oficial`, `regiao_culturas` e `ind`.
- **Indicador** (`ind[chave]`): `{valor, unidade, periodo, fonte_id, tabela?, calculo?}`.
  `valor` é `null` quando o IBGE não divulga. `tabela` (opcional) é a tabela SIDRA de onde o
  número veio de fato; a folha "Fonte do dado" mostra e linka essa tabela
  (`https://sidra.ibge.gov.br/tabela/<tabela>`) e, sem ela, usa `meta.fontes[fonte_id]`.
  Indicadores que combinam tabelas (PIB per capita) não têm `tabela` e trazem `calculo`.
- **`cooperativas.json`** → `cooperativas[cnpj8]`: `nome`, `nome_curto`, `cor`, `ufs`,
  `n_pacs`, `municipios`, `area_oficial` (lista só para a Culturas).
- **`geo-*.json`**: GeoJSON. `geo-areas` tem um polígono dissolvido por (`cnpj`, `tipo`),
  com `tipo` = `pacs` (municípios com agência) ou `oficial` (área oficial da Culturas).

## Atualizar os dados (pipeline)

```bash
pip install -r requirements.txt
npm ci
python scripts/atualizar_dados.py
```

O script gera `data/v2/*.json`, `relatorio.md` (resumo das mudanças) e `falhas.json`
(validações que falharam). Use `--sem-rede` para trabalhar só com os caches em `.cache/`.

> **Atenção:** rodando localmente, `data/v2` é **sobrescrito mesmo quando a validação falha**.
> Leia `relatorio.md` e `falhas.json` antes de fazer commit. Se algo estiver errado, descarte
> com `git checkout -- data/v2`. Rodar de novo compara contra os dados já sobrescritos e deixa
> de apontar as mesmas mudanças.

### Atualização mensal automática

A Action **Atualizar dados** (`.github/workflows/atualizar-dados.yml`) roda todo dia 5 (e pode
ser disparada à mão em *Actions → Atualizar dados → Run workflow*). Ela roda os testes, gera os
dados, roda os testes JS contra os dados novos e, se algo mudou, **abre um PR** com o
`relatorio.md` na descrição. Se alguma validação ou os testes JS falharem, o PR é aberto como
**rascunho (draft)** — revise antes de aprovar.

> **Feche ou faça o merge do PR do mês anterior antes da próxima execução.** Com o PR ainda
> aberto, a Action só atualiza o branch `dados/atualizacao-mensal`: o PR continua no estado em
> que estava e **não** vira rascunho, mesmo que agora haja falhas.

Configuração única no GitHub, necessária para a Action conseguir abrir o PR:
**Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests"**.

### Fusões e renomeações de cooperativas

A validação acusa "cooperativa sumiu" quando um CNPJ presente nos dados anteriores não aparece
mais. Quando isso for uma fusão (ou renomeação) real, registre-a em
`data/manual/cooperativas_alteracoes.json` e rode o pipeline de novo:

```json
{
  "fusoes": [
    { "de": "12345678", "para": "90729369", "data": "2027-03", "nota": "Coop X incorporada pela Culturas" }
  ],
  "renomeacoes": [
    { "cnpj": "90729369", "de": "Nome antigo", "para": "Nome novo", "data": "2027-03" }
  ]
}
```

`de` (nas fusões) é o CNPJ base (8 dígitos) da cooperativa que deixou de existir; é o campo que a
validação usa. Os demais campos documentam a alteração.

## Testes

```bash
pytest -m "not rede"   # pipeline (sem acessar a internet)
npm run test:js        # lógica do app e do Service Worker
```

No GitHub, `.github/workflows/testes.yml` roda as duas suítes em PRs abertos por pessoas e
em push para `main`/`v2`. O PR mensal de dados é aberto pela Action com o `GITHUB_TOKEN` e,
por isso, **não** dispara esse workflow; em compensação, `atualizar-dados.yml` roda o pytest
antes de gerar os dados e `npm run test:js` depois (contra o `data/v2` novo) — uma falha nos
testes JS deixa o PR como rascunho.

## Atualizações do app (Service Worker)

- **Dados novos**: o app abre sempre com o conjunto salvo e, em segundo plano, confere a
  `versao_dados` do `meta.json` no servidor. Se mudou, aparece "Nova versão dos dados
  disponível — Atualizar"; o Service Worker baixa da rede um conjunto novo inteiro (código do
  app e dados), confere que os seis arquivos de dados são da mesma versão e só então o app
  recarrega. Nunca mistura dados antigos e novos.
- **Código do app** (HTML, CSS, JS, ícones, fontes): é servido do cache. `HASH_SHELL` em
  `sw.js` é o hash do conteúdo desses arquivos: ao alterar qualquer um deles, rode
  **`npm run sw:hash`** e faça commit do `sw.js` junto. Assim o `sw.js` muda, os aparelhos
  instalam a versão nova e aparece "Nova versão do app disponível — Atualizar". Se esquecer,
  o teste `tests/js/sw.test.js` falha (no CI também). Mudanças só em `data/v2` (como o PR
  mensal) não entram no hash.
- Ao criar um módulo novo em `js/`, acrescente-o a `APP_SHELL` em `sw.js` — o teste
  `tests/js/sw.test.js` falha se algum módulo importado ficar de fora.
