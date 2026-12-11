from datetime import date

from pipeline import conteudo


def _arqs():
    return {"meta": {"versao_dados": "x", "gerado_em": "a",
                     "fontes": {"f": {"consultado_em": "2026-01-01", "periodo": "2026"}}},
            "municipios": {"versao_dados": "x", "municipios": {"1": {"v": 1}}}}


def test_versao_tem_data_e_6_hex():
    v = conteudo.versao_dados(date(2026, 12, 10), _arqs())
    assert conteudo.RE_VERSAO.match(v)
    assert v.startswith("2026-12-10.")


def test_hash_ignora_carimbos_e_ordem_das_chaves():
    a, b = _arqs(), _arqs()
    b["meta"]["gerado_em"] = "b"
    b["meta"]["versao_dados"] = "y"
    b["meta"]["fontes"]["f"]["consultado_em"] = "2027-01-01"
    b = {"municipios": b["municipios"], "meta": b["meta"]}
    assert conteudo.hash_conteudo(a) == conteudo.hash_conteudo(b)


def test_conteudo_diferente_no_mesmo_dia_muda_a_versao():
    a, b = _arqs(), _arqs()
    b["municipios"]["municipios"]["1"]["v"] = 2
    dia = date(2026, 12, 10)
    assert conteudo.versao_dados(dia, a) != conteudo.versao_dados(dia, b)
