import json
from pathlib import Path

import pytest

from pipeline import culturas, ibge, montar as m

RAIZ = Path(__file__).resolve().parents[2]
AREA = culturas.carregar_area_oficial(RAIZ / "data" / "manual" / "culturas_area_oficial.json")
OFICIAIS = sorted({i for ids in AREA["regioes"].values() for i in ids})
FORA_RS = "4314902"   # fora da area oficial
FORA_MG = "3100104"


def _quadrado(i, x, y):
    return {"type": "Feature",
            "properties": {"id": i, "nome": f"M{i}", "uf": "RS" if i.startswith("43") else "MG"},
            "geometry": {"type": "Polygon", "coordinates": [[
                [x, y], [x + .9, y], [x + .9, y + .9], [x, y + .9], [x, y]]]}}


def _pac(cnpj, nome, mun):
    return {"Cnpj": cnpj, "NomeIf": nome, "Segmento": "Cooperativa de Crédito",
            "TipoPosto": "PAC", "MunicipioIbge": mun,
            "UF": "RS" if mun.startswith("43") else "MG", "Posicao": "09/12/2026"}


@pytest.fixture
def caches(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    (cache / "geo").mkdir(parents=True)
    (cache / "bcb").mkdir()
    ids = OFICIAIS + [FORA_RS, FORA_MG]
    feats = [_quadrado(i, n % 10, n // 10) for n, i in enumerate(ids)]
    (cache / "geo" / "geo-municipios.json").write_text(json.dumps(
        {"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    (cache / "geo" / "geo-contexto.json").write_text(json.dumps(
        {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"uf": "RS"}, "geometry": None}]}),
        encoding="utf-8")
    info = {f["properties"]["id"]: {
        "nome": f["properties"]["nome"], "uf": f["properties"]["uf"],
        "centro": [0.5, 0.5], "bbox": [0, 0, 1, 1], "vizinhos": []} for f in feats}
    (cache / "geo" / "info.json").write_text(json.dumps(info), encoding="utf-8")
    cult = "COOPERATIVA DE CRÉDITO SICREDI CULTURAS - SICREDI CULTURAS"
    rota = "COOPERATIVA DE CRÉDITO ROTA - SICREDI ROTA DAS TERRAS"
    regs = [_pac("90729369", cult, OFICIAIS[0]), _pac("90729369", cult, FORA_RS),
            _pac("01234567", rota, FORA_RS), _pac("01234567", rota, FORA_MG)]
    (cache / "bcb" / "pacs.json").write_text(json.dumps(
        {"posicao": "09/12/2026", "registros": regs}), encoding="utf-8")

    def fake_ind(ids, cache_dir):
        por = {i: {"populacao": {"valor": 1000, "unidade": "habitantes",
                                 "periodo": "2026", "fonte_id": "ibge_estimativa"}}
               for i in ids}
        fontes = {k: {"nome": k, "tabela": "1", "url": "u", "periodo": "2026",
                      "consultado_em": "2026-12-10"}
                  for k in ("ibge_estimativa", "ibge_censo", "ibge_censo_trabalho", "ibge_pib")}
        return por, fontes
    monkeypatch.setattr(ibge, "montar_indicadores", fake_ind)
    return cache


def _ler(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def test_montagem_sem_rede(caches, tmp_path):
    saida = tmp_path / "v2"
    m.montar(saida, caches, sem_rede=True)

    muns = _ler(saida / "municipios.json")["municipios"]
    assert len(muns) == len(OFICIAIS) + 2
    assert all("populacao" in v["ind"] for v in muns.values())
    assert {i for i, v in muns.items() if v["culturas_oficial"]} == set(OFICIAIS)
    assert muns[OFICIAIS[0]]["regiao_culturas"] in ("mg-oeste", "mg-leste", "rs")
    assert muns[FORA_RS]["regiao_culturas"] is None
    assert muns[FORA_RS]["coops"] == {"90729369": 1, "01234567": 1}

    coops = _ler(saida / "cooperativas.json")["cooperativas"]
    assert len(OFICIAIS) == 80
    assert coops["90729369"]["area_oficial"] == OFICIAIS
    assert coops["01234567"]["area_oficial"] is None
    assert coops["90729369"]["cor"] == "#64C832"
    assert coops["01234567"]["cor"] != "#64C832"
    assert coops["01234567"]["municipios"] == sorted([FORA_RS, FORA_MG])

    areas = _ler(saida / "geo-areas.json")
    pares = {(f["properties"]["cnpj"], f["properties"]["tipo"]) for f in areas["features"]}
    assert ("90729369", "oficial") in pares
    assert ("90729369", "pacs") in pares
    assert ("01234567", "pacs") in pares

    geo = _ler(saida / "geo-municipios.json")
    assert all(isinstance(f["id"], int) and set(f["properties"]) == {"id", "uf"}
               for f in geo["features"])

    meta = _ler(saida / "meta.json")
    assert {"ibge_malha", "bcb_pacs", "ibge_estimativa"} <= set(meta["fontes"])
    assert meta["fontes"]["bcb_pacs"]["periodo"] == "09/12/2026"
    versoes = {_ler(saida / f"{n}.json")["versao_dados"] for n in (
        "meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas")}
    assert len(versoes) == 1


def test_sem_rede_exige_snapshot_bcb(caches, tmp_path):
    (caches / "bcb" / "pacs.json").unlink()
    with pytest.raises(RuntimeError, match="snapshot"):
        m.montar(tmp_path / "v2", caches, sem_rede=True)


def test_pac_em_municipio_rs_mg_fora_da_malha(caches, tmp_path):
    snap = caches / "bcb" / "pacs.json"
    d = json.loads(snap.read_text(encoding="utf-8"))
    cult = d["registros"][0]["NomeIf"]
    d["registros"] += [_pac("90729369", cult, "4399999"), _pac("90729369", cult, "3599999")]
    snap.write_text(json.dumps(d), encoding="utf-8")
    falhas = m.montar(tmp_path / "v2", caches, sem_rede=True)
    assert [f["regra"] for f in falhas] == ["pac_municipio_desconhecido"]
    assert "4399999" in falhas[0]["detalhe"] and "3599999" not in falhas[0]["detalhe"]


def test_montagem_limpa_sem_falhas(caches, tmp_path):
    assert m.montar(tmp_path / "v2", caches, sem_rede=True) == []


def test_versao_dados_e_data_mais_hash_do_conteudo(caches, tmp_path):
    from pipeline import conteudo
    saida = tmp_path / "v2"
    m.montar(saida, caches, sem_rede=True)
    nomes = ("meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas")
    arqs = {n: _ler(saida / f"{n}.json") for n in nomes}
    v = arqs["meta"]["versao_dados"]
    assert conteudo.RE_VERSAO.match(v), v
    assert v.split(".")[1] == conteudo.hash_conteudo(arqs)[:6]
    # mesma entrada -> mesma versao (deterministico)
    saida2 = tmp_path / "v2b"
    m.montar(saida2, caches, sem_rede=True)
    assert _ler(saida2 / "meta.json")["versao_dados"] == v
