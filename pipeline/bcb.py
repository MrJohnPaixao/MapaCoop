"""Cooperativas Sicredi a partir dos postos de atendimento (PACs) do BCB (Olinda).

Os dados do BCB nunca sao cacheados entre execucoes: cada rodada baixa tudo de novo.
Qualquer pagina que falhe aborta a busca (nunca ha retorno parcial).
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime

BASE = ("https://olinda.bcb.gov.br/olinda/servico/Informes_PostosDeAtendimento"
        "/versao/v1/odata/PostosAtendimento")
PAGINA = 1000
ORDEM = "Cnpj,MunicipioIbge,NomePosto"  # ordem estavel para $skip
SEGMENTO_COOPERATIVA = "Cooperativa de Crédito"
CNPJ_CULTURAS = "90729369"
# Verde Sicredi, reservado a Culturas; atribuir_cores nunca devolve tons de verde.
COR_CULTURAS = "#3FA110"

# Tons nao-verdes (matiz fora de 75-170 graus), legiveis sobre fundo claro.
PALETA = [
    "#1F5FA8", "#C62828", "#E65100", "#7B1FA2", "#6D4C41", "#D81B60", "#00838F", "#9A6B00",
    "#3949AB", "#AD1457", "#455A64", "#BF360C", "#512DA8", "#0277BD", "#8E24AA", "#A0522D",
]

PARTICULAS = {"da", "das", "de", "do", "dos", "e"}
RE_UF = re.compile(r"^[A-Z]{2}(/[A-Z]{2})+$")
# Siglas avulsas mantidas em maiusculas (UFs e acronimos que aparecem em NomeIf)
SIGLAS = {"RS", "SC", "MG", "ES", "PR", "SP", "MP", "POL"}


def _get_json(url: str):
    """GET com 3 tentativas e backoff exponencial; 4xx falha de imediato."""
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
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            ultimo = e
        time.sleep(1.0 * 2 ** tentativa)
    raise RuntimeError(f"falha ao baixar {url}: {ultimo}")


def _url(uf: str, skip: int) -> str:
    filtro = f"UF eq '{uf}' and contains(NomeIf,'SICREDI')"
    return (f"{BASE}?$format=json"
            "&$select=Cnpj,NomeIf,Segmento,NomePosto,TipoPosto,MunicipioIbge,UF,Posicao"
            f"&$orderby={urllib.parse.quote(ORDEM, safe=',')}"
            f"&$filter={urllib.parse.quote(filtro, safe='')}"
            f"&$top={PAGINA}&$skip={skip}")


def _data(posicao: str):
    return datetime.strptime(posicao, "%d/%m/%Y")


def buscar_pacs(ufs=("RS", "MG")) -> tuple[list[dict], str]:
    """Todos os PACs com 'SICREDI' no nome nas UFs dadas, e a `Posicao` (data-base).

    Se as paginas divergirem na Posicao, vale a mais recente.
    """
    registros: list[dict] = []
    for uf in ufs:
        skip, total_uf = 0, 0
        while True:  # so uma pagina vazia encerra (pagina curta nao prova o fim)
            pagina = _get_json(_url(uf, skip))["value"]
            if not pagina:
                break
            registros.extend(pagina)
            total_uf += len(pagina)
            skip += len(pagina)
        if total_uf == 0:
            raise RuntimeError(f"BCB devolveu zero registros para {uf}")
    posicoes = {r["Posicao"] for r in registros if r.get("Posicao")}
    if not posicoes:
        raise RuntimeError("BCB nao informou Posicao")
    return registros, max(posicoes, key=_data)


def nome_curto(nome_if: str) -> str:
    """'COOPERATIVA ... - SICREDI   ROTA DAS TERRAS' -> 'Sicredi Rota das Terras'."""
    nome = re.sub(r"\s+", " ", nome_if).strip()
    trecho = nome.split(" - ")[-1]
    achado = re.search(r"\bSICREDI\b", trecho.upper())
    if achado:
        trecho = trecho[achado.start():]
    palavras = trecho.strip(" .").split()
    saida = []
    for i, p in enumerate(palavras):
        if RE_UF.match(p.upper()) or p.upper() in SIGLAS:
            saida.append(p.upper())
        elif i > 0 and p.lower() in PARTICULAS:
            saida.append(p.lower())
        else:
            saida.append(p.capitalize())
    return " ".join(saida)


def normalizar_cnpj(cnpj) -> str:
    """CNPJ base de 8 digitos (zfill); levanta ValueError se nao for numerico."""
    c = str(cnpj).strip()
    if not c.isdigit() or len(c) > 8:
        raise ValueError(f"CNPJ invalido: {cnpj!r}")
    return c.zfill(8)


def agrupar_cooperativas(pacs: list[dict], ids_validos: set[str],
                         descartes: Counter | None = None) -> dict[str, dict]:
    """Agrupa por CNPJ (8 digitos) so as cooperativas de credito Sicredi.

    PACs em municipios fora de `ids_validos` sao descartados; se `descartes`
    (Counter) for dado, acumula o id7 de cada descarte.
    """
    coops: dict[str, dict] = {}
    for p in pacs:
        if p.get("Segmento") != SEGMENTO_COOPERATIVA:
            continue
        if "SICREDI" not in p.get("NomeIf", "").upper():
            continue
        mun = str(p["MunicipioIbge"])
        if mun not in ids_validos:
            if descartes is not None:
                descartes[mun] += 1
            continue
        nome = re.sub(r"\s+", " ", p["NomeIf"]).strip()
        c = coops.setdefault(normalizar_cnpj(p["Cnpj"]), {
            "nome": nome, "nome_curto": nome_curto(nome),
            "ufs": set(), "n_pacs": 0, "pacs_por_municipio": {}})
        c["ufs"].add(p["UF"])
        c["n_pacs"] += 1
        c["pacs_por_municipio"][mun] = c["pacs_por_municipio"].get(mun, 0) + 1
    for c in coops.values():
        c["ufs"] = sorted(c["ufs"])
    return coops


def atribuir_cores(cnpjs: list[str],
                   municipios: dict[str, set[str]] | None = None) -> dict[str, str]:
    """Cor por CNPJ. `municipios` = {cnpj: set(id7)} (de pacs_por_municipio).

    Em ordem de CNPJ, parte de int(cnpj) % len(PALETA) e avanca ate o primeiro
    indice nao usado por uma vizinha (cooperativa ja colorida que divide algum
    id7); se todos estiverem bloqueados, fica no indice base. Assim a cor de uma
    cooperativa so muda se mudar uma vizinha de CNPJ menor. Culturas recebe
    COR_CULTURAS (verde reservado) e nao entra na paleta nem bloqueia cores.
    """
    n = len(PALETA)
    municipios = municipios or {}
    norm = sorted({normalizar_cnpj(c) for c in cnpjs})
    mun = {normalizar_cnpj(k): set(v) for k, v in municipios.items()}
    cores: dict[str, str] = {}
    indice: dict[str, int] = {}
    for cnpj in norm:
        if cnpj == CNPJ_CULTURAS:
            cores[cnpj] = COR_CULTURAS
            continue
        meus = mun.get(cnpj, set())
        bloqueados = {i for outro, i in indice.items() if meus & mun.get(outro, set())}
        base = int(cnpj) % n
        idx = base
        for k in range(n):
            cand = (base + k) % n
            if cand not in bloqueados:
                idx = cand
                break
        indice[cnpj] = idx
        cores[cnpj] = PALETA[idx]
    return cores
