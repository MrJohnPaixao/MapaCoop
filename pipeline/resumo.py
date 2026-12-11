"""Resumo em Markdown do que mudou entre o data/v2 anterior e o novo."""
import json
from pathlib import Path

ROTULO_FONTE = {
    "ibge_estimativa": "População estimada {p} publicada (IBGE)",
    "ibge_censo": "Censo {p} (IBGE) atualizado",
    "ibge_censo_trabalho": "Trabalho e rendimento do Censo {p} (IBGE) atualizado",
    "ibge_pib": "PIB {p} publicado (IBGE)",
    "ibge_malha": "Malha municipal {p} (IBGE) atualizada",
    "bcb_pacs": "Postos de atendimento do BCB: posição {p}",
}


def _ler(pasta, nome):
    return json.loads((Path(pasta) / f"{nome}.json").read_text(encoding="utf-8"))


def _plural(n: int) -> str:
    return f"{n} município" if n == 1 else f"{n} municípios"


def _locais(ids, muns) -> str:
    return ", ".join(f"{muns[i]['nome']}/{muns[i]['uf']}" for i in sorted(ids) if i in muns)


def resumir(novo: Path, anterior: Path | None, falhas: list) -> str:
    muns = _ler(novo, "municipios")["municipios"]
    coops = _ler(novo, "cooperativas")["cooperativas"]
    meta = _ler(novo, "meta")
    linhas: list[str] = []
    if falhas:
        linhas += [f"> ⚠️ Validação encontrou {len(falhas)} problema(s)", ""]
    linhas += [f"# Atualização de dados ({meta['versao_dados']})", "",
               f"{len(muns)} municípios, {len(coops)} cooperativas.", ""]
    if falhas:
        linhas += ["## Falhas de validação", ""]
        linhas += [f"- **{f['regra']}**: {f['detalhe']}" for f in falhas]
        linhas.append("")

    tem_anterior = anterior is not None and all(
        (Path(anterior) / f"{n}.json").exists() for n in ("meta", "municipios", "cooperativas"))
    if not tem_anterior:
        linhas += ["Primeira geração: sem dados anteriores para comparar.", ""]
        return "\n".join(linhas)

    meta_ant = _ler(anterior, "meta")
    mudancas = []
    for fonte, f in meta["fontes"].items():
        antes = meta_ant["fontes"].get(fonte, {}).get("periodo")
        if f["periodo"] != antes and fonte in ROTULO_FONTE:
            mudancas.append(ROTULO_FONTE[fonte].format(p=f["periodo"]))

    muns_ant = _ler(anterior, "municipios")["municipios"]
    coops_ant = _ler(anterior, "cooperativas")["cooperativas"]
    for cnpj, c in sorted(coops.items(), key=lambda kv: kv[1]["nome_curto"]):
        if cnpj not in coops_ant:
            mudancas.append(f"Nova cooperativa: {c['nome_curto']} ({_plural(len(c['municipios']))})")
            continue
        antes, agora = set(coops_ant[cnpj]["municipios"]), set(c["municipios"])
        for sinal, ids in (("+", agora - antes), ("-", antes - agora)):
            if ids:
                mudancas.append(f"{c['nome_curto']}: {sinal}{_plural(len(ids))} "
                                f"({_locais(ids, {**muns_ant, **muns})})")
    for cnpj in sorted(set(coops_ant) - set(coops)):
        mudancas.append(f"Cooperativa removida: {coops_ant[cnpj]['nome_curto']} ({cnpj})")
    novos = set(muns) - set(muns_ant)
    if novos:
        mudancas.append(f"Municípios novos: {_locais(novos, muns)}")

    linhas += ["## Mudanças", ""]
    linhas += [f"- {x}" for x in mudancas] or ["- Nenhuma mudança em relação aos dados anteriores."]
    linhas.append("")
    return "\n".join(linhas)
