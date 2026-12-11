"""Diz se data/v2 mudou de fato em relacao ao HEAD, ignorando carimbos de data.

Imprime "true" ou "false". Com `false`, restaura data/v2 (checkout + clean).
Uso: python scripts/dados_mudaram.py [--dir data/v2]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

IGNORAR = {"versao_dados", "gerado_em", "consultado_em"}


def limpar(o):
    if isinstance(o, dict):
        return {k: limpar(v) for k, v in o.items() if k not in IGNORAR}
    if isinstance(o, list):
        return [limpar(v) for v in o]
    return o


def comparar(antigos: dict, novos: dict) -> bool:
    """True se ha arquivo adicionado/removido ou conteudo diferente (sem carimbos)."""
    if set(antigos) != set(novos):
        return True
    return any(limpar(antigos[k]) != limpar(novos[k]) for k in antigos)


def _git(raiz, *args):
    return subprocess.run(["git", "-C", str(raiz), *args], check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def ler_head(raiz, pasta):
    nomes = [n for n in _git(raiz, "ls-tree", "-r", "--name-only", "HEAD", "--", pasta).splitlines() if n]
    return {n: json.loads(_git(raiz, "show", f"HEAD:{n}")) for n in nomes}


def ler_disco(raiz, pasta):
    raiz = Path(raiz)
    return {p.relative_to(raiz).as_posix(): json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((raiz / pasta).rglob("*")) if p.is_file()}


def mudaram(raiz, pasta="data/v2") -> bool:
    return comparar(ler_head(raiz, pasta), ler_disco(raiz, pasta))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data/v2")
    args = ap.parse_args(argv)
    raiz = Path(__file__).resolve().parents[1]
    mudou = mudaram(raiz, args.dir)
    if not mudou:
        _git(raiz, "checkout", "--", args.dir)
        _git(raiz, "clean", "-fd", args.dir)
    print("true" if mudou else "false")


if __name__ == "__main__":
    sys.exit(main())
