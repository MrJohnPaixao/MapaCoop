from pipeline.texto import normalizar


def test_acentos_e_apostrofo():
    assert normalizar("São João  d'Aliança") == "sao joao d alianca"


def test_sant_ana():
    assert normalizar("Sant'Ana do Livramento") == "sant ana do livramento"


def test_hifen():
    assert normalizar("Bom-Jesus") == "bom jesus"
