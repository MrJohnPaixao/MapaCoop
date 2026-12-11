"""Validacao do data/v2 gerado contra o anterior (commitado) e contra o contrato."""
import gzip
import json
import re
from pathlib import Path

from pipeline.conteudo import RE_VERSAO

ARQUIVOS = ("meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas")
LIMITE_PAYLOAD = 3 * 1024 * 1024  # bytes gzip, soma dos seis arquivos
LIMITE_VARIACAO_POP = 0.15
RE_ID7 = re.compile(r"^\d{7}$")
MAX_LISTADOS = 10


def _falha(regra: str, ids, resumo: str = "") -> dict:
    ids = sorted(ids)
    amostra = ", ".join(str(i) for i in ids[:MAX_LISTADOS])
    if len(ids) > MAX_LISTADOS:
        amostra += f" (+{len(ids) - MAX_LISTADOS})"
    return {"regra": regra, "detalhe": f"{resumo}{amostra}"}


def _ler(pasta: Path, nome: str):
    return json.loads((Path(pasta) / f"{nome}.json").read_text(encoding="utf-8"))


def _pop(m: dict):
    return (m.get("ind", {}).get("populacao") or {}).get("valor")


def validar(novo: Path, anterior: Path | None, alteracoes: dict) -> list[dict]:
    novo = Path(novo)
    falhas: list[dict] = []
    ausentes = [n for n in ARQUIVOS if not (novo / f"{n}.json").exists()]
    if ausentes:
        return [_falha("arquivo_ausente", ausentes)]
    dados = {n: _ler(novo, n) for n in ARQUIVOS}

    versoes = {n: d.get("versao_dados") for n, d in dados.items()}
    if len(set(versoes.values())) != 1:
        falhas.append({"regra": "versao_inconsistente",
                       "detalhe": ", ".join(f"{n}={v}" for n, v in versoes.items())})
    elif not RE_VERSAO.match(str(next(iter(versoes.values())))):
        falhas.append({"regra": "versao_inconsistente", "detalhe": (
            f"versao_dados {next(iter(versoes.values()))!r} fora do formato "
            "AAAA-MM-DD.<6 hex>")})

    tamanho = sum(len(gzip.compress((novo / f"{n}.json").read_bytes())) for n in ARQUIVOS)
    if tamanho > LIMITE_PAYLOAD:
        falhas.append({"regra": "payload_grande",
                       "detalhe": f"{tamanho / 1024 / 1024:.2f} MB gzip (limite 3 MB)"})

    muns = dados["municipios"]["municipios"]
    ids_geo = {str(f["id"]) for f in dados["geo-municipios"]["features"]}
    invalidos = {i for i in set(muns) | ids_geo if not RE_ID7.match(i)}
    if invalidos:
        falhas.append(_falha("codigo_invalido", invalidos, "ids fora de 7 digitos: "))
    dif = set(muns) ^ ids_geo
    if dif:
        falhas.append(_falha("municipio_faltando", dif,
                             "municipios.json e geo-municipios.json divergem: "))

    coops = dados["cooperativas"]["cooperativas"]
    if anterior is not None and all((Path(anterior) / f"{n}.json").exists()
                                    for n in ("municipios", "cooperativas")):
        ant_muns = _ler(anterior, "municipios")["municipios"]
        faltam = set(ant_muns) - set(muns)
        if faltam:
            falhas.append(_falha("municipio_faltando", faltam, "presentes antes: "))

        saltos, sumiu = [], []
        for i, m in muns.items():
            antes, agora = _pop(ant_muns.get(i, {})), _pop(m)
            if antes and not agora:
                sumiu.append(f"{i} ({antes:g} -> {agora})")
            elif antes and abs(agora - antes) / antes > LIMITE_VARIACAO_POP:
                saltos.append(f"{i} ({antes:g} -> {agora:g})")
        if sumiu:
            falhas.append(_falha("populacao_ausente", sumiu,
                                 "tinha populacao e agora e nula/zero: "))
        if saltos:
            falhas.append(_falha("variacao_populacao", saltos,
                                 f"variacao > {LIMITE_VARIACAO_POP:.0%}: "))

        fundidas = {f["de"] for f in alteracoes.get("fusoes", [])}
        sumiram = set(_ler(anterior, "cooperativas")["cooperativas"]) - set(coops) - fundidas
        if sumiram:
            falhas.append(_falha("cooperativa_sumiu", sumiram, "CNPJ: "))
    return falhas
