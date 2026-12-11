"""Indicadores municipais do IBGE via SIDRA, sempre no periodo mais recente."""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

SIDRA = "https://apisidra.ibge.gov.br/values"
AGREGADOS = "https://servicodados.ibge.gov.br/api/v3/agregados"
SLEEP = 0.3
NAO_DIVULGADO = {"", None, "-", "...", "..", "X"}

# Faixas etarias agregadas das categorias quinquenais da tabela 9514
FAIXAS = {
    "pop_0_14": [93070, 93084, 93085],
    "pop_15_64": [93086, 93087, 93088, 93089, 93090, 93091, 93092, 93093, 93094, 93095],
    "pop_65_mais": [93096, 93097, 93098, 49108, 49109, 60040, 60041],
}
CODIGOS_IDADE = ",".join(str(c) for c in sum(FAIXAS.values(), []))

NOMES = {
    "ibge_estimativa": "IBGE - Estimativas de População",
    "ibge_censo": "IBGE - Censo Demográfico 2022",
    "ibge_censo_trabalho": "IBGE - Censo Demográfico 2022 (Trabalho e Rendimento)",
    "ibge_pib": "IBGE - PIB dos Municípios",
}


def _get_json(url: str):
    """GET com 3 tentativas e backoff exponencial."""
    req = urllib.request.Request(url, headers={"User-Agent": "MapaCoop-LuSystem/2.0"})
    ultimo = None
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                raise RuntimeError(f"HTTP {e.code} em {url}") from e
            ultimo = e
            time.sleep(1.0 * 2 ** tentativa)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            ultimo = e
            time.sleep(1.0 * 2 ** tentativa)
    raise RuntimeError(f"falha ao baixar {url}: {ultimo}")


def valor_sidra(v) -> float | None:
    if v in NAO_DIVULGADO:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _contagem(v) -> float | None:
    """Em tabelas de contagem, "-" e zero absoluto."""
    return 0.0 if v == "-" else valor_sidra(v)


def pct_urbana(u, r) -> float | None:
    if u is None or r is None or u + r == 0:
        return None
    return u / (u + r) * 100


def per_capita(pib_mil, pop) -> float | None:
    if pib_mil is None or not pop:
        return None
    return pib_mil * 1000 / pop


def periodos(tabela: int, cache_dir: Path | None = None) -> list[str]:
    """Periodos da tabela; com `cache_dir`, grava a lista e a reusa se a rede falhar."""
    arq = Path(cache_dir) / f"periodos-{tabela}.json" if cache_dir else None
    try:
        brutos = _get_json(f"{AGREGADOS}/{tabela}/periodos")
    except RuntimeError:
        if arq is None or not arq.exists():
            raise
        brutos = json.loads(arq.read_text(encoding="utf-8"))
    else:
        if arq is not None:
            arq.parent.mkdir(parents=True, exist_ok=True)
            arq.write_text(json.dumps(brutos), encoding="utf-8")
    return [str(p["id"] if isinstance(p, dict) else p) for p in brutos]


def periodo_mais_recente(tabela: int, cache_dir: Path | None = None) -> str:
    return max(periodos(tabela, cache_dir), key=int)


def buscar_sidra(caminho: str, ids: list[str], cache_dir: Path, lote: int = 100) -> list[dict]:
    """`caminho` traz o marcador {ids}; devolve as linhas de dados (sem cabecalho)."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    linhas: list[dict] = []
    for i in range(0, len(ids), lote):
        url = SIDRA + caminho.replace("{ids}", ",".join(ids[i:i + lote]))
        arq = cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".json")
        dados = None
        if arq.exists():
            try:
                dados = json.loads(arq.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                dados = None  # cache corrompido: rebaixa
        if dados is None:
            dados = _get_json(url)
            tmp = arq.with_suffix(".tmp")
            tmp.write_text(json.dumps(dados), encoding="utf-8")
            os.replace(tmp, arq)
            time.sleep(SLEEP)
        linhas.extend(dados[1:])
    return linhas


def _ind(valor, unidade, periodo, fonte_id, calculo=None, tabela=None) -> dict:
    """`tabela`: tabela SIDRA de onde o valor veio (a fonte_id pode agrupar varias)."""
    d = {"valor": valor, "unidade": unidade, "periodo": periodo, "fonte_id": fonte_id}
    if tabela is not None:
        d["tabela"] = str(tabela)
    if calculo:
        d["calculo"] = calculo
    return d


def _variavel(linhas, var: str) -> dict[str, float | None]:
    return {r["D1C"]: valor_sidra(r["V"]) for r in linhas if r["D2C"] == var}


def montar_indicadores(ids: list[str], cache_dir: Path):
    hoje = date.today().isoformat()
    p = {t: periodo_mais_recente(t, cache_dir) for t in (6579, 4714, 9514, 9923, 10268, 5938)}
    por_mun: dict[str, dict] = {i: {} for i in ids}

    def pedir(tabela, resto):
        return buscar_sidra(f"/t/{tabela}/n6/{{ids}}{resto}", ids, cache_dir)

    def pop_estimada(ano):
        return _variavel(pedir(6579, f"/v/9324/p/{ano}"), "9324")

    est = pop_estimada(p[6579])
    censo = pedir(4714, f"/v/93,6318,614/p/{p[4714]}")
    pop_censo, area, dens = (_variavel(censo, v) for v in ("93", "6318", "614"))

    sexo = pedir(9514, f"/v/93/p/{p[9514]}/c2/4,5/c287/100362/c286/113635")
    homens = {r["D1C"]: _contagem(r["V"]) for r in sexo if r["D4C"] == "4"}
    mulheres = {r["D1C"]: _contagem(r["V"]) for r in sexo if r["D4C"] == "5"}

    idade = pedir(9514, f"/v/93/p/{p[9514]}/c2/6794/c287/{CODIGOS_IDADE}/c286/113635")
    faixas: dict[str, dict[str, float | None]] = {k: {} for k in FAIXAS}
    for r in idade:
        cat, v, mid = int(r["D5C"]), _contagem(r["V"]), r["D1C"]
        for chave, cods in FAIXAS.items():
            if cat in cods:
                faixas[chave].setdefault(mid, []).append(v)
    faixa_val = {
        k: {m: (None if any(x is None for x in vs) else sum(vs)) for m, vs in d.items()}
        for k, d in faixas.items()
    }

    # 9923: "-" = zero absoluto (municipio 100% urbano ou 100% rural)
    urb: dict[str, dict[str, float | None]] = {"1": {}, "2": {}}
    for r in pedir(9923, f"/v/93/p/{p[9923]}/c1/1,2"):
        urb[r["D4C"]][r["D1C"]] = _contagem(r["V"])

    ocup = _variavel(
        pedir(10268, f"/v/675/p/{p[10268]}/c2/6794/c86/95251/c58/95253"), "675")
    pib = _variavel(pedir(5938, f"/v/37/p/{p[5938]}"), "37")

    ano_pib = p[5938]
    if ano_pib in periodos(6579, cache_dir):
        pop_pib, ano_pop, rotulo = pop_estimada(ano_pib), ano_pib, "estimativa"
    else:
        pop_pib, ano_pop, rotulo = pop_censo, p[4714], f"Censo {p[4714]}"

    for i in ids:
        u, r = urb["1"].get(i), urb["2"].get(i)
        pct = pct_urbana(u, r)
        pib_i, pop_i = pib.get(i), pop_pib.get(i)
        pc = per_capita(pib_i, pop_i)
        d = por_mun[i]
        d["populacao"] = _ind(est.get(i), "habitantes", p[6579], "ibge_estimativa", tabela=6579)
        d["populacao_censo"] = _ind(pop_censo.get(i), "habitantes", p[4714], "ibge_censo", tabela=4714)
        d["area_km2"] = _ind(area.get(i), "km²", p[4714], "ibge_censo", tabela=4714)
        d["densidade"] = _ind(dens.get(i), "hab/km²", p[4714], "ibge_censo", tabela=4714)
        d["pop_urbana_pct"] = _ind(
            pct, "%", p[9923], "ibge_censo",
            "população urbana ÷ (urbana + rural) × 100", tabela=9923)
        for chave in FAIXAS:
            d[chave] = _ind(
                faixa_val[chave].get(i), "habitantes", p[9514], "ibge_censo",
                f"Soma das faixas quinquenais do Censo {p[9514]} (tabela 9514)", tabela=9514)
        d["homens"] = _ind(homens.get(i), "habitantes", p[9514], "ibge_censo", tabela=9514)
        d["mulheres"] = _ind(mulheres.get(i), "habitantes", p[9514], "ibge_censo", tabela=9514)
        d["nivel_ocupacao_pct"] = _ind(
            ocup.get(i), "%", p[10268], "ibge_censo_trabalho", tabela=10268)
        d["pib_mil"] = _ind(pib_i, "mil R$", ano_pib, "ibge_pib", tabela=5938)
        d["pib_per_capita"] = _ind(
            pc, "R$/habitante", ano_pib, "ibge_pib",
            f"PIB {ano_pib} ÷ população {ano_pop} ({rotulo})")

    def meta(fonte_id, tabelas, periodo):
        return {"nome": NOMES[fonte_id], "tabela": ",".join(str(t) for t in tabelas),
                "url": f"https://sidra.ibge.gov.br/tabela/{tabelas[0]}",
                "periodo": periodo, "consultado_em": hoje}

    fontes = {
        "ibge_estimativa": meta("ibge_estimativa", [6579], p[6579]),
        "ibge_censo": meta("ibge_censo", [4714, 9514, 9923], p[4714]),
        "ibge_censo_trabalho": meta("ibge_censo_trabalho", [10268], p[10268]),
        "ibge_pib": meta("ibge_pib", [5938], ano_pib),
    }
    return por_mun, fontes
