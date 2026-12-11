import json
import subprocess

from scripts import dados_mudaram as dm


def _base():
    return {
        "meta.json": {"versao_dados": "2026-12-10", "gerado_em": "x",
                      "fontes": {"a": {"consultado_em": "2026-12-10", "periodo": "2026"}}},
        "municipios.json": {"versao_dados": "2026-12-10", "itens": [{"id": 1, "v": 5}]},
    }


def test_so_carimbos_mudaram_nao_conta():
    novo = _base()
    novo["meta.json"]["versao_dados"] = "2027-01-10"
    novo["meta.json"]["gerado_em"] = "y"
    novo["meta.json"]["fontes"]["a"]["consultado_em"] = "2027-01-10"
    novo["municipios.json"]["versao_dados"] = "2027-01-10"
    assert dm.comparar(_base(), novo) is False


def test_valor_de_indicador_mudou():
    novo = _base()
    novo["municipios.json"]["itens"][0]["v"] = 6
    assert dm.comparar(_base(), novo) is True


def test_arquivo_adicionado_ou_removido():
    novo = _base()
    novo["extra.json"] = {}
    assert dm.comparar(_base(), novo) is True
    assert dm.comparar(novo, _base()) is True


def test_integracao_git(tmp_path):
    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       check=True, capture_output=True)
    git("init", "-q")
    d = tmp_path / "data" / "v2"
    d.mkdir(parents=True)
    for nome, conteudo in _base().items():
        (d / nome).write_text(json.dumps(conteudo), encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "base")
    assert dm.mudaram(tmp_path) is False
    c = _base()
    c["municipios.json"]["versao_dados"] = "2030-01-01"
    (d / "municipios.json").write_text(json.dumps(c["municipios.json"]), encoding="utf-8")
    assert dm.mudaram(tmp_path) is False
    (d / "novo.json").write_text("{}", encoding="utf-8")
    assert dm.mudaram(tmp_path) is True


def test_versao_com_hash_nao_conta_como_mudanca():
    novo = _base()
    for arq in novo.values():
        arq["versao_dados"] = "2026-12-10.a1b2c3"
    assert dm.comparar(_base(), novo) is False
