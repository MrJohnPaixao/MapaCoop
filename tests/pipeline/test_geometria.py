import gzip
import json
from pathlib import Path

import pytest
from shapely.geometry import shape
from shapely.ops import unary_union

from pipeline.geometria import baixar_malhas, dissolver, gerar_geometrias

RAIZ = Path(__file__).resolve().parents[2]
CACHE = RAIZ / ".cache" / "malhas"
SAIDA = RAIZ / ".cache" / "geo"


@pytest.fixture(scope="module")
def geo():
    malhas = baixar_malhas(CACHE)
    info = gerar_geometrias(malhas, SAIDA)
    return info


def _carregar(nome):
    return json.loads((SAIDA / nome).read_text(encoding="utf-8"))


def _furos(g):
    partes = g.geoms if g.geom_type == "MultiPolygon" else [g]
    return sum(len(p.interiors) for p in partes)


@pytest.mark.rede
def test_contagem(geo):
    assert sum(1 for i in geo if i.startswith("43")) == 497
    assert sum(1 for i in geo if i.startswith("31")) == 853


@pytest.mark.rede
def test_estrutura(geo):
    info = geo["3147907"]
    assert set(info) == {"nome", "uf", "centro", "bbox", "vizinhos"}
    assert info["uf"] == "MG"


@pytest.mark.rede
def test_sem_sobreposicao(geo):
    fc = _carregar("geo-municipios.json")
    geoms = {f["properties"]["id"]: shape(f["geometry"]) for f in fc["features"]}
    for a, info in geo.items():
        for b in info["vizinhos"]:
            if a < b:
                assert geoms[a].intersection(geoms[b]).area < 1e-9, (a, b)


@pytest.mark.rede
def test_sem_frestas(geo, tmp_path):
    fc = _carregar("geo-municipios.json")
    dis = tmp_path / "uf.json"
    dissolver(SAIDA / "geo-municipios.json", "uf", dis)
    contorno = {
        f["properties"]["uf"]: shape(f["geometry"])
        for f in json.loads(dis.read_text(encoding="utf-8"))["features"]
    }
    for uf in ("RS", "MG"):
        uniao = unary_union(
            [shape(f["geometry"]) for f in fc["features"] if f["properties"]["uf"] == uf]
        )
        assert _furos(uniao) == _furos(contorno[uf]) == 0


@pytest.mark.rede
def test_vizinhos_simetricos(geo):
    for a, info in geo.items():
        for b in info["vizinhos"]:
            assert a in geo[b]["vizinhos"]
    assert len(geo["3147907"]["vizinhos"]) >= 5


@pytest.mark.rede
def test_contexto(geo):
    ctx = _carregar("geo-contexto.json")
    ufs = {f["properties"]["uf"] for f in ctx["features"]}
    assert {"RS", "MG", "SP", "SC"} <= ufs


@pytest.mark.rede
def test_tamanho(geo):
    bruto = (SAIDA / "geo-municipios.json").read_bytes()
    assert len(gzip.compress(bruto)) <= 1.5 * 1024 * 1024
