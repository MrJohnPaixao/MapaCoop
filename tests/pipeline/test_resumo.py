from pipeline.resumo import resumir


def test_periodo_populacao_publicado(dados, tmp_path):
    ant = dados(tmp_path / "ant", periodo="2026")
    novo = dados(tmp_path / "novo", periodo="2027")
    texto = resumir(novo, ant, [])
    assert "População estimada 2027 publicada (IBGE)" in texto
    assert not texto.startswith("> ⚠️")


def test_nova_cooperativa_no_municipio(dados, tmp_path):
    base = {"90729369": {"nome": "Sicredi Culturas", "municipios": ["4314902"]}}
    ant = dados(tmp_path / "ant", coops=base)
    novo = dados(tmp_path / "novo", coops={
        "90729369": {"nome": "Sicredi Culturas", "municipios": ["4314902", "3147907"]}})
    texto = resumir(novo, ant, [])
    assert "Sicredi Culturas: +1 município (M3147907/MG)" in texto


def test_cooperativa_perde_municipio_e_nova(dados, tmp_path):
    ant = dados(tmp_path / "ant", coops={
        "90729369": {"nome": "Sicredi Culturas", "municipios": ["4314902", "3147907"]}})
    novo = dados(tmp_path / "novo", coops={
        "90729369": {"nome": "Sicredi Culturas", "municipios": ["4314902"]},
        "01234567": {"nome": "Sicredi Rota", "municipios": ["3147907"]}})
    texto = resumir(novo, ant, [])
    assert "Sicredi Culturas: -1 município (M3147907/MG)" in texto
    assert "Nova cooperativa: Sicredi Rota" in texto


def test_falhas_na_primeira_linha(dados, tmp_path):
    novo = dados(tmp_path / "novo")
    falhas = [{"regra": "payload_grande", "detalhe": "x"},
              {"regra": "codigo_invalido", "detalhe": "y"}]
    linhas = resumir(novo, None, falhas).splitlines()
    assert linhas[0] == "> ⚠️ Validação encontrou 2 problema(s)"
    assert any("payload_grande" in ln for ln in linhas)


def test_primeira_geracao(dados, tmp_path):
    texto = resumir(dados(tmp_path / "novo"), None, [])
    assert "Primeira geração" in texto
