"""Area oficial de atuacao da Culturas, resolvida por codigo IBGE."""
import json
from pathlib import Path

from pipeline.texto import normalizar

CNPJ = "90729369"
FONTE = "Lista mantida pelo autor (estatuto)"


def _uf_da_regiao(regiao: str) -> str:
    return "RS" if regiao == "rs" else "MG" if regiao.startswith("mg") else ""


def converter_lista(nomes_por_regiao: dict, municipios: dict) -> dict:
    """{regiao: [nome]} -> {regiao: [id7]}; a regiao restringe a UF."""
    resultado, falhas = {}, []
    for regiao, nomes in nomes_por_regiao.items():
        uf = _uf_da_regiao(regiao)
        indice: dict[str, list[str]] = {}
        for i, m in municipios.items():
            if not uf or m["uf"] == uf:
                indice.setdefault(normalizar(m["nome"]), []).append(i)
        ids = []
        for nome in nomes:
            achados = indice.get(normalizar(nome), [])
            if len(achados) == 1:
                ids.append(achados[0])
            else:
                falhas.append(f"{nome} ({regiao}): {len(achados)} casamentos")
        resultado[regiao] = ids
    if falhas:
        raise ValueError("Nomes sem casamento unico: " + "; ".join(falhas))
    return resultado


def carregar_area_oficial(path) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return {"cnpj": d["cnpj"],
            "regioes": {r: [x["id"] for x in lst] for r, lst in d["regioes"].items()}}


def gerar_arquivo(municipios_json: Path, municipios: dict, saida: Path) -> None:
    nomes = json.loads(Path(municipios_json).read_text(encoding="utf-8"))["meta"]["municipios_atuacao"]
    por_id = converter_lista(nomes, municipios)
    regioes = {r: [{"id": i, "nome": municipios[i]["nome"]} for i in ids]
               for r, ids in por_id.items()}
    Path(saida).parent.mkdir(parents=True, exist_ok=True)
    Path(saida).write_text(json.dumps(
        {"cnpj": CNPJ, "fonte": FONTE, "revisado_em": None, "regioes": regioes},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
