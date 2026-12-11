"""Malha IBGE 2025 -> GeoJSON com simplificacao topologica (mapshaper)."""
import json
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

import shapefile
from shapely.geometry import mapping, shape
from shapely.strtree import STRtree

BASE = (
    "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/"
    "malhas_municipais/municipio_2025"
)
URLS = {
    "RS": f"{BASE}/UFs/RS/RS_Municipios_2025.zip",
    "MG": f"{BASE}/UFs/MG/MG_Municipios_2025.zip",
    "UF": f"{BASE}/Brasil/BR_UF_2025.zip",
}
# Lagoa dos Patos e Lagoa Mirim constam na malha, mas nao sao municipios
CORPOS_DAGUA = {"4300001", "4300002"}
RAIZ = Path(__file__).resolve().parents[1]
MG_LOCAL = RAIZ / "MG_Municipios_2025" / "MG_Municipios_2025.shp"


def _npx() -> str:
    exe = shutil.which("npx.cmd") or shutil.which("npx")
    if not exe:
        raise RuntimeError("npx nao encontrado")
    return exe


def _mapshaper(*args: str) -> None:
    try:
        subprocess.run([_npx(), "mapshaper", *args], check=True, cwd=RAIZ,
                       capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        detalhe = (e.stderr or e.stdout or "").strip() or "(sem saida)"
        raise RuntimeError(f"mapshaper falhou (codigo {e.returncode}): {detalhe}") from e


def baixar_malhas(cache_dir: Path) -> dict[str, Path]:
    """Garante os shapefiles em cache_dir; retorna {'RS','MG','UF': .shp}."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    saida = {}
    for chave, url in URLS.items():
        if chave == "MG" and MG_LOCAL.exists():
            saida[chave] = MG_LOCAL
            continue
        pasta = cache_dir / chave
        shps = list(pasta.glob("*.shp"))
        if not shps:
            pasta.mkdir(parents=True, exist_ok=True)
            zpath = cache_dir / url.rsplit("/", 1)[1]
            if not zpath.exists():
                urllib.request.urlretrieve(url, zpath)
            with zipfile.ZipFile(zpath) as z:
                z.extractall(pasta)
            shps = list(pasta.glob("*.shp"))
        saida[chave] = shps[0]
    return saida


def _ler(shp: Path):
    r = shapefile.Reader(str(shp), encoding="utf-8")
    campos = [f[0] for f in r.fields[1:]]
    for sr in r.shapeRecords():
        yield dict(zip(campos, sr.record)), shape(sr.shape.__geo_interface__)


def _escrever_fc(path: Path, feats: list[dict]) -> None:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats},
                               separators=(",", ":")),
                    encoding="utf-8")


def dissolver(geojson_path: Path, campo: str, saida: Path) -> None:
    _mapshaper(str(geojson_path), "-dissolve", campo, "-o", str(saida),
               "format=geojson", "precision=0.0001", "force")


# Limiar fixo de simplificacao (metros). Com porcentagem, incluir as 25 outras UFs
# diluia o detalhe dos municipios; 170 m reproduz o detalhe da malha RS/MG anterior.
INTERVALO_M = 170


def gerar_geometrias(malhas: dict, saida: Path, precisao=0.0001,
                     intervalo_m=INTERVALO_M) -> dict:
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)

    feats, ids, geoms, info = [], [], [], {}
    for uf in ("RS", "MG"):
        for p, g in _ler(malhas[uf]):
            i = p["CD_MUN"]
            if i in CORPOS_DAGUA:
                continue
            ids.append(i)
            geoms.append(g)
            feats.append({"type": "Feature", "geometry": mapping(g),
                          "properties": {"id": i, "nome": p["NM_MUN"], "uf": uf}})
            rp = g.representative_point()
            info[i] = {"nome": p["NM_MUN"], "uf": uf,
                       "centro": [round(rp.x, 5), round(rp.y, 5)],
                       "bbox": [round(v, 5) for v in g.bounds], "vizinhos": []}

    # vizinhos: fronteiras em comum com comprimento > 0 (geometria original)
    arvore = STRtree(geoms)
    for a, ga in enumerate(geoms):
        for b in arvore.query(ga, predicate="intersects"):
            if a != b and ga.intersection(geoms[b]).length > 0:
                info[ids[a]]["vizinhos"].append(ids[b])
    for v in info.values():
        v["vizinhos"].sort()

    # As demais UFs (o Brasil inteiro) entram na MESMA rodada de simplificacao,
    # para que os arcos compartilhados nas divisas estaduais sejam identicos.
    for p, g in _ler(malhas["UF"]):
        sigla = p["SIGLA_UF"]
        if sigla not in ("RS", "MG"):
            feats.append({"type": "Feature", "geometry": mapping(g),
                          "properties": {"camada": "uf", "uf": sigla}})

    bruto = saida / "malha-bruta.geojson"
    _escrever_fc(bruto, feats)
    simp = saida / "malha-simp.json"
    _mapshaper("-i", str(bruto), "-simplify", "visvalingam", "weighted",
               "keep-shapes", f"interval={intervalo_m}", "-o", str(simp), "format=geojson",
               f"precision={precisao}", "force")
    todas = json.loads(simp.read_text(encoding="utf-8"))["features"]
    muns = [f for f in todas if f["properties"].get("camada") != "uf"]
    vizinhas = [f for f in todas if f["properties"].get("camada") == "uf"]
    for f in muns:
        f["properties"].pop("camada", None)
    for f in vizinhas:
        f["properties"] = {"uf": f["properties"]["uf"]}
    geo_mun = saida / "geo-municipios.json"
    _escrever_fc(geo_mun, muns)

    ufs = saida / "ufs-rs-mg.json"
    dissolver(geo_mun, "uf", ufs)
    ctx = json.loads(ufs.read_text(encoding="utf-8"))["features"] + vizinhas
    _escrever_fc(saida / "geo-contexto.json", ctx)

    for tmp in (bruto, simp, ufs):
        tmp.unlink()
    return info
