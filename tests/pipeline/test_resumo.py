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


def _editar(pasta, nome, fn):
    import json
    p = pasta / f"{nome}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    fn(d)
    p.write_text(json.dumps(d), encoding="utf-8")


def test_agencias_a_mais_num_municipio_ja_atendido(dados, tmp_path):
    ant = dados(tmp_path / "ant")
    novo = dados(tmp_path / "novo")
    _editar(novo, "municipios", lambda d: d["municipios"]["4314902"]["coops"].update({"90729369": 3}))
    texto = resumir(novo, ant, [])
    assert "Sicredi Culturas: +2 agências em M4314902/RS" in texto
    assert "Nenhuma mudança" not in texto


def test_agencias_em_municipio_novo_e_perdido(dados, tmp_path):
    ant = dados(tmp_path / "ant", coops={
        "90729369": {"nome": "Sicredi Culturas", "municipios": ["4314902"]}})
    novo = dados(tmp_path / "novo", coops={
        "90729369": {"nome": "Sicredi Culturas", "municipios": ["3147907"]}})
    texto = resumir(novo, ant, [])
    assert "Sicredi Culturas: +1 agência em M3147907/MG" in texto
    assert "Sicredi Culturas: -1 agência em M4314902/RS" in texto


def test_indicadores_alterados(dados, tmp_path):
    ant = dados(tmp_path / "ant", pop={"4314902": 51234, "3147907": 5000})
    novo = dados(tmp_path / "novo", pop={"4314902": 51900, "3147907": 5000})
    texto = resumir(novo, ant, [])
    assert "Indicadores alterados em 1 município (ex.: M4314902/RS população 51.234 → 51.900)" in texto


def test_indicadores_alterados_limita_exemplos(dados, tmp_path):
    ids = [f"43{n:05d}" for n in range(15)]
    ant = dados(tmp_path / "ant", pop={i: 1000 for i in ids})
    novo = dados(tmp_path / "novo", pop={i: 1100 for i in ids})
    linha = next(ln for ln in resumir(novo, ant, []).splitlines() if "Indicadores alterados" in ln)
    assert linha.startswith("- Indicadores alterados em 15 municípios (ex.: ")
    assert linha.count("→") == 10
    assert "e mais 5" in linha


def test_geometria_alterada(dados, tmp_path):
    ant = dados(tmp_path / "ant")
    novo = dados(tmp_path / "novo")
    _editar(novo, "geo-contexto", lambda d: d["features"].append(
        {"type": "Feature", "properties": {"uf": "SP"}, "geometry": None}))
    texto = resumir(novo, ant, [])
    assert "Geometrias alteradas: geo-contexto" in texto
    assert "Nenhuma mudança" not in texto


def test_municipio_removido(dados, tmp_path):
    ant = dados(tmp_path / "ant")
    novo = dados(tmp_path / "novo", pop={"4314902": 10000})
    assert "Municípios removidos: M3147907/MG" in resumir(novo, ant, [])


def test_mudanca_nao_coberta_nunca_diz_nenhuma_mudanca(dados, tmp_path):
    ant = dados(tmp_path / "ant")
    novo = dados(tmp_path / "novo")
    _editar(novo, "municipios", lambda d: d["municipios"]["4314902"].update({"vizinhos": ["3147907"]}))
    texto = resumir(novo, ant, [])
    assert "Nenhuma mudança" not in texto
    assert "Outras mudanças nos dados: municipios.json" in texto


def test_so_carimbos_diz_nenhuma_mudanca(dados, tmp_path):
    ant = dados(tmp_path / "ant", versao="2026-11-10.aaaaaa")
    novo = dados(tmp_path / "novo", versao="2026-12-10.bbbbbb")
    _editar(novo, "meta", lambda d: d.update({"gerado_em": "outro"}))
    assert "Nenhuma mudança em relação aos dados anteriores." in resumir(novo, ant, [])


def test_indicador_so_com_campo_novo_diz_qual_campo(dados, tmp_path):
    ant = dados(tmp_path / "ant")
    novo = dados(tmp_path / "novo")
    _editar(novo, "municipios", lambda d: d["municipios"]["4314902"]["ind"]["populacao"].update(
        {"tabela": "6579"}))
    assert "M4314902/RS população tabela — → 6579" in resumir(novo, ant, [])
