import colorsys
import json
import urllib.error
import urllib.parse
from collections import Counter
from pathlib import Path

import pytest

from pipeline import bcb

FIXTURE = Path(__file__).parent / "fixtures" / "bcb_pacs.json"
IDS = {"4314902", "4301602", "3165008"}


@pytest.fixture
def pacs():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_agrupa_so_cooperativas_de_credito(pacs):
    coops = bcb.agrupar_cooperativas(pacs, IDS)
    assert set(coops) == {"90729369", "01234567", "87654321", "89049738"}
    assert coops["90729369"]["n_pacs"] == 2
    assert coops["90729369"]["pacs_por_municipio"] == {"4314902": 2}


def test_agrupa_descarta_municipio_invalido_e_conta(pacs):
    descartes = Counter()
    coops = bcb.agrupar_cooperativas(pacs, IDS, descartes=descartes)
    rota = coops["01234567"]
    assert rota["n_pacs"] == 2
    assert rota["pacs_por_municipio"] == {"4314902": 1, "3165008": 1}
    assert rota["ufs"] == ["MG", "RS"]
    assert descartes == {"4300001": 1}


def test_nome_e_nome_curto(pacs):
    coops = bcb.agrupar_cooperativas(pacs, IDS)
    assert coops["01234567"]["nome"].endswith("SICREDI ROTA DAS TERRAS")  # espacos colapsados
    assert coops["01234567"]["nome_curto"] == "Sicredi Rota das Terras"
    assert coops["87654321"]["nome_curto"] == "Sicredi Serrana"


@pytest.mark.parametrize("bruto,esperado", [
    ("COOPERATIVA DE CRÉDITO X - SICREDI   ROTA DAS TERRAS", "Sicredi Rota das Terras"),
    ("COOPERATIVA DE CRÉDITO X - SICREDI SUL MINAS RS/MG.", "Sicredi Sul Minas RS/MG"),
    ("COOPERATIVA DE CRÉDITO X - SICREDI CENTRO SUL RS/SC/MG", "Sicredi Centro Sul RS/SC/MG"),
    ("COOPERATIVA DE CRÉDITO X - SICREDI VALE DO RIO PARDO RS/ES", "Sicredi Vale do Rio Pardo RS/ES"),
    ("COOPERATIVA DE CRÉDITO X - SICREDI PIONEIRA RS", "Sicredi Pioneira RS"),
    ("COOPERATIVA DE CRÉDITO SICREDI SERRANA", "Sicredi Serrana"),
    ("COOPERATIVA DE CRÉDITO X - SICREDI DE E DOS", "Sicredi de e dos"),
])
def test_nome_curto(bruto, esperado):
    assert bcb.nome_curto(bruto) == esperado


def _pagina(registros):
    return {"value": registros}


def _fake(dados, urls=None):
    def falso(url):
        url = urllib.parse.unquote(url)
        if urls is not None:
            urls.append(url)
        uf = "RS" if "UF eq 'RS'" in url else "MG"
        skip = int(url.split("$skip=")[1].split("&")[0])
        return _pagina(dados.get((uf, skip), []))
    return falso


def test_paginacao_continua_ate_pagina_vazia(monkeypatch):
    monkeypatch.setattr(bcb, "PAGINA", 2)
    base = {"Cnpj": "1", "Posicao": "09/12/2026", "UF": "RS"}
    dados = {
        ("RS", 0): [dict(base, i=1)],          # pagina curta, mas nao e a ultima
        ("RS", 1): [dict(base, i=2), dict(base, i=3)],
        ("MG", 0): [dict(base, i=4, UF="MG")],
    }
    urls = []
    monkeypatch.setattr(bcb, "_get_json", _fake(dados, urls))
    regs, pos = bcb.buscar_pacs()
    assert [r["i"] for r in regs] == [1, 2, 3, 4]
    assert pos == "09/12/2026"
    assert all("$top=2" in u and "SICREDI" in u and "$orderby=Cnpj,MunicipioIbge,NomePosto" in u
               for u in urls)


def test_uf_vazia_levanta(monkeypatch):
    dados = {("RS", 0): [{"Posicao": "09/12/2026", "UF": "RS"}]}
    monkeypatch.setattr(bcb, "_get_json", _fake(dados))
    with pytest.raises(RuntimeError, match="MG"):
        bcb.buscar_pacs()


def test_sem_posicao_levanta(monkeypatch):
    dados = {("RS", 0): [{"UF": "RS"}], ("MG", 0): [{"UF": "MG"}]}
    monkeypatch.setattr(bcb, "_get_json", _fake(dados))
    with pytest.raises(RuntimeError, match="Posicao"):
        bcb.buscar_pacs()


def test_pagina_falha_levanta_excecao(monkeypatch):
    def falso(url):
        if "$skip=0" in url:
            return _pagina([{"Posicao": "09/12/2026"}])
        raise RuntimeError("falhou")

    monkeypatch.setattr(bcb, "_get_json", falso)
    with pytest.raises(RuntimeError):
        bcb.buscar_pacs(("RS",))


def test_posicao_mais_recente(monkeypatch):
    dados = {("RS", 0): [{"Posicao": "08/12/2026"}], ("MG", 0): [{"Posicao": "09/12/2026"}]}
    monkeypatch.setattr(bcb, "_get_json", _fake(dados))
    regs, pos = bcb.buscar_pacs()
    assert pos == "09/12/2026"
    assert len(regs) == 2


def test_get_json_esgota_tentativas(monkeypatch):
    n = []

    def falha(req, timeout):
        n.append(1)
        raise urllib.error.URLError("fora")

    monkeypatch.setattr(bcb.urllib.request, "urlopen", falha)
    monkeypatch.setattr(bcb.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError):
        bcb._get_json("https://exemplo.invalid/x")
    assert len(n) == 3


def _cnpj_mesma_base(base_cnpj, k):
    return f"{int(base_cnpj) + 16 * k:08d}"


def test_cores_deterministicas_sem_verde_e_culturas():
    cnpjs = ["89049738", "01234567", "87654321", "90729369", "00000001"]
    a = bcb.atribuir_cores(cnpjs)
    assert a == bcb.atribuir_cores(list(reversed(cnpjs)))
    assert a[bcb.CNPJ_CULTURAS] == bcb.COR_CULTURAS
    for cnpj, cor in a.items():
        if cnpj == bcb.CNPJ_CULTURAS:
            continue
        r, g, bl = (int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5))
        h = colorsys.rgb_to_hsv(r, g, bl)[0] * 360
        assert not 75 <= h <= 170, cor


def test_cores_vizinhas_diferem_e_isolada_mantem_base():
    a, b = "00000016", "00000032"  # mesmo cnpj % 16
    c = "00000048"                 # idem, mas sem vizinhas
    assert int(a) % 16 == int(b) % 16 == int(c) % 16
    mun = {a: {"1"}, b: {"1", "2"}, c: {"9"}}
    cores = bcb.atribuir_cores([c, b, a], mun)
    assert cores[a] != cores[b]
    assert cores[a] == bcb.PALETA[int(a) % 16]  # menor cnpj mantem a base
    assert cores[c] == bcb.PALETA[int(c) % 16]  # nada compartilhado: base


def test_cores_estaveis_ao_remover_cooperativa_nao_vizinha():
    a, b, x = "00000016", "00000032", "00000005"
    mun = {a: {"1"}, b: {"1"}, x: {"7"}}
    com = bcb.atribuir_cores([a, b, x], mun)
    sem = bcb.atribuir_cores([a, b], mun)
    assert com[a] == sem[a] and com[b] == sem[b]


def test_cores_muitas_cooperativas_nao_falham():
    cnpjs = [f"{i:08d}" for i in range(1, 60)]
    mun = {c: {"1"} for c in cnpjs}  # todas vizinhas: esgota a paleta e faz fallback
    assert set(bcb.atribuir_cores(cnpjs, mun)) == set(cnpjs)


def test_cnpj_normalizado_e_validado():
    assert bcb.normalizar_cnpj("1234567") == "01234567"
    with pytest.raises(ValueError):
        bcb.normalizar_cnpj("12.345.678")
    with pytest.raises(ValueError):
        bcb.atribuir_cores(["abc"])


@pytest.mark.rede
def test_busca_real():
    regs, pos = bcb.buscar_pacs()
    coops = bcb.agrupar_cooperativas(regs, {r["MunicipioIbge"] for r in regs})
    rs = [c for c in coops.values() if "RS" in c["ufs"]]
    assert len(rs) >= 30
    assert "90729369" in coops
    assert pos
