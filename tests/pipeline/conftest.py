import json
from pathlib import Path

import pytest

ARQUIVOS = ("meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas")


def _ind(valor, periodo="2026"):
    return {"valor": valor, "unidade": "habitantes", "periodo": periodo,
            "fonte_id": "ibge_estimativa"}


def escrever_dados(pasta: Path, *, versao="2026-12-10.abc123", pop=None, periodo="2026",
                   coops=None, extras_mun=None) -> Path:
    """Dataset minimo. pop={id7: valor}; coops={cnpj: {nome, municipios:[id7]}}."""
    pop = pop or {"4314902": 10000, "3147907": 5000}
    coops = coops if coops is not None else {
        "90729369": {"nome": "Sicredi Culturas", "municipios": ["4314902"]}}
    muns = {i: {"nome": f"M{i}", "uf": "RS" if i.startswith("43") else "MG",
                "centro": [0, 0], "bbox": [0, 0, 1, 1], "vizinhos": [],
                "coops": {c: 1 for c, d in coops.items() if i in d["municipios"]},
                "culturas_oficial": False, "regiao_culturas": None,
                "ind": {"populacao": _ind(v, periodo)}} for i, v in pop.items()}
    for i in extras_mun or []:
        muns[i] = {**next(iter(muns.values())), "nome": f"M{i}", "vizinhos": []}
    escrever = {
        "meta": {"gerado_em": "x", "fontes": {"ibge_estimativa": {
            "nome": "IBGE", "tabela": "6579", "url": "u", "periodo": periodo,
            "consultado_em": "2026-12-10"}}},
        "municipios": {"municipios": muns},
        "cooperativas": {"cooperativas": {c: {
            "nome": d["nome"], "nome_curto": d["nome"], "cor": "#000000", "ufs": ["RS"],
            "n_pacs": len(d["municipios"]), "municipios": d["municipios"],
            "area_oficial": None} for c, d in coops.items()}},
        "geo-municipios": {"type": "FeatureCollection", "features": [
            {"type": "Feature", "id": int(i), "properties": {"id": i, "uf": m["uf"]},
             "geometry": None} for i, m in muns.items()]},
        "geo-contexto": {"type": "FeatureCollection", "features": []},
        "geo-areas": {"type": "FeatureCollection", "features": []},
    }
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, corpo in escrever.items():
        (pasta / f"{nome}.json").write_text(
            json.dumps({"versao_dados": versao, **corpo}), encoding="utf-8")
    return pasta


@pytest.fixture
def dados():
    return escrever_dados
