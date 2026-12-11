import json
from pathlib import Path

import pytest

from pipeline import ibge

FIXTURE = Path(__file__).parent / "fixtures" / "sidra_respostas.json"
IDS = ["3147907", "4314902", "4300034"]  # Passos, Porto Alegre, Aceguá-like pequeno do RS


@pytest.fixture
def sidra(monkeypatch):
    respostas = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def falso(url):
        if "/agregados/" in url:
            return respostas[url.split("/agregados/")[1]]
        return respostas[url]

    monkeypatch.setattr(ibge, "_get_json", falso)
    monkeypatch.setattr(ibge.time, "sleep", lambda s: None)


def test_valor_sidra():
    for ausente in ("-", "...", "..", "X", ""):
        assert ibge.valor_sidra(ausente) is None
    assert ibge.valor_sidra("1234") == 1234.0
    assert ibge.valor_sidra("12.5") == 12.5


def test_periodo_mais_recente_escolhe_o_maior(monkeypatch):
    monkeypatch.setattr(ibge, "_get_json", lambda url: ["2021", "2024", "2026", "2025"])
    assert ibge.periodo_mais_recente(6579) == "2026"


def test_periodo_mais_recente_aceita_objetos(monkeypatch):
    monkeypatch.setattr(ibge, "_get_json", lambda url: [{"id": "2022"}, {"id": "2010"}])
    assert ibge.periodo_mais_recente(4714) == "2022"


def test_buscar_sidra_usa_cache(tmp_path, monkeypatch):
    chamadas = []

    def falso(url):
        chamadas.append(url)
        return [{"V": "Valor"}, {"D1C": "1", "V": "5"}]

    monkeypatch.setattr(ibge, "_get_json", falso)
    monkeypatch.setattr(ibge.time, "sleep", lambda s: None)
    r1 = ibge.buscar_sidra("/t/1/n6/{ids}/v/1", ["1", "2", "3"], tmp_path, lote=2)
    assert len(chamadas) == 2 and len(r1) == 2
    assert ibge.buscar_sidra("/t/1/n6/{ids}/v/1", ["1", "2", "3"], tmp_path, lote=2) == r1
    assert len(chamadas) == 2


def test_populacao_de_passos(sidra, tmp_path):
    dados, _ = ibge.montar_indicadores(IDS, tmp_path)
    pop = dados["3147907"]["populacao"]
    assert pop["periodo"] == "2026"
    assert pop["fonte_id"] == "ibge_estimativa"
    assert pop["valor"] > 100000
    assert dados["3147907"]["populacao_censo"]["periodo"] == "2022"


def test_chaves_do_contrato(sidra, tmp_path):
    dados, _ = ibge.montar_indicadores(IDS, tmp_path)
    assert set(dados["3147907"]) == {
        "populacao", "populacao_censo", "area_km2", "densidade", "pop_urbana_pct",
        "pop_0_14", "pop_15_64", "pop_65_mais", "homens", "mulheres",
        "nivel_ocupacao_pct", "pib_mil", "pib_per_capita"}
    for ind in dados["3147907"].values():
        assert {"valor", "unidade", "periodo", "fonte_id"} <= set(ind)
        assert isinstance(ind["periodo"], str)


def test_nao_divulgado_vira_valor_none(sidra, tmp_path):
    dados, _ = ibge.montar_indicadores(IDS, tmp_path)
    ocup = dados["4314902"]["nivel_ocupacao_pct"]
    assert ocup["valor"] is None
    assert ocup["fonte_id"] == "ibge_censo_trabalho" and ocup["periodo"] == "2022"


def test_traco_em_contagem_e_zero(sidra, tmp_path):
    dados, _ = ibge.montar_indicadores(IDS, tmp_path)
    assert dados["4300034"]["pop_65_mais"]["valor"] > 0  # soma com celula "-" (zero)


def test_faixas_e_sexo_somam_o_censo(sidra, tmp_path):
    d = ibge.montar_indicadores(IDS, tmp_path)[0]["3147907"]
    faixas = sum(d[k]["valor"] for k in ("pop_0_14", "pop_15_64", "pop_65_mais"))
    assert faixas == pytest.approx(d["populacao_censo"]["valor"], rel=0.001)  # buckets do script antigo
    assert d["homens"]["valor"] + d["mulheres"]["valor"] == d["populacao_censo"]["valor"]


def test_pop_urbana_pct_tem_calculo(sidra, tmp_path):
    ind = ibge.montar_indicadores(IDS, tmp_path)[0]["3147907"]["pop_urbana_pct"]
    assert 0 < ind["valor"] <= 100 and ind["calculo"]


def test_pib_per_capita_cai_no_censo_quando_nao_ha_estimativa(sidra, tmp_path):
    d = ibge.montar_indicadores(IDS, tmp_path)[0]["3147907"]
    pc = d["pib_per_capita"]
    assert pc["fonte_id"] == "ibge_pib" and pc["periodo"] == "2023"
    assert "PIB 2023" in pc["calculo"] and "2022" in pc["calculo"]
    esperado = d["pib_mil"]["valor"] * 1000 / d["populacao_censo"]["valor"]
    assert pc["valor"] == pytest.approx(esperado)


def test_fontes_meta(sidra, tmp_path):
    _, fontes = ibge.montar_indicadores(IDS, tmp_path)
    assert set(fontes) == {"ibge_estimativa", "ibge_censo", "ibge_censo_trabalho", "ibge_pib"}
    f = fontes["ibge_estimativa"]
    assert f["url"] == "https://sidra.ibge.gov.br/tabela/6579" and f["periodo"] == "2026"
    assert set(f) == {"nome", "tabela", "url", "periodo", "consultado_em"}
    assert fontes["ibge_pib"]["periodo"] == "2023"


@pytest.mark.rede
def test_rede_passos(tmp_path):
    dados, fontes = ibge.montar_indicadores(["3147907"], tmp_path)
    d = dados["3147907"]
    assert d["populacao"]["periodo"] >= "2025" and d["populacao"]["valor"] > 100000
    assert d["pib_per_capita"]["valor"] > 10000
    assert fontes["ibge_pib"]["consultado_em"]


def test_calculos_com_entrada_ausente():
    assert ibge.per_capita(None, 100) is None
    assert ibge.per_capita(5, None) is None
    assert ibge.per_capita(5, 0) is None
    assert ibge.per_capita(5, 1000) == 5.0
    assert ibge.pct_urbana(None, 3) is None
    assert ibge.pct_urbana(3, None) is None
    assert ibge.pct_urbana(0, 0) is None
    assert ibge.pct_urbana(0, 5) == 0.0


def test_faixas_etarias_declaram_calculo(sidra, tmp_path):
    d = ibge.montar_indicadores(IDS, tmp_path)[0]["3147907"]
    for k in ("pop_0_14", "pop_15_64", "pop_65_mais"):
        assert "Soma das faixas" in d[k]["calculo"] and "9514" in d[k]["calculo"]


def test_cache_corrompido_e_refeito(tmp_path, monkeypatch):
    monkeypatch.setattr(ibge, "_get_json", lambda url: [{}, {"D1C": "1", "V": "5"}])
    monkeypatch.setattr(ibge.time, "sleep", lambda s: None)
    ibge.buscar_sidra("/t/1/n6/{ids}", ["1"], tmp_path)
    arq = next(tmp_path.glob("*.json"))
    arq.write_text("{quebrado", encoding="utf-8")
    assert len(ibge.buscar_sidra("/t/1/n6/{ids}", ["1"], tmp_path)) == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_http_4xx_nao_tenta_de_novo(monkeypatch):
    import urllib.error
    n = []

    def abrir(req, timeout=0):
        n.append(1)
        raise urllib.error.HTTPError("u", 404, "nf", {}, None)

    monkeypatch.setattr(ibge.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(ibge.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError):
        ibge._get_json("http://x")
    assert len(n) == 1


def test_periodos_usa_cache_quando_rede_falha(monkeypatch, tmp_path):
    monkeypatch.setattr(ibge, "_get_json", lambda url: [{"id": "2025"}, {"id": "2026"}])
    assert ibge.periodo_mais_recente(6579, tmp_path) == "2026"

    def sem_rede(url):
        raise RuntimeError("offline")
    monkeypatch.setattr(ibge, "_get_json", sem_rede)
    assert ibge.periodo_mais_recente(6579, tmp_path) == "2026"
    with pytest.raises(RuntimeError):
        ibge.periodo_mais_recente(4714, tmp_path)


def test_indicador_traz_a_tabela_sidra_de_origem(sidra, tmp_path):
    d = ibge.montar_indicadores(IDS, tmp_path)[0]["3147907"]
    esperado = {
        "populacao": "6579", "populacao_censo": "4714", "area_km2": "4714", "densidade": "4714",
        "pop_urbana_pct": "9923", "pop_0_14": "9514", "pop_15_64": "9514", "pop_65_mais": "9514",
        "homens": "9514", "mulheres": "9514", "nivel_ocupacao_pct": "10268",
        "pib_mil": "5938"}
    for chave, tabela in esperado.items():
        assert d[chave]["tabela"] == tabela, chave
    # per capita combina duas tabelas: sem `tabela`, a folha usa a fonte (5938)
    assert "tabela" not in d["pib_per_capita"]
