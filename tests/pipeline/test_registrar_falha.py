import json
from pathlib import Path

from scripts.registrar_falha import registrar

RAIZ = Path(__file__).resolve().parents[2]


def test_acrescenta_falha_e_avisa_no_topo(tmp_path):
    rel = tmp_path / "relatorio.md"
    rel.write_text("# Atualização de dados\n\n## Mudanças\n\n- x\n", encoding="utf-8")
    (tmp_path / "falhas.json").write_text("[]\n", encoding="utf-8")
    log = tmp_path / "testes-js.log"
    log.write_text("not ok 3 - veredito\n", encoding="utf-8")
    registrar("testes_js", "npm run test:js falhou", rel, log)
    falhas = json.loads((tmp_path / "falhas.json").read_text(encoding="utf-8"))
    assert falhas == [{"regra": "testes_js", "detalhe": "npm run test:js falhou"}]
    texto = rel.read_text(encoding="utf-8")
    assert texto.splitlines()[0] == "> ⚠️ Validação encontrou 1 problema(s)"
    assert "## Falha: testes_js" in texto and "not ok 3 - veredito" in texto


def test_soma_ao_aviso_existente(tmp_path):
    rel = tmp_path / "relatorio.md"
    rel.write_text("> ⚠️ Validação encontrou 1 problema(s)\n\n# X\n", encoding="utf-8")
    (tmp_path / "falhas.json").write_text('[{"regra": "a", "detalhe": "b"}]', encoding="utf-8")
    registrar("testes_js", "falhou", rel)
    assert rel.read_text(encoding="utf-8").splitlines()[0] == "> ⚠️ Validação encontrou 2 problema(s)"
    assert len(json.loads((tmp_path / "falhas.json").read_text(encoding="utf-8"))) == 2


def test_workflow_roda_testes_js_depois_de_gerar_e_antes_de_decidir_o_rascunho():
    wf = (RAIZ / ".github" / "workflows" / "atualizar-dados.yml").read_text(encoding="utf-8")
    gerar = wf.index("name: Gerar dados")
    js = wf.index("npm run test:js")
    estado = wf.index("name: Verificar mudanças e falhas")
    assert gerar < js < estado
    assert "scripts/registrar_falha.py testes_js" in wf[js:estado]
