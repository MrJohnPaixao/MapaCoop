"""Resumo em Markdown do que mudou entre o data/v2 anterior e o novo."""
import json
from pathlib import Path

from pipeline.conteudo import limpar

ARQUIVOS = ("meta", "municipios", "cooperativas", "geo-municipios", "geo-contexto", "geo-areas")
MAX_EXEMPLOS = 10   # exemplos na linha de indicadores
MAX_AGENCIAS = 15   # linhas de agencias por cooperativa
ROTULO_IND = {
    "populacao": "população", "populacao_censo": "população no Censo", "area_km2": "área",
    "densidade": "densidade", "pop_urbana_pct": "população urbana (%)",
    "pop_0_14": "0 a 14 anos", "pop_15_64": "15 a 64 anos", "pop_65_mais": "65 anos ou mais",
    "homens": "homens", "mulheres": "mulheres", "nivel_ocupacao_pct": "nível de ocupação (%)",
    "pib_mil": "PIB (mil R$)", "pib_per_capita": "PIB per capita",
}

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


def _num(v) -> str:
    """Numero no formato brasileiro (51.234 / 12,5); None -> "não divulgado"."""
    if not isinstance(v, (int, float)):
        return "não divulgado" if v is None else str(v)
    if float(v).is_integer():
        return f"{int(v):,}".replace(",", ".")
    txt = f"{v:,.2f}".rstrip("0").rstrip(".")
    return txt.replace(",", "_").replace(".", ",").replace("_", ".")


def _agencias(c: dict, cnpj: str, muns: dict, muns_ant: dict) -> list[str]:
    """ "Sicredi X: +1 agência em Y/UF" por municipio cuja contagem de PACs mudou."""
    linhas = []
    for i in sorted(set(muns) | set(muns_ant)):
        antes = (muns_ant.get(i, {}).get("coops") or {}).get(cnpj, 0)
        agora = (muns.get(i, {}).get("coops") or {}).get(cnpj, 0)
        d = agora - antes
        if d:
            m = muns.get(i) or muns_ant[i]
            palavra = "agência" if abs(d) == 1 else "agências"
            linhas.append(f"{c['nome_curto']}: {d:+d} {palavra} em {m['nome']}/{m['uf']}")
    if len(linhas) > MAX_AGENCIAS:
        resto = len(linhas) - MAX_AGENCIAS
        linhas = linhas[:MAX_AGENCIAS] + [
            f"{c['nome_curto']}: … e mais {_plural(resto)} com mudança de agências"]
    return linhas


def _indicadores(muns: dict, muns_ant: dict) -> str | None:
    mudaram, exemplos = 0, []
    for i in sorted(set(muns) & set(muns_ant)):
        ind, ind_ant = muns[i].get("ind") or {}, muns_ant[i].get("ind") or {}
        if limpar(ind) == limpar(ind_ant):
            continue
        mudaram += 1
        if len(exemplos) >= MAX_EXEMPLOS:
            continue
        chaves = [k for k in ROTULO_IND if k in ind or k in ind_ant]
        chaves += sorted((set(ind) | set(ind_ant)) - set(chaves))
        for k in chaves:
            a, b = ind_ant.get(k) or {}, ind.get(k) or {}
            if limpar(a) == limpar(b):
                continue
            rot = ROTULO_IND.get(k, k)
            if a.get("valor") != b.get("valor"):
                mudou = f"{_num(a.get('valor'))} → {_num(b.get('valor'))}"
            else:  # mesmo valor: diz qual campo mudou (periodo, tabela, calculo...)
                campo = next(c for c in ["periodo", *sorted(set(a) | set(b))]
                             if limpar(a.get(c)) != limpar(b.get(c)))
                mudou = f"{campo} {a.get(campo, '—')} → {b.get(campo, '—')}"
            exemplos.append(f"{muns[i]['nome']}/{muns[i]['uf']} {rot} {mudou}")
            break
    if not mudaram:
        return None
    resto = mudaram - len(exemplos)
    ex = ", ".join(exemplos) + (f", e mais {resto}" if resto > 0 else "")
    return f"Indicadores alterados em {_plural(mudaram)} (ex.: {ex})"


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
    for cnpj, c in sorted(coops.items(), key=lambda kv: kv[1]["nome_curto"]):
        mudancas += _agencias(c, cnpj, muns, muns_ant)

    oficial = {i for i, m in muns.items() if m.get("culturas_oficial")}
    oficial_ant = {i for i, m in muns_ant.items() if m.get("culturas_oficial")}
    for sinal, ids in (("+", oficial - oficial_ant), ("-", oficial_ant - oficial)):
        if ids:
            mudancas.append(f"Área oficial da Culturas: {sinal}{_plural(len(ids))} "
                            f"({_locais(ids, {**muns_ant, **muns})})")

    linha_ind = _indicadores(muns, muns_ant)
    if linha_ind:
        mudancas.append(linha_ind)

    novos = set(muns) - set(muns_ant)
    if novos:
        mudancas.append(f"Municípios novos: {_locais(novos, muns)}")
    removidos = set(muns_ant) - set(muns)
    if removidos:
        mudancas.append(f"Municípios removidos: {_locais(removidos, muns_ant)}")

    # Mesma regra de scripts/dados_mudaram.py: so carimbos nao contam.
    diferentes = []
    for n in ARQUIVOS:
        a, b = Path(anterior) / f"{n}.json", Path(novo) / f"{n}.json"
        if a.exists() != b.exists() or (
                b.exists() and limpar(_ler(anterior, n)) != limpar(_ler(novo, n))):
            diferentes.append(n)
    geos = [n for n in diferentes if n.startswith("geo-")]
    if geos:
        mudancas.append(f"Geometrias alteradas: {', '.join(geos)}")
    if diferentes and not mudancas:
        mudancas.append("Outras mudanças nos dados: "
                        + ", ".join(f"{n}.json" for n in diferentes))

    linhas += ["## Mudanças", ""]
    linhas += [f"- {x}" for x in mudancas] or ["- Nenhuma mudança em relação aos dados anteriores."]
    linhas.append("")
    return "\n".join(linhas)
