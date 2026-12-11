import json
import random

from pipeline.validar import validar

SEM_ALT = {"fusoes": [], "renomeacoes": []}


def regras(falhas):
    return {f["regra"] for f in falhas}


def test_dataset_limpo_sem_falhas(dados, tmp_path):
    novo = dados(tmp_path / "novo")
    ant = dados(tmp_path / "ant")
    assert validar(novo, ant, SEM_ALT) == []
    assert validar(novo, None, SEM_ALT) == []


def test_variacao_populacao_20pct(dados, tmp_path):
    ant = dados(tmp_path / "ant", pop={"4314902": 10000, "3147907": 5000})
    novo = dados(tmp_path / "novo", pop={"4314902": 12000, "3147907": 5000})
    falhas = validar(novo, ant, SEM_ALT)
    assert regras(falhas) == {"variacao_populacao"}
    assert "4314902" in falhas[0]["detalhe"]


def test_variacao_populacao_10pct_ok(dados, tmp_path):
    ant = dados(tmp_path / "ant", pop={"4314902": 10000, "3147907": 5000})
    novo = dados(tmp_path / "novo", pop={"4314902": 11000, "3147907": 5000})
    assert validar(novo, ant, SEM_ALT) == []


def test_municipio_faltando(dados, tmp_path):
    ant = dados(tmp_path / "ant")
    novo = dados(tmp_path / "novo", pop={"4314902": 10000})
    assert "municipio_faltando" in regras(validar(novo, ant, SEM_ALT))


def test_municipio_faltando_no_geo(dados, tmp_path):
    novo = dados(tmp_path / "novo")
    p = novo / "geo-municipios.json"
    g = json.loads(p.read_text(encoding="utf-8"))
    g["features"].pop()
    p.write_text(json.dumps(g), encoding="utf-8")
    assert "municipio_faltando" in regras(validar(novo, None, SEM_ALT))


def test_codigo_invalido(dados, tmp_path):
    novo = dados(tmp_path / "novo", pop={"4314902": 10000, "431490": 1000})
    assert "codigo_invalido" in regras(validar(novo, None, SEM_ALT))


def test_cooperativa_sumiu(dados, tmp_path):
    ant = dados(tmp_path / "ant", coops={
        "90729369": {"nome": "Culturas", "municipios": ["4314902"]},
        "01234567": {"nome": "Rota", "municipios": ["3147907"]}})
    novo = dados(tmp_path / "novo")
    falhas = validar(novo, ant, SEM_ALT)
    assert regras(falhas) == {"cooperativa_sumiu"}
    assert "01234567" in falhas[0]["detalhe"]


def test_cooperativa_sumiu_justificada_por_fusao(dados, tmp_path):
    ant = dados(tmp_path / "ant", coops={
        "90729369": {"nome": "Culturas", "municipios": ["4314902"]},
        "01234567": {"nome": "Rota", "municipios": ["3147907"]}})
    novo = dados(tmp_path / "novo")
    alt = {"fusoes": [{"de": "01234567", "para": "90729369"}], "renomeacoes": []}
    assert validar(novo, ant, alt) == []


def test_payload_grande(dados, tmp_path):
    novo = dados(tmp_path / "novo")
    rnd = random.Random(1)
    lixo = [{"type": "Feature", "properties": {"uf": "RS"},
             "geometry": {"type": "Point", "coordinates": [rnd.random(), rnd.random()]}}
            for _ in range(250_000)]
    (novo / "geo-contexto.json").write_text(
        json.dumps({"versao_dados": "2026-12-10.abc123", "type": "FeatureCollection",
                    "features": lixo}), encoding="utf-8")
    assert "payload_grande" in regras(validar(novo, None, SEM_ALT))


def test_versao_inconsistente(dados, tmp_path):
    novo = dados(tmp_path / "novo")
    p = novo / "geo-areas.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["versao_dados"] = "2026-01-01.abc123"
    p.write_text(json.dumps(d), encoding="utf-8")
    assert "versao_inconsistente" in regras(validar(novo, None, SEM_ALT))


def test_versao_sem_hash_e_inconsistente(dados, tmp_path):
    novo = dados(tmp_path / "novo", versao="2026-12-10")
    falhas = validar(novo, None, SEM_ALT)
    assert regras(falhas) == {"versao_inconsistente"}
    assert "AAAA-MM-DD" in falhas[0]["detalhe"]


def test_arquivo_ausente(dados, tmp_path):
    novo = dados(tmp_path / "novo")
    (novo / "geo-areas.json").unlink()
    assert regras(validar(novo, None, SEM_ALT)) == {"arquivo_ausente"}


def _pops(dados, tmp_path, antes, agora):
    ant = dados(tmp_path / "ant", pop={"4314902": antes, "3147907": 5000})
    novo = dados(tmp_path / "novo", pop={"4314902": agora, "3147907": 5000})
    return regras(validar(novo, ant, SEM_ALT))


def test_limite_exato_15pct_passa(dados, tmp_path):
    assert _pops(dados, tmp_path, 10000, 11500) == set()


def test_acima_de_15pct_falha(dados, tmp_path):
    assert _pops(dados, tmp_path, 10000, 11510) == {"variacao_populacao"}


def test_queda_de_20pct_falha(dados, tmp_path):
    assert _pops(dados, tmp_path, 10000, 8000) == {"variacao_populacao"}


def test_populacao_nula_ou_zero_falha(dados, tmp_path):
    assert _pops(dados, tmp_path, 10000, None) == {"populacao_ausente"}
    assert _pops(dados, tmp_path, 10000, 0) == {"populacao_ausente"}
