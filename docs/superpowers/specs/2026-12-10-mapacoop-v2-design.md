# MapaCoop v2 — Design

Data: 2026-12-10 · Status: aguardando aprovação do autor

## 1. Intenção

O MapaCoop é uma ferramenta de bolso, criada pelo próprio autor (Sicredi das Culturas RS/MG), para responder rápido — inclusive **sem internet** — a uma pergunta que surge no dia a dia:

> Um prospect ou associado cita uma cidade. **A minha cooperativa atua nela? Se não, qual cooperativa Sicredi atua?**

Os dados demográficos são contexto da cidade. Como gerentes e gerentes regionais às vezes questionam esses números, **cada número precisa ser rastreável à fonte oficial** e a base precisa de uma **rotina de atualização**.

## 2. Objetivos

1. **Consulta em segundos:** busca em destaque → mapa voa até a cidade → painel responde "atua / não atua", quais outras cooperativas Sicredi estão ali e, se não atuamos, onde fica o município mais próximo em que atuamos.
2. **Cobertura completa RS + MG:** todos os municípios dos dois estados (~1.350) e todas as cooperativas Sicredi com presença neles (38 no RS, 21 em MG, base BCB de 09/12/2026).
3. **Área de atuação perceptível** de cada cooperativa no mapa.
4. **Fronteiras municipais perfeitas:** vizinhos compartilham exatamente a mesma divisa — sem frestas, sobreposições ou "polígonos entre eles".
5. **Dados recentes e confiáveis**, com fonte, ano e data de atualização visíveis em cada número.
6. **Atualização mensal automatizada com revisão humana.**
7. **Novo visual (direção C · Híbrido)** e UX revista, mobile-first, PWA offline.

## 3. Não-objetivos

- Cooperativas fora do Sicredi (Sicoob, Cresol, Unicred…) — possível fase futura.
- Estados além de RS e MG com dados completos (vizinhos aparecem só como contexto visual).
- Login, backend próprio ou banco de dados: segue site estático no GitHub Pages.
- Reescrever com framework/TypeScript.

## 4. Anti-objetivos (seria fracasso mesmo "funcionando")

- Um número sem fonte/data, ou um cálculo nosso apresentado como dado oficial.
- Dizer "não atua" quando a cidade é da área oficial da cooperativa (por confundir agência com área).
- App que não abre ou não busca offline, ou que fica pesado demais para celular.
- Dados novos publicados para os gerentes sem o autor revisar.

## 5. Restrições

- Hospedagem: GitHub Pages (`mapacoop.lusystem.com.br`), publicação a partir da `main`.
- Offline-first (Service Worker); funcionar em iPhone (safe-area) e Android.
- Stack atual: MapLibre GL (local em `lib/`), JS puro, scripts Python para dados.
- Fontes de dados apenas oficiais/primárias (IBGE, Banco Central).
- Payload de dados total alvo: **≤ 3 MB gzip** para RS+MG com geometria e indicadores.

## 6. Abordagens consideradas

| Abordagem | Prós | Contras |
|---|---|---|
| **1. Evoluir a stack atual (escolhida)** — MapLibre + JS puro (organizado em módulos ES), pipeline Python, GitHub Pages | Menor risco, sem infraestrutura nova, dados cabem no celular | Sem tipagem; disciplina de organização fica por nossa conta |
| 2. Reescrever com Vite + TypeScript | Manutenção melhor a longo prazo | Refaz tudo sem ganho visível ao usuário |
| 3. Framework de UI (Svelte/Preact) | Componentização | Peso extra para um app de mapa + busca + painel |

Escolha: **1** (decisão do Claude, aceita pelo autor).

## 7. Decisões tomadas com o autor

### 7.1 O que significa "a cooperativa atua na cidade" — opção C
- **Sicredi das Culturas (cooperativa do autor):** área **oficial** = lista atual de 80 municípios (`meta.municipios_atuacao`, regiões MG Oeste/Sul, MG Leste/Caratinga, RS Noroeste). Complementada pela presença de agência (BCB).
- **Demais cooperativas:** **presença com agência/PAC** segundo o Banco Central (dataset *Postos de Atendimento*, serviço Olinda `Informes_PostosDeAtendimento`, campos `Cnpj`, `NomeIf`, `MunicipioIbge`, `TipoPosto`, `Posicao`).
- A UI distingue sempre **"área oficial"** de **"tem agência"**. A estrutura de dados permite acrescentar a área oficial de outra cooperativa no futuro (lista manual versionada no repositório).

### 7.2 Visual — direção C · Híbrido
- **Mapa claro** (legível ao sol): municípios em cinza-esverdeado neutro, divisas brancas finas.
- **Área da Culturas** em verdes Sicredi (tons extraídos do manual em `marca sicredi/`), contorno externo dissolvido mais escuro; cidade selecionada em escuro (Deep Space `#0A0F1E`) com marcador Lima Lunar `#C8FF00`.
- **Busca e painel escuros** com a assinatura Lu System (Deep Space / Nebula Dark, tipografia da marca).
- O "veredito" (atua / não atua) é o elemento de maior destaque do painel: bloco verde Sicredi sólido com ✓ quando atua; tratamento neutro/âmbar quando não atua.
- Mockup de referência: `.superpowers/brainstorm/*/content/visual-style.html`, opção C.

### 7.3 Confiabilidade dos dados
- Todo indicador carrega `fonte`, `tabela` (ex.: SIDRA 6579), `periodo` e `atualizado_em`; a UI mostra a linha de fonte e um toque abre detalhe com link para a tabela oficial.
- Cálculos próprios (ex.: PIB per capita = PIB 2023 ÷ população estimada do mesmo critério) marcados como **"cálculo"**, com a fórmula.

### 7.4 Rotina de atualização — mensal, via Pull Request
- GitHub Action agendada (mensal + disparo manual) roda o pipeline, valida e, havendo mudança, **abre um PR** com resumo legível (ex.: "População estimada 2027 publicada"; "Sicredi X: +1 agência em Y"). O autor aprova o merge → Pages publica → o PWA detecta nova versão de dados.
- Validações que bloqueiam o PR (marcam como falha): municípios faltando, código IBGE inválido, variação de população > ±15% num município, cooperativa que sumiu por inteiro, arquivo acima do limite de tamanho.

## 8. Fontes de dados (validadas em 2026-12-10)

| Dado | Fonte | Mais recente | Observação |
|---|---|---|---|
| População estimada | IBGE SIDRA **6579** | **2026** | Substitui o Censo 2022 como número principal de população |
| População, área, densidade (censo) | IBGE SIDRA 4714 | 2022 | Mantém como referência censitária |
| Sexo e idade | IBGE SIDRA 9514 | 2022 | Só existe no Censo |
| Urbana / rural | IBGE SIDRA 9923 | 2022 | Só existe no Censo |
| Ocupação | IBGE SIDRA 10268 | 2022 | Sigilo amostral em alguns municípios |
| PIB municipal | IBGE SIDRA 5938 | 2023 | PIB 2024 ainda não publicado; o pipeline pega o ano mais recente automaticamente |
| Malha municipal | IBGE Malha Municipal Digital **2025** | 2025 | Shapefiles já no repo (`MG_Municipios_2025/`); RS 2025 a baixar do IBGE |
| Agências/PACs Sicredi | BCB Olinda `Informes_PostosDeAtendimento` | posição 09/12/2026 | Atualização contínua pelo BCB |
| Área oficial Culturas | Lista mantida pelo autor | — | Arquivo versionado no repo |

Candidatos a avaliar na implementação (não obrigatórios): rendimento domiciliar per capita municipal do Censo 2022 (confirmar tabela com nível municipal — a 10315 é só Brasil); produção agrícola municipal (PAM) por ser relevante a crédito rural.

## 9. Geometria — divisas perfeitas

- Causa atual: simplificação Douglas-Peucker **por polígono** em base de terceiros (geodata-br) → vizinhos simplificados de formas diferentes.
- Solução: partir da **malha oficial IBGE 2025** e simplificar de forma **topológica** (arcos compartilhados simplificados uma única vez — ex.: mapshaper `-simplify` com `keep-shapes`, ou TopoJSON). Resultado: divisas idênticas entre vizinhos.
- Derivados no mesmo processo: contorno **dissolvido** da área de cada cooperativa e dos estados, centroides/pontos internos para rótulos e para "município mais próximo".
- Estados vizinhos (SP, PR, SC, RJ, ES, GO, BA, DF): só contorno estadual como contexto.

## 10. Experiência (comportamento esperado)

- **Abertura:** busca em destaque; mapa enquadrando RS+MG com a área da Culturas destacada.
- **Busca:** tolerante a acentos e erros pequenos, sugestões enquanto digita, mostra UF e um selo (Culturas / outra coop / nenhuma). Teclado no desktop (↑↓ Enter Esc).
- **Ao escolher a cidade:** voo animado (`flyTo`/`fitBounds`) até o município, destaque do polígono, painel abre (bottom sheet no celular, lateral no desktop) com:
  1. **Veredito** Culturas: atua (área oficial / com agência) ou não atua.
  2. Se não atua: **município mais próximo onde a Culturas atua** (e distância aproximada), com toque para ir até ele.
  3. **Outras cooperativas Sicredi** presentes (chip com cor da coop + nº de agências); toque destaca a área daquela coop no mapa.
  4. **Indicadores** com linha de fonte; toque mostra detalhe e link oficial.
- **Cooperativas no mapa:** camada "Outras cooperativas" ligável/desligável; cada coop com cor própria discreta (contorno dissolvido + preenchimento leve). **Decisão do autor: a área das outras cooperativas é mostrada apenas como os municípios onde têm agência ("manchas") — sem zona de influência interpolada.** Ao tocar num município, os contornos das coops presentes nele são realçados. Municípios com várias coops: o mapa não tenta pintar todas — o painel lista; no mapa, realce sob demanda.
- **Limítrofes:** deixa de ser aba; vira informação ("vizinho da nossa área") e um filtro visual.
- **Offline:** todo dado de RS+MG pré-cacheado; mapa base (tiles) opcional — sem internet o mapa continua legível só com nossos polígonos. Indicador discreto "offline · dados de DD/MM/AAAA".
- **Atualização do app:** aviso "Nova versão dos dados disponível — atualizar".

## 11. Decisões do Claude (após revisão — autor pode contestar)

- **Filtro Sicredi no BCB:** `Segmento == "Cooperativa de Crédito"` **e** `NomeIf` contém "SICREDI". Exclui banco, centrais e confederação. Identidade de cada cooperativa = `Cnpj` (8 dígitos), nunca o nome. **Culturas = CNPJ `90729369`** (33 PACs em RS+MG em 09/12/2026). Nome curto exibido = trecho após " - " em `NomeIf`, normalizado.
- **Recursos da v1:** filtros de região viram atalhos de enquadramento ("MG Oeste", "MG Leste", "RS") perto da busca; contadores saem do cabeçalho e vão para uma tela "Resumo" (Culturas: nº municípios por região, nº agências); banner de instalação do PWA é mantido, discreto.
- **Validação mensal:** tudo roda **dentro do próprio job agendado** (não depende de outro workflow), então basta o token padrão do GitHub Actions com permissão de abrir PR. Se a validação falhar, o PR é aberto mesmo assim, **como rascunho**, com o relatório de falhas no topo — o autor decide. Fusões de cooperativas: arquivo versionado `data/manual/cooperativas_alteracoes.json` onde o autor registra fusões/renomeações aceitas; a checagem "cooperativa sumiu" ignora as registradas ali.
- **Fontes da marca offline:** Orbitron, Exo 2, Inter e Nunito são licença OFL — arquivos `.woff2` serão incluídos em `fonts/` e pré-cacheados; sai a dependência do Google Fonts.
- **Lista oficial da Culturas:** convertida de nomes para **códigos IBGE** em `data/manual/culturas_area_oficial.json`; o pipeline falha se algum nome não casar exatamente um código. A lista de 80 é assumida como vigente; o arquivo gerado é entregue ao autor para conferência contra o estatuto antes da publicação.

## 12. Deixado para o construtor

- Estrutura exata dos arquivos de dados (separar geometria de atributos, formato GeoJSON/TopoJSON, divisão por estado) — respeitando o limite de payload.
- Paleta das ~40 cooperativas (cores distinguíveis, discretas, acessíveis no mapa claro).
- Algoritmo de busca tolerante e de "município mais próximo" (centroide/ponto interno; distância em linha reta é aceitável).
- Organização do JS em módulos e do build (`scripts/build_standalone.py` hoje inlina tudo em `index.html`).
- Limpeza de arquivos obsoletos (`mapa-cooperativa-standalone.html`, `data/estados_raw.json`, `data/ibge_raw/` se substituído por cache do pipeline, pastas duplicadas de ícones).
- Mapa base claro (ex.: CARTO Positron sem rótulos) e estratégia de cache dos tiles.
