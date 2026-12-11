import json
from pathlib import Path

import pytest

from pipeline.culturas import carregar_area_oficial, converter_lista

RAIZ = Path(__file__).resolve().parents[2]
ARQ = RAIZ / "data" / "manual" / "culturas_area_oficial.json"

MUNS = {
    "4310900": {"nome": "Jacutinga", "uf": "RS"},
    "3134905": {"nome": "Jacutinga", "uf": "MG"},
    "3147907": {"nome": "Passos", "uf": "MG"},
    "3152709": {"nome": "Santa Rita de Minas", "uf": "MG"},
}


def test_regiao_restringe_uf():
    assert converter_lista({"rs": ["Jacutinga"]}, MUNS) == {"rs": ["4310900"]}
    assert converter_lista({"mg-oeste": ["Jacutinga"]}, MUNS) == {"mg-oeste": ["3134905"]}


def test_normaliza_acento_e_caixa():
    r = converter_lista({"mg-oeste": ["PASSOS", "santa rita de minas"]}, MUNS)
    assert r == {"mg-oeste": ["3147907", "3152709"]}


def test_nome_inexistente_levanta():
    with pytest.raises(ValueError, match="Xablau"):
        converter_lista({"rs": ["Xablau"]}, MUNS)


def test_nome_ambiguo_levanta():
    muns = dict(MUNS)
    muns["9999999"] = {"nome": "Jacutinga", "uf": "RS"}
    with pytest.raises(ValueError, match="Jacutinga"):
        converter_lista({"rs": ["Jacutinga"]}, muns)


@pytest.mark.rede
def test_arquivo_gerado_tem_80_ids():
    from pipeline.geometria import CORPOS_DAGUA, _ler, baixar_malhas
    malhas = baixar_malhas(RAIZ / ".cache" / "malhas")
    muns = {p["CD_MUN"]: {"nome": p["NM_MUN"], "uf": uf}
            for uf in ("RS", "MG") for p, _ in _ler(malhas[uf])
            if p["CD_MUN"] not in CORPOS_DAGUA}
    area = carregar_area_oficial(ARQ)
    assert area["cnpj"] == "90729369"
    regs = area["regioes"]
    assert {k: len(v) for k, v in regs.items()} == {"mg-oeste": 28, "mg-leste": 39, "rs": 13}
    todos = [i for v in regs.values() for i in v]
    assert len(set(todos)) == 80
    assert set(todos) <= set(muns)
