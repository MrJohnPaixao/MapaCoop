"""Monta data/v2: junta geometrias, IBGE, BCB e a area oficial da Culturas."""
import json
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from pipeline import bcb, culturas, geometria, ibge

RAIZ = Path(__file__).resolve().parents[1]
AREA_OFICIAL = RAIZ / "data" / "manual" / "culturas_area_oficial.json"
URL_MALHA = "https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais.html"
URL_BCB = "https://dadosabertos.bcb.gov.br/dataset/postos-de-atendimento"


def _gravar(path: Path, corpo: dict) -> None:
    path.write_text(json.dumps(corpo, ensure_ascii=False, separators=(",", ":")),
                    encoding="utf-8")


def _geometrias(cache_dir: Path, sem_rede: bool) -> dict:
    """Devolve info por id7; grava/reusa .cache/geo (geo-*.json + info.json)."""
    geo = cache_dir / "geo"
    arqs = [geo / n for n in ("geo-municipios.json", "geo-contexto.json", "info.json")]
    if sem_rede:
        faltam = [a.name for a in arqs if not a.exists()]
        if faltam:
            raise RuntimeError(f"--sem-rede: faltam {faltam} em {geo}")
        return json.loads(arqs[2].read_text(encoding="utf-8"))
    malhas = geometria.baixar_malhas(cache_dir / "malhas")
    info = geometria.gerar_geometrias(malhas, geo)
    arqs[2].write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    return info


def _pacs(cache_dir: Path, sem_rede: bool) -> tuple[list, str]:
    snap = cache_dir / "bcb" / "pacs.json"
    if sem_rede:
        if not snap.exists():
            raise RuntimeError(f"--sem-rede: snapshot do BCB ausente ({snap}); "
                               "rode uma vez com rede")
        d = json.loads(snap.read_text(encoding="utf-8"))
        return d["registros"], d["posicao"]
    registros, posicao = bcb.buscar_pacs()
    snap.parent.mkdir(parents=True, exist_ok=True)
    snap.write_text(json.dumps({"posicao": posicao, "registros": registros},
                               ensure_ascii=False), encoding="utf-8")
    return registros, posicao


def _geo_areas(geo_mun: dict, pares: dict[tuple[str, str], set], versao: str,
               saida: Path) -> None:
    """Um registro por par (cnpj, tipo) x municipio, dissolvido pelo mapshaper."""
    por_id = {str(f["id"]): f["geometry"] for f in geo_mun["features"]}
    feats = [{"type": "Feature", "properties": {"cnpj": c, "tipo": t}, "geometry": por_id[i]}
             for (c, t), ids in sorted(pares.items()) for i in sorted(ids)]
    with tempfile.TemporaryDirectory() as tmp:
        bruto, dissolvido = Path(tmp) / "bruto.json", Path(tmp) / "dissolvido.json"
        _gravar(bruto, {"type": "FeatureCollection", "features": feats})
        geometria.dissolver(bruto, "cnpj,tipo", dissolvido)
        out = json.loads(dissolvido.read_text(encoding="utf-8"))
    for f in out["features"]:
        f["properties"] = {"cnpj": f["properties"]["cnpj"], "tipo": f["properties"]["tipo"]}
    _gravar(saida, {"versao_dados": versao, "type": "FeatureCollection",
                    "features": out["features"]})


def montar(saida: Path, cache_dir: Path, sem_rede: bool = False) -> list[dict]:
    """Gera os seis arquivos em `saida`; devolve falhas detectadas na montagem."""
    saida, cache_dir = Path(saida), Path(cache_dir)
    saida.mkdir(parents=True, exist_ok=True)
    agora = datetime.now().astimezone()
    versao, hoje = agora.date().isoformat(), agora.date().isoformat()

    info = _geometrias(cache_dir, sem_rede)
    ids = sorted(info)
    registros, posicao = _pacs(cache_dir, sem_rede)
    descartes: Counter = Counter()
    coops = bcb.agrupar_cooperativas(registros, set(ids), descartes)
    falhas: list[dict] = []
    desconhecidos = {k: n for k, n in descartes.items() if k.startswith(("43", "31"))}
    if desconhecidos:
        falhas.append({"regra": "pac_municipio_desconhecido", "detalhe": (
            "PACs em municipios de RS/MG ausentes da malha: "
            + ", ".join(f"{k} ({n} PAC)" for k, n in sorted(desconhecidos.items())))})
    if descartes:
        print(f"aviso: {sum(descartes.values())} PACs descartados em municipios "
              f"fora de RS/MG: {dict(descartes)}", file=sys.stderr)
    if not coops:
        raise RuntimeError("nenhuma cooperativa Sicredi encontrada nos PACs do BCB")

    indicadores, fontes = ibge.montar_indicadores(ids, cache_dir / "sidra")
    area = culturas.carregar_area_oficial(AREA_OFICIAL)
    regiao_de = {i: r for r, lst in area["regioes"].items() for i in lst}
    desconhecidos = set(regiao_de) - set(info)
    if desconhecidos:
        raise RuntimeError(f"area oficial da Culturas com ids fora da malha: "
                           f"{sorted(desconhecidos)}")

    pacs_mun = {c: set(d["pacs_por_municipio"]) for c, d in coops.items()}
    cores = bcb.atribuir_cores(list(coops), pacs_mun)

    municipios = {}
    for i in ids:
        m = info[i]
        municipios[i] = {
            "nome": m["nome"], "uf": m["uf"], "centro": m["centro"], "bbox": m["bbox"],
            "vizinhos": m["vizinhos"],
            "coops": {c: d["pacs_por_municipio"][i] for c, d in sorted(coops.items())
                      if i in d["pacs_por_municipio"]},
            "culturas_oficial": i in regiao_de,
            "regiao_culturas": regiao_de.get(i),
            "ind": indicadores[i]}

    cooperativas = {}
    for c, d in sorted(coops.items()):
        cooperativas[c] = {
            "nome": d["nome"], "nome_curto": d["nome_curto"], "cor": cores[c],
            "ufs": d["ufs"], "n_pacs": d["n_pacs"],
            "municipios": sorted(d["pacs_por_municipio"]),
            "area_oficial": sorted(regiao_de) if c == culturas.CNPJ else None}

    fontes = dict(fontes)
    fontes["ibge_malha"] = {"nome": "IBGE - Malha Municipal Digital 2025",
                            "tabela": "Malha Municipal Digital", "url": URL_MALHA,
                            "periodo": "2025", "consultado_em": hoje}
    fontes["bcb_pacs"] = {"nome": "BCB - Postos de Atendimento (Olinda)",
                          "tabela": "PostosAtendimento", "url": URL_BCB,
                          "periodo": posicao, "consultado_em": hoje}

    geo = cache_dir / "geo"
    geo_mun = json.loads((geo / "geo-municipios.json").read_text(encoding="utf-8"))
    feats = [{"type": "Feature", "id": int(f["properties"]["id"]),
              "properties": {"id": f["properties"]["id"], "uf": f["properties"]["uf"]},
              "geometry": f["geometry"]} for f in geo_mun["features"]
             if f["properties"]["id"] in info]
    geo_mun = {"type": "FeatureCollection", "features": feats}
    ctx = json.loads((geo / "geo-contexto.json").read_text(encoding="utf-8"))

    pares = {(c, "pacs"): set(d["pacs_por_municipio"]) for c, d in coops.items()}
    if culturas.CNPJ in coops:
        pares[(culturas.CNPJ, "oficial")] = set(regiao_de)

    def com_versao(corpo: dict) -> dict:
        return {"versao_dados": versao, **corpo}

    _gravar(saida / "geo-municipios.json", com_versao(geo_mun))
    _gravar(saida / "geo-contexto.json", com_versao(
        {"type": "FeatureCollection", "features": ctx["features"]}))
    _geo_areas(geo_mun, pares, versao, saida / "geo-areas.json")
    _gravar(saida / "municipios.json", com_versao({"municipios": municipios}))
    _gravar(saida / "cooperativas.json", com_versao({"cooperativas": cooperativas}))
    _gravar(saida / "meta.json", com_versao(
        {"gerado_em": agora.isoformat(timespec="seconds"), "fontes": fontes}))
    return falhas
