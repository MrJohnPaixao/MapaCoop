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
    subprocess.run([_npx(), "mapshaper", *args], check=True, cwd=RAIZ,
                   capture_output=True, text=True)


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
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}),
                    encoding="utf-8")


def dissolver(geojson_path: Path, campo: str, saida: Path) -> None:
    _mapshaper(str(geojson_path), "-dissolve", campo, "-o", str(saida),
               "format=geojson", "precision=0.0001", "force")


def gerar_geometrias(malhas: dict, saida: Path, precisao=0.0001,
                     manter_pct="7%") -> dict:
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

    bruto = saida / "municipios-bruto.geojson"
    _escrever_fc(bruto, feats)
    geo_mun = saida / "geo-municipios.json"
    _mapshaper("-i", str(bruto), "-simplify", "visvalingam", "weighted",
               "keep-shapes", manter_pct, "-o", str(geo_mun), "format=geojson",
               f"precision={precisao}", "force")

    # contorno das UFs a partir da camada ja simplificada + UFs vizinhas a 2%
    ufs = saida / "ufs-rs-mg.json"
    dissolver(geo_mun, "uf", ufs)
    ctx = json.loads(ufs.read_text(encoding="utf-8"))["features"]
    br_geo = saida / "br-uf.geojson"
    _escrever_fc(br_geo, [
        {"type": "Feature", "geometry": mapping(g), "properties": {"uf": p["SIGLA_UF"]}}
        for p, g in _ler(malhas["UF"]) if p["SIGLA_UF"] not in ("RS", "MG")])
    br_simp = saida / "br-uf-simp.json"
    _mapshaper("-i", str(br_geo), "-simplify", "visvalingam", "weighted",
               "keep-shapes", "2%", "-o", str(br_simp), "format=geojson",
               f"precision={precisao}", "force")
    ctx += json.loads(br_simp.read_text(encoding="utf-8"))["features"]
    _escrever_fc(saida / "geo-contexto.json", ctx)

    for tmp in (bruto, ufs, br_geo, br_simp):
        tmp.unlink()
    return info
